# Independent Engineering Contributions & Attribution

## Attribution
**RecoverFlow** is an independently evolved engineering project based on [`meerpi/Razorpay_hackathon`](https://github.com/meerpi/Razorpay_hackathon).
Original commit history is preserved in Git. Licensing confirmation with the original author is tracked per Phase 0 before any public redistribution.

## Original Baseline Components (Preserved)
- Core procedural recovery pipeline (`engine.py`, `engine_config.py`, `timing_engine.py`, `policies.py`, `voice_fsm.py`, `degradation_engine.py`, `audit_replay.py`, `benchmark.py`, `generator.py`, `constants.py`).
- Existing Next.js UI pages and design tokens (`app/`, `components/`, `app/globals.css`).

## Independent Engineering Contributions (RecoverFlow)
### Phase 2 — Backend, Persistence, Migrations & Connectivity Foundation
1. **Modular FastAPI Architecture (`recoverflow/`):** Separated config, logging, exception handling, DB models, repositories, services, schemas, and versioned API routes.
2. **Relational Persistence & Alembic Migrations:** Designed `payment_cases`, `payment_events` (with `idempotency_key`), `audit_entries` (hash-chained `seq_no` + `canonical_hash`), and `channel_health` tables with PostgreSQL & SQLite support.
3. **Containerized Local Infrastructure:** Added `docker-compose.yml` (PostgreSQL 16, Redis 7, FastAPI, Next.js), `Dockerfile.backend`, `Dockerfile.frontend`, and `.env.example` with live-key guardrails (`rzp_live_` rejected).
4. **Baseline Bug Fixes:** Fixed Windows/POSIX Python path resolution and command execution safety in Next.js API routes; isolated destructive tests in `test_suite.py` from overwriting `output/` artifacts.
5. **Frontend-Backend Wiring:** Added typed `lib/api-client.ts`, `/api/backend-health` proxy, and live `API: READY` telemetry in `AmbientStatusStrip`.

