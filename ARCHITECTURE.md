# RecoverFlow Architecture

RecoverFlow is a payment failure intelligence, recovery orchestration, and transaction reconciliation platform evolved from [`meerpi/Razorpay_hackathon`](https://github.com/meerpi/Razorpay_hackathon).

## System Components

1. **FastAPI Backend (`recoverflow/`)**
   - `core/config.py`: `pydantic-settings` environment validation (blocks `rzp_live_` keys).
   - `core/logging.py` & `core/exceptions.py`: JSON logs with `X-Request-ID` correlation and uniform error payloads.
   - `db/models.py`: SQLAlchemy 2.0 tables (`payment_cases`, `payment_events`, `case_overrides`, `audit_entries`, `channel_health`, `reconciliation_batches`, `reconciliation_records`) managed via Alembic (`alembic/`).
   - `services/webhook_service.py`: Fail-closed HMAC-SHA256 signature verification, 300s replay window, and `idempotency_key` deduplication.
   - `services/classifier.py`: Deterministic classification (`hard_decline`, `soft_decline`, `gateway_error`, `network_failure`, `bank_downtime`, `invalid_payment_info`, `unknown`) with safety overrides.
   - `services/channel_service.py`: Channel reliability state, circuit breaker (`CLOSED` / `OPEN`), and simulated degradation toggles (`is_simulated=True`).
   - `services/timing_service.py`: Empirical Bayes liquidity window & bounded backoff respecting CBS (`23:30-03:30 IST`) and RBI (`08:00-19:00 IST`) windows.
   - `services/recovery_service.py` & `services/review_service.py`: Orchestration and audited HITL operator overrides.
   - `services/reconciliation_service.py`: Deterministic matching across internal, gateway, settlement, and bank-credit records (`exact_match`, `partial_match`, `missing_transaction`, `duplicate_transaction`, `amount_mismatch`, `settlement_delay`, `unmatched_bank_credit`).
   - `services/audit_service.py`: Append-only SHA-256 hash chain over full record payloads (`seq_no`, `prev_hash`, `case_id`, `actor`, `action`, `rule_fired`, `reason`, `details_json`, `created_at`).

2. **Next.js Operations Console (`app/`, `components/`, `lib/`)**
   - Proxies `/api/v1/*` and `/api/backend-health` to FastAPI via server-side routes.
   - Includes Overview, Case Queue Blotter, Compliance Center, Audit Ledger, Switch Health, Active Channels, Reconciliation Center (`/reconciliation`), and Developer Console (`/developer`).

