import json, subprocess, sys, tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as td:
    ev = Path(td) / "event.json"
    ev.write_text('{"id":"evt_1","type":"checkout.session.completed"}', encoding="utf-8")
    r1 = subprocess.run([sys.executable, str(ROOT / "webhook_replay.py"), "sign", "--provider", "stripe", "--payload", str(ev), "--secret", "whsec_demo"], capture_output=True, text=True)
    assert r1.returncode == 0, r1.stdout + r1.stderr
    hdr = json.loads(r1.stdout)["header_value"]
    r2 = subprocess.run([sys.executable, str(ROOT / "webhook_replay.py"), "verify", "--provider", "stripe", "--payload", str(ev), "--secret", "whsec_demo", "--header", hdr], capture_output=True, text=True)
    assert r2.returncode == 0, r2.stdout + r2.stderr
    assert json.loads(r2.stdout)["valid"] is True
print("webhook-replay smoke ok (2 tests)")
