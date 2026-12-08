# Security & Operational Guardrails

- **Secrets:** All credentials (`RAZORPAY_KEY_ID`, `RAZORPAY_KEY_SECRET`, `RAZORPAY_WEBHOOK_SECRET`, `DATABASE_URL`) are loaded from environment variables. `.env` is gitignored.
- **Live-Key Block:** `recoverflow/core/config.py` rejects `rzp_live_` keys at startup.
- **Fail-Closed Webhooks:** `POST /api/v1/webhooks/razorpay` rejects missing/invalid HMAC-SHA256 signatures (`401`) and stale timestamps (`400`), and deduplicates via `PaymentEvent.idempotency_key`.
- **Outbound Comms Disabled:** `ENABLE_OUTBOUND_COMMS=false` by default; voice FSM runs strictly in simulation mode.
- **Tamper-Evident Audit:** Every recovery decision, webhook, HITL override, and reconciliation batch appends a full-payload SHA-256 hash-chained row in `audit_entries`.

