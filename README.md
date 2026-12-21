# webhook-replay

**Local-First Stripe, GitHub & HMAC Webhook Signature Signer, Verifier & Replay CLI + stdio MCP Server**

Sign, verify, and deterministically replay Stripe, GitHub, and generic HMAC-SHA256 webhooks against local or staging endpoints with zero third-party dependencies or tunnels.

## Install Agent Skill
```bash
npx skills add chaladshop/webhook-replay --skill webhook-replay
```

## Quick Start (Zero External Python Dependencies)
```bash
python3 webhook_replay.py sign --provider stripe --payload event.json --secret whsec_test
python3 webhook_replay.py replay --provider stripe --payload event.json --secret whsec_test --url http://127.0.0.1:8000/webhook
```

## Run as stdio MCP Server
```bash
python3 webhook_replay.py mcp
```

## Pro Pack & Full Suite
- 🚀 Use code **`LAUNCH20`** at Stripe Checkout for **20% OFF**!
- **webhook-replay Pro Testing Pack ($19):** https://buy.stripe.com/dRm28qgPHeyk2MaaWAcjS0a
- **All-Access 9-Tool Bundle ($39):** https://buy.stripe.com/4gM7sK0QJ4XKbiG2q4cjS02
- **Chaladshop AI Tools Hub:** https://www.chaladshop.store
