#!/usr/bin/env python3
"""webhook-replay — Zero-dependency Stripe/GitHub/HMAC Webhook Signature Signer, Verifier & Replay CLI + stdio MCP Server."""
from __future__ import annotations

import argparse
import hashlib
import hmac
import json
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

VERSION = "0.1.0"


def sign_payload(provider: str, payload: bytes, secret: str, timestamp: int | None = None) -> dict[str, str]:
    ts = int(timestamp if timestamp is not None else time.time())
    if provider == "stripe":
        signed = f"{ts}.".encode("utf-8") + payload
        sig = hmac.new(secret.encode("utf-8"), signed, hashlib.sha256).hexdigest()
        return {"header_name": "Stripe-Signature", "header_value": f"t={ts},v1={sig}", "timestamp": str(ts)}
    if provider == "github":
        sig = hmac.new(secret.encode("utf-8"), payload, hashlib.sha256).hexdigest()
        return {"header_name": "X-Hub-Signature-256", "header_value": f"sha256={sig}"}
    sig = hmac.new(secret.encode("utf-8"), payload, hashlib.sha256).hexdigest()
    return {"header_name": "X-Signature-256", "header_value": sig}


def verify_payload(provider: str, payload: bytes, secret: str, header_value: str, tolerance_s: int = 300) -> dict[str, Any]:
    if provider == "stripe":
        parts = {}
        v1s = []
        for item in header_value.split(","):
            if "=" in item:
                k, v = item.strip().split("=", 1)
                if k == "v1":
                    v1s.append(v)
                else:
                    parts[k] = v
        ts = int(parts.get("t", "0") or 0)
        expected = hmac.new(secret.encode("utf-8"), f"{ts}.".encode("utf-8") + payload, hashlib.sha256).hexdigest()
        matched = any(hmac.compare_digest(expected, cand) for cand in v1s)
        age = abs(int(time.time()) - ts)
        fresh = (tolerance_s <= 0) or (age <= tolerance_s)
        return {"valid": matched and fresh, "signature_match": matched, "timestamp_fresh": fresh, "age_seconds": age}
    if provider == "github":
        expected = "sha256=" + hmac.new(secret.encode("utf-8"), payload, hashlib.sha256).hexdigest()
        matched = hmac.compare_digest(expected, header_value.strip())
        return {"valid": matched, "signature_match": matched}
    expected = hmac.new(secret.encode("utf-8"), payload, hashlib.sha256).hexdigest()
    matched = hmac.compare_digest(expected, header_value.strip())
    return {"valid": matched, "signature_match": matched}


def replay_webhook(url: str, provider: str, payload: bytes, secret: str, timeout_s: float = 15.0) -> dict[str, Any]:
    sig_info = sign_payload(provider, payload, secret)
    headers = {"Content-Type": "application/json", sig_info["header_name"]: sig_info["header_value"], "User-Agent": f"webhook-replay/{VERSION}"}
    t0 = time.perf_counter()
    req = urllib.request.Request(url, data=payload, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout_s) as r:
            body = r.read().decode("utf-8", errors="ignore")[:400]
            return {"ok": 200 <= r.status < 300, "status": r.status, "latency_ms": round((time.perf_counter() - t0) * 1000, 1), "header_sent": sig_info["header_name"], "response_preview": body}
    except urllib.error.HTTPError as e:
        return {"ok": False, "status": e.code, "latency_ms": round((time.perf_counter() - t0) * 1000, 1), "header_sent": sig_info["header_name"], "response_preview": e.read().decode("utf-8", "ignore")[:400]}
    except Exception as e:
        return {"ok": False, "status": 0, "error": str(e)}


def serve_mcp() -> None:
    tools = [
        {
            "name": "webhook_sign",
            "description": "Generate an authentic Stripe, GitHub, or generic HMAC-SHA256 webhook signature header for local testing.",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "provider": {"type": "string", "enum": ["stripe", "github", "generic"]},
                    "payload_json": {"type": "string"},
                    "secret": {"type": "string"},
                },
                "required": ["provider", "payload_json", "secret"],
            },
        },
        {
            "name": "webhook_verify",
            "description": "Verify a Stripe, GitHub, or generic HMAC-SHA256 webhook signature against a payload and secret.",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "provider": {"type": "string", "enum": ["stripe", "github", "generic"]},
                    "payload_json": {"type": "string"},
                    "secret": {"type": "string"},
                    "header_value": {"type": "string"},
                },
                "required": ["provider", "payload_json", "secret", "header_value"],
            },
        },
    ]
    for raw in sys.stdin:
        raw = raw.strip()
        if not raw:
            continue
        try:
            msg = json.loads(raw)
        except Exception:
            continue
        mid, method, params = msg.get("id"), msg.get("method"), msg.get("params") or {}
        if method == "initialize":
            res = {"protocolVersion": "2024-11-05", "capabilities": {"tools": {}}, "serverInfo": {"name": "webhook-replay", "version": VERSION}}
        elif method == "tools/list":
            res = {"tools": tools}
        elif method == "tools/call":
            name, args = params.get("name"), params.get("arguments") or {}
            if name == "webhook_sign":
                out = sign_payload(args["provider"], args["payload_json"].encode("utf-8"), args["secret"])
            elif name == "webhook_verify":
                out = verify_payload(args["provider"], args["payload_json"].encode("utf-8"), args["secret"], args["header_value"])
            else:
                out = {"error": f"unknown tool: {name}"}
            res = {"content": [{"type": "text", "text": json.dumps(out, indent=2)}]}
        else:
            if mid is None:
                continue
            res = {}
        if mid is not None:
            sys.stdout.write(json.dumps({"jsonrpc": "2.0", "id": mid, "result": res}) + "\n")
            sys.stdout.flush()


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="webhook-replay", description="Stripe/GitHub/HMAC Webhook Signer, Verifier & Replay CLI.")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p1 = sub.add_parser("sign", help="Sign a payload file")
    p1.add_argument("--provider", choices=["stripe", "github", "generic"], default="stripe")
    p1.add_argument("--payload", required=True)
    p1.add_argument("--secret", required=True)

    p2 = sub.add_parser("verify", help="Verify a webhook signature header")
    p2.add_argument("--provider", choices=["stripe", "github", "generic"], default="stripe")
    p2.add_argument("--payload", required=True)
    p2.add_argument("--secret", required=True)
    p2.add_argument("--header", required=True)
    p2.add_argument("--tolerance", type=int, default=300)

    p3 = sub.add_parser("replay", help="Sign and POST a payload file to a local/staging webhook endpoint")
    p3.add_argument("--provider", choices=["stripe", "github", "generic"], default="stripe")
    p3.add_argument("--payload", required=True)
    p3.add_argument("--secret", required=True)
    p3.add_argument("--url", required=True)

    sub.add_parser("mcp", help="Run webhook-replay as a stdio MCP server")
    args = ap.parse_args(argv)
    if args.cmd == "mcp":
        serve_mcp()
        return 0
    raw = Path(args.payload).read_bytes()
    if args.cmd == "sign":
        print(json.dumps(sign_payload(args.provider, raw, args.secret), indent=2))
        return 0
    if args.cmd == "verify":
        res = verify_payload(args.provider, raw, args.secret, args.header, args.tolerance)
        print(json.dumps(res, indent=2))
        return 0 if res["valid"] else 1
    if args.cmd == "replay":
        res = replay_webhook(args.url, args.provider, raw, args.secret)
        print(json.dumps(res, indent=2))
        return 0 if res.get("ok") else 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
