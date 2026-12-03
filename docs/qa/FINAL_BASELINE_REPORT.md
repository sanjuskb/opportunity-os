# NexteRaS — Final Milestone 0 Baseline Report

**Timestamp:** `2026-12-02T13:28+05:30`  
**Git Branch:** `feat/nexteras-complete-architecture` (`HEAD` at `e2ae40b`, `5` commits ahead of `origin/develop`, `35` commits ahead of `origin/main`; uncommitted n8n + Sentry + PostHog + Phase 8 hardening changes present locally).  
**Remote:** `origin` -> `https://github.com/sanjuskb/opportunity-os.git` (`defaultBranchRef`: `main`).

## 1. Independently Reproduced Baseline Checks (Milestone 0)

| Layer | Command | Reproduced Output | Status |
| :--- | :--- | :--- | :--- |
| Backend Lint | `apps/api/.venv/Scripts/ruff.exe check .` | `All checks passed!` | **PASS** |
| Backend Static Types | `apps/api/.venv/Scripts/mypy.exe app` | `Success: no issues found in 73 source files` | **PASS** |
| Backend Unit Suite | `apps/api/.venv/Scripts/python.exe -m pytest tests/unit` | `126 passed in 236.67s` | **PASS** |
| Local PG17 Integration | `pytest tests/integration/test_database_schema.py tests/integration/test_n8n_outbox_postgres_live.py` | `3 passed in 57.14s` | **PASS** |
| Offline ML Suite | `HF_HUB_OFFLINE=1 pytest ml/tests/...` | `16 passed in 15.05s` | **PASS** |
| Frontend Unit Tests | `pnpm --filter @opportunity-os/web test` | `25 passed, 0 failed` | **PASS** |
| Monorepo TypeScript | `pnpm -r run type-check` | `5/5` workspace packages clean | **PASS** |
| Frontend ESLint | `pnpm --filter @opportunity-os/web run lint` | `No ESLint warnings or errors` | **PASS** |
| Frontend Build | `pnpm --filter @opportunity-os/web build` | `34/34` routes compiled cleanly | **PASS** |
| Git Secret History | `git ls-files` & commit history `.env` check | Only `.env*.example` files tracked; `.env` & `apps/web/.env.local` gitignored | **PASS** |

## 2. Live Cloud Infrastructure Baseline Gaps Discovered

1. **Vercel (`sanju's projects`):** No NexteRaS / `opportunity-os` project exists yet (`terraflux`, `fintech`, `vajanas` exist without GitHub repo links). `apps/web/vercel.json` expects Root Directory = `apps/web`.
2. **Railway (`victorious-warmth`, Limited Trial):** Only `@opportunity-os/web` stub exists (undeployed `"Apply 7 changes"`, targeting `main`, no domain). Missing FastAPI backend, ARQ worker, and Redis services. Also `infra/docker/Dockerfile.api` lacks `COPY ml ./ml`, `PYTHONPATH=/app`, and `${PORT:-8000}` binding needed for Railway runtime.
3. **Domain Registrar (`gen.xyz`, domain `terrafluxapp.xyz`):** Root `@` (`216.198.79.1`) and `www` (`a9c9b70491e5a537.vercel-dns-017.com`) actively serve Vercel `terraflux` (`HTTP 307`); `api.terrafluxapp.xyz` points to orphaned `seu42bpg.up.railway.app` (`HTTP 404`). Missing `app.terrafluxapp.xyz` / NexteRaS subdomains and missing SPF/DKIM/DMARC/MX email records.
4. **Resend & Supabase Custom SMTP:** `terrafluxapp.xyz` is not added/verified in Resend (`0` domains); Supabase Custom SMTP currently uses sandbox sender `onboarding@resend.dev`.
5. **Hosted Supabase (`bmaousfsdtqudvmbbhmb`, `ap-northeast-1`, PG `17.12`):** Has `13` migrations (`20261123000001`–`20261130000001`), Free plan (no automatic platform backups — logical `pg_dump` backup required before applying migration `20261201000001`), missing `automation_outbox_events` & `automation_delivery_logs`, and Auth URLs only list `http://localhost:3000`.
6. **n8n Cloud (`https://sanjusk.app.n8n.cloud`, v3.4.1 Trial, `0/1000` executions):** All `15` workflows imported earlier, placeholder `$vars` set, currently hitting `401 sessionExpired=true` on UI interaction (`BLOCKER-001` under investigation via Chrome session).
7. **Sentry & PostHog:** Sentry org `b-v-raju-institute-of-technolo` has both `nexteras-backend` (`4512526832631888`) and `nexteras-frontend` (`4512526832435280`) with `development` events only (awaiting production env/release tags & verification). PostHog Project `781302` (`NexteRaS`) has `"Discard client IP data"` enabled cleanly.
