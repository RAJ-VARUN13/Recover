# Changelog — RecoverFlow

All notable independent engineering changes built on top of the original `meerpi/Razorpay_hackathon` baseline.

## Baseline (Original `meerpi/Razorpay_hackathon`)
- Procedural Python decision engine (`engine.py`, `policies.py`, `timing_engine.py`, `degradation_engine.py`, `voice_fsm.py`, `webhook_handler.py`, `razorpay_client.py`, `audit_replay.py`, `benchmark.py`).
- Next.js 15 operations console (`app/`, `components/`, `lib/mock-data.ts`).
- Synthetic 1,500-case cohort (`generator.py`, `output/failures.jsonl`, `output/cases.jsonl`).

## [0.2.0] - 2026-12-08 (Phase 2: RecoverFlow Foundation)
### Added
- Modular FastAPI backend package (`recoverflow/`) with `pydantic-settings` config validation (`recoverflow/core/config.py`), structured JSON logging + `X-Request-ID` correlation (`recoverflow/core/logging.py`), and centralized exception handlers (`recoverflow/core/exceptions.py`).
- SQLAlchemy 2.0 ORM models (`PaymentCase`, `PaymentEvent`, `AuditEntry`, `ChannelHealthState`) in `recoverflow/db/models.py` and repository/service layers (`recoverflow/repositories/`, `recoverflow/services/`).
- Alembic migration setup (`alembic.ini`, `alembic/env.py`, `alembic/versions/0001_initial_schema.py`).
- Liveness (`/health`), database/Redis/Razorpay readiness (`/health/ready`), system info (`/api/v1/system/info`), and database-backed cases endpoints (`/api/v1/cases`).
- Docker Compose (`docker-compose.yml`), `Dockerfile.backend`, `Dockerfile.frontend`, and `.env.example` for PostgreSQL 16 + Redis 7 + FastAPI + Next.js local development.
- Next.js frontend connectivity client (`lib/api-client.ts`), `/api/backend-health` proxy route, cross-platform Python executable resolver (`lib/python-runner.ts`), and `RecoverFlow` branding + live `API: READY` indicator in `NavRail` and `AmbientStatusStrip`.
- Automated pytest suite (`tests/`) covering config validation, health/readiness, Alembic upgrade/downgrade/upgrade migrations, SQLAlchemy unique constraints, and cases API pagination/404s.

### Fixed
- Resolved cross-platform `.venv/bin/python3` hardcoding in `app/api/engine/run-batch/route.ts` and `app/api/run-test-case/route.ts`, replacing shell `exec` with `execFile` and validated arguments.
- Isolated `test_suite.py` tamper and benchmark tests to temporary directories so running tests no longer corrupts committed `output/audit_log.jsonl` or `output/benchmark_results.json`.

