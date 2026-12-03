# NexteRaS — Final Post-Edit Regression Suite Results

Executed after all final code, migration, workflow JSON, and test updates across backend, ML, worker, frontend, Playwright, and security hygiene checks.

| Layer | Exact Command | Result Summary |
| :--- | :--- | :--- |
| **Backend Lint** | `apps/api/.venv/Scripts/ruff.exe check .` | **PASS** — `All checks passed!` |
| **Backend Type Check** | `apps/api/.venv/Scripts/mypy.exe app` | **PASS** — `Success: no issues found in 73 source files` |
| **Backend Unit Suite** | `apps/api/.venv/Scripts/python.exe -m pytest tests/unit` | **PASS** — `126 passed in 63.93s` (includes `test_n8n_automation_security.py`, `test_n8n_workflows_static.py`, `test_observability.py`, `test_ws2d1_worker_infrastructure.py`, `test_portals_interview_analytics.py`) |
| **Live PostgreSQL 17 Integration** | `apps/api/.venv/Scripts/python.exe -m pytest tests/integration/test_database_schema.py tests/integration/test_n8n_outbox_postgres_live.py -v` | **PASS** — `3 passed in 6.14s` (`rowsecurity=true`, outbox dedup & `SKIP LOCKED`, `/users/me/preferences`, RFC 8058 `/preferences/unsubscribe`, `/calendar.ics`, `/ops-health-audit`, `/ingest-batch` & `/expire` CHECK constraints) |
| **ARQ Worker Healthcheck** | `apps/api/.venv/Scripts/python.exe -m app.tasks.worker --healthcheck` *(while worker daemon active)* | **PASS** — `worker_liveness=True database=True redis=True` (exit `0`) |
| **Offline ML Test Suite** | `HF_HUB_OFFLINE=1 PYTHONPATH=. ./apps/api/.venv/Scripts/python.exe -m pytest ml/tests/test_extraction.py ml/tests/test_multilingual.py ml/tests/test_eligibility.py ml/tests/test_verification.py` | **PASS** — `16 passed in 2.17s` |
| **Frontend Unit Tests** | `pnpm --filter @opportunity-os/web test` | **PASS** — `25 passed, 0 failed` (`duration_ms 1046.2464`) |
| **Monorepo TypeScript Check** | `pnpm -r run type-check` | **PASS** — `5/5` workspace packages (`design-tokens`, `shared-config`, `shared-types`, `api-client`, `web`) |
| **Frontend ESLint** | `pnpm --filter @opportunity-os/web run lint` | **PASS** — `No ESLint warnings or errors` |
| **Frontend Production Build** | `pnpm --filter @opportunity-os/web build` | **PASS** — `34/34` routes compiled (`next 15.2.1`) |
| **Phase 8 Full E2E + Public Matrix** | `phase8_full_e2e.py` (against live PG17, Redis, FastAPI `:8000`, rebuilt `next start :3000`) | **PASS** — Journeys `A`–`H` `8/8`, security negative blocks `403`, `9/9` outbox HMAC webhooks, `40/40` public viewport checks (`0` overflows, `0` consoleErrors, `0` pageErrors), `15/15` auth redirects |
| **Phase 8 Auth UI Matrix** | `phase8_protected_ui_matrix.py` (against `localhost:3000`, live FastAPI `:8000`, mock GoTrue `:54399`) | **PASS** — `75/75` authenticated viewport checks (`0` overflows, `0` mobile tab overflows, `0` pageErrors, `0` HTTP 5xx, `0` unintended consoleErrors) |
| **DB & Secret Hygiene** | Regex secret scan over all `80` `git status --short` entries + PG17 query | **PASS** — `0` real secret leaks; `e2e-%` leftover user count = `0` |
