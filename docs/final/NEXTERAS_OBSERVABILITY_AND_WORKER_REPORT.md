# NexteRaS — Observability & Background Worker Report

**Worker Modules:** `apps/api/app/tasks/{worker.py,jobs.py}`
**Observability Modules:** `apps/api/app/core/observability.py`, `apps/api/app/core/config.py`, `apps/api/app/db/session.py`

---

## 1. ARQ Background Worker Architecture & Verification

1. **Worker Configuration (`settings`):**
   - Broker / Queue: Redis (`REDIS_URL=redis://127.0.0.1:6379/0`)
   - Concurrency & Safety: `ARQ_MAX_CONCURRENT_TASKS = 1`, `ARQ_TASK_TIMEOUT_SECONDS = 300`, `ARQ_MAX_TRIES = 3`
   - Offline Embedding Runtime: `TORCH_NUM_THREADS = 4`, `HF_HUB_OFFLINE = 1`, `ML_MATCHING_MODEL_PATH = ml/artifacts/minilm-nexteras-v1`, `ML_MAX_LOADED_MODELS = 1`
2. **Registered Task Handlers (`apps/api/app/tasks/jobs.py` & `worker.py`):**
   - `process_uploaded_resume`: Extracts uploaded resume metadata and upserts `384`-d MiniLM vectors into `public.student_embeddings`.
   - `run_olostep_research_job`: Runs background Environment A web discovery via `IntelligenceService.research_opportunities` and writes user `notifications`.
   - `sync_crustdata_company`: Refreshes firmographic & hiring-velocity records via `CrustdataClient`.
   - `aggregate_analytics_metrics`: Aggregates `profiles`, `opportunities`, and `applications` counts into `public.analytics_events` (`event_name="platform_metrics_snapshot"`).
   - `refresh_live_opportunities_and_monitors`: Scheduled cron task synchronizing live Olostep/Crustdata catalog + Watchtower deltas.
   - `check_opportunity_deadlines`: Scheduled deadline alert evaluator.
3. **Live Runtime Proof After Final Edits:**
   - **Healthcheck (`python -m app.tasks.worker --healthcheck`):** Exited `0` with `worker_liveness=True database=True redis=True`.
   - **Live Redis Enqueue + Worker Execution (`cleanup_and_check_arq.py` against live worker):**
     - `aggregate_analytics_metrics` -> `{"status": "aggregated", "total_users": 10, "total_opportunities": 115, "total_applications": 5}`
     - `check_opportunity_deadlines` -> `{"checked": 0, "created": 0}`
   - **Unit & Integration Tests:** Covered by `test_ws2d1_worker_infrastructure.py`, `test_ws2d2_embedding_tasks.py`, `test_ws2d3_backfill_pipeline.py`, and `test_automation_jobs_ws7_ws9.py`.

---

## 2. Observability, Product Analytics & Lifecycle Cleanup

1. **First-Party PostgreSQL Telemetry (`public.analytics_events`):**
   - `track_product_event` and FastAPI endpoint `GET /api/v1/analytics/overview` / `POST /api/v1/analytics/events` record real funnel events directly in PostgreSQL (`3` analytics events observed for User A in E2E + worker platform snapshots).
2. **External Observability Hooks (`core/observability.py`):**
   - `configure_observability(cfg)` cleanly calls `shutdown_observability()` before re-initializing PostHog so reload/test lifecycles never leak background threads.
   - **Current `.env` Credential State (Verified Directly):** Both `SENTRY_DSN` and `POSTHOG_API_KEY` are unset/empty in `.env` (`config.py` defaults `SENTRY_DSN=""`, `POSTHOG_API_KEY=""`, `POSTHOG_HOST="https://us.i.posthog.com"`), and `apps/web/src` contains zero client-side Sentry/PostHog SDK imports. External error/event forwarding activates automatically once production DSN/API keys are supplied; runtime safety is unaffected when omitted.
3. **FastAPI Readiness & Dependency Health:**
   - `/api/v1/health` returns build version and active environment.
   - `/api/v1/health/ready` checks live PostgreSQL (`SELECT 1`) and Redis (`PING` with `2.0s` timeout), failing cleanly with HTTP `503` if either dependency is unavailable.
