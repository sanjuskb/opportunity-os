# 11 — Deployment, Infrastructure & CI/CD Architecture

NexteRaS transitioned from local development (`docker-compose.local.yml`) to a **live production cloud deployment (`2026-12-03`)** across Vercel, Railway, Hosted Supabase, Resend, n8n Cloud, Sentry EU DE, PostHog US, and Gen.xyz DNS, while keeping legacy `terrafluxapp.xyz` records completely untouched.

---

## 1. Live Production Topology & Verified Endpoints

| Service Tier | Platform & Project / Target | Production Address | Runtime / Image Details | Status |
|---|---|---|---|---|
| **Web Frontend** | **Vercel** (`nexteras`, `sanjus-projects-ad03de60`) | `https://nexteras.terrafluxapp.xyz` (+ `nexteras-eosin.vercel.app`) | Root dir `apps/web` (`apps/web/vercel.json`); auto-deploys `main` via `pnpm --filter @opportunity-os/web build` (`Next.js 15.5.29` / `React 19.0.9`). | `[VERIFIED CONFIGURED]` (documented live in `FINAL_DEPLOYMENT_REPORT.md`) |
| **Backend API** | **Railway** (`nexteras-api` in `victorious-warmth` / `production`) | `https://api.nexteras.terrafluxapp.xyz` (+ `.up.railway.app`) | Container built from `infra/docker/Dockerfile.api` (`python:3.13-slim`, `uv sync --frozen --extra automation --extra observability`, slim image without `torch`). Serves Uvicorn port `8000`. | `[VERIFIED CONFIGURED]` |
| **Background Worker** | **Railway** (`nexteras-worker`) | Internal worker daemon (no public ingress) | Container built from `infra/docker/Dockerfile.worker` (`3.6 GB`, `python:3.13-slim`, CPU `torch` wheel + `sentence-transformers` + Playwright `--only-shell` + `libatomic1`, `TORCH_NUM_THREADS=4`). Runs `python -m app.tasks.worker`. | `[VERIFIED CONFIGURED]` |
| **Queue & Cache** | **Railway** (`Redis` + `redis-volume`) | Internal private `REDIS_URL` | Stateful Redis 7 supporting ARQ queues, fixed-window rate limits, and 30s single-use voice tickets. | `[VERIFIED CONFIGURED]` |
| **Database, Auth & Storage** | **Hosted Supabase** (`bmaousfsdtqudvmbbhmb`, `ap-northeast-1`, Free Plan) | Supabase Pooler + GoTrue + S3 Storage | PostgreSQL `17.12` (`pgvector`), `14/14` SQL migrations, private `resumes` bucket (`5 MB`), Auth (`Email`, `Google`, `GitHub`, `LinkedIn OIDC`). Manual `pg_dump` backups required (`BLOCKER-003`). | `[VERIFIED CONFIGURED]` |
| **Email & Custom SMTP** | **Resend** (`mail.nexteras.terrafluxapp.xyz`) | `smtp.resend.com:465` + `https://api.resend.com/emails` | Sending address `notifications@mail.nexteras.terrafluxapp.xyz` with verified SPF, DKIM, and Return-Path DNS records. | `[VERIFIED CONFIGURED]` |
| **Workflow Engine** | **n8n Cloud** (`https://sanjusk.app.n8n.cloud`, `v3.4.1` Trial) | `/webhook/nexteras-events` (`WF-00a`) | `15/15` workflows imported and Published under Trial execution budget (`1,000`/month); Pro promo untouched. | `[VERIFIED CONFIGURED]` |
| **Observability** | **Sentry (EU DE)** & **PostHog (US Cloud `project/781302`)** | `o4512526480834560.ingest.de.sentry.io`, `us.i.posthog.com` | PII/IP scrubbing ON; Sentry alerts + 5 PostHog dashboards active. | `[VERIFIED CONFIGURED]` |
| **DNS Zone** | **Gen.xyz** (`terrafluxapp.xyz`, `domainid=126365`) | Isolated subdomains only | `3` NexteRaS records (`nexteras`, `api.nexteras`, `_railway-verify.api.nexteras`) + `3` Resend records + `4` original Terraflux records preserved untouched. | `[VERIFIED CONFIGURED]` |

---

## 2. Containerization, Local Compose & Unused Cloud Run Manifests

1. **Dockerfiles (`infra/docker/`):**
   - `Dockerfile.api`: Non-root user `nexteras`, copies `uv.lock`, installs slim runtime deps (no `torch`), copies `app` & `ml`, healthchecks `/api/v1/health`.
   - `Dockerfile.worker`: Optimized by `fd28150` from `8.68 GB` down to **`3.6 GB`** using `--extra-index-url https://download.pytorch.org/whl/cpu` and `playwright install chromium --only-shell --with-deps`, healthchecks `python -m app.tasks.worker --healthcheck`.
   - `Dockerfile.web`: Multi-stage `node:22-alpine` + `pnpm@12.4.2`, builds `.next/standalone` server (`node apps/web/server.js`).
   - `Dockerfile.ml`: Proposed `python:3.11-slim` ML container pinning `torch==2.15.0+cpu` and running `pytest ml/tests`.
2. **Docker Compose Files (3 Modes):**
   - `docker-compose.local.yml`: Non-conflicting local dev Postgres 17 (`pgvector/pgvector:pg17` mapped to port `54332`) + Redis 7 (`6379`) + `infra/docker/init-local-db.sql` bootstrap (`auth`/`storage`/`extensions` compatibility shim).
   - `docker-compose.yml`: Full 4-service compose expecting local Supabase CLI network (`supabase_network_opportunity-os`).
   - `docker-compose.prod.yml`: Self-hosted production reference compose enforcing required `DATABASE_URL`, `SUPABASE_URL`, memory limits (`1536M` API, `2560M` worker). `[VERIFIED CONFIGURED]`
3. **Cloud Run Manifests (`infra/cloudrun/`):**
   - `api-service.yaml` (`2Gi` RAM, `minScale: 1`, `timeoutSeconds: 300`) and `worker-job.yaml` (`4Gi` RAM, `timeoutSeconds: 300`). **[DEPRECATED / UNUSED in current live prod]**: Live backend & worker deploy on **Railway**, not Google Cloud Run.

---

## 3. Environment Variables Inventory (Names Only — Zero Secret Values!)

### 3.1 Verified Variable Names Read by Actual Code (`config.py`, `env.ts`, `AuthProvider.tsx`, `posthog.ts`)
- **Frontend (`apps/web`):** `NEXT_PUBLIC_SUPABASE_URL`, `NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY` (or `NEXT_PUBLIC_SUPABASE_ANON_KEY`), `NEXT_PUBLIC_API_BASE_URL`, `NEXT_PUBLIC_ALLOW_DEV_BYPASS`, `NEXT_PUBLIC_SENTRY_DSN`, `NEXT_PUBLIC_SENTRY_ENVIRONMENT`, `NEXT_PUBLIC_SENTRY_RELEASE`, `NEXT_PUBLIC_POSTHOG_KEY`, `NEXT_PUBLIC_POSTHOG_HOST`, `SENTRY_ORG`, `SENTRY_PROJECT`, `SENTRY_AUTH_TOKEN`, `STANDALONE`, `DOCKER_BUILD`.
- **Backend & Worker (`apps/api`):** `ENVIRONMENT`, `DEBUG`, `LOG_LEVEL`, `APP_NAME`, `CORS_ORIGINS`, `DATABASE_URL`, `REDIS_URL`, `SUPABASE_URL`, `SUPABASE_ANON_KEY` (alias `SUPABASE_PUBLISHABLE_KEY`), `SUPABASE_SERVICE_ROLE_KEY` (alias `SUPABASE_SECRET_KEY`), `SUPABASE_JWT_SECRET` (alias `JWT_SECRET`), `SUPABASE_JWT_AUDIENCE`, `SUPABASE_JWT_ISSUER`, `SUPABASE_JWKS_URL`, `SUPABASE_STORAGE_BUCKET`, `LOCAL_RESUME_STORAGE_DIR`, `VOICE_TICKET_TTL_SECONDS`, `VOICE_MAX_MESSAGE_BYTES`, `ARQ_MAX_CONCURRENT_TASKS`, `ARQ_TASK_TIMEOUT_SECONDS`, `ARQ_MAX_TRIES`, `EMBEDDING_BACKFILL_BATCH_SIZE`, `EMBEDDING_STALE_PENDING_SECONDS`, `TORCH_NUM_THREADS`, `ML_MATCHING_MODEL_PATH`, `ML_MAX_LOADED_MODELS`, `ENABLE_PRETRAINED_NLI`, `GEMINI_API_KEY`, `GEMINI_FALLBACK_API_KEYS`, `GEMINI_MODEL`, `GEMINI_FALLBACK_MODELS`, `GEMINI_EMBEDDING_MODEL`, `GEMINI_LIVE_MODEL`, `GEMINI_LIVE_WEBSOCKET_URL`, `OLOSTEP_API_KEY`, `OLOSTEP_API_BASE_URL`, `OLOSTEP_WEBHOOK_SECRET`, `CRUSTDATA_API_KEY`, `CRUSTDATA_API_BASE_URL`, `CRUSTDATA_API_VERSION`, `RATE_LIMIT_REQUESTS_PER_MINUTE`, `PLAYWRIGHT_HEADLESS`, `PLAYWRIGHT_TIMEOUT_MS`, `PLAYWRIGHT_SCREENSHOT_DIR`, `PLAYWRIGHT_STORAGE_STATE_DIR`, `PLAYWRIGHT_SANDBOX_ALLOWED_HOSTS`, `SANDBOX_PORTAL_BASE_URL`, `NEXT_PUBLIC_APP_URL`, `PORTAL_INVITE_CODE`, `RESEND_API_KEY`, `SENTRY_DSN`, `POSTHOG_API_KEY`, `POSTHOG_HOST`, `N8N_WEBHOOK_BASE_URL`, `N8N_WORKFLOW_WEBHOOK_PATHS`, `WEBHOOK_HMAC_SECRET`, `WEBHOOK_HMAC_PREVIOUS_SECRET`, `WEBHOOK_REPLAY_WINDOW_SECONDS`, `N8N_SERVICE_TOKEN`, `N8N_SERVICE_TOKEN_PREVIOUS`, `UNSUBSCRIBE_SIGNING_SECRET`, `OUTBOX_DISPATCH_BATCH_SIZE`.
- **CRITICAL DOC vs CODE ENV NAME DISCREPANCY:** `docs/qa/FINAL_INFRASTRUCTURE_INVENTORY.md` documents Vercel/Railway variable names `NEXT_PUBLIC_API_URL`, `FRONTEND_URL`, `PUBLIC_API_URL`, `ALLOWED_ORIGINS`, and `N8N_WEBHOOK_URL`. Grep across all `apps/` and `packages/` confirms those exact aliases do **not** exist in source code (`config.py` has `extra="ignore"` and reads `CORS_ORIGINS` and `N8N_WEBHOOK_BASE_URL`, while frontend reads `NEXT_PUBLIC_API_BASE_URL`).

---

## 4. CI/CD Workflows (`.github/workflows/`) `[VERIFIED CONFIGURED]`

- **`ci.yml`:** Triggers on push/PR to `main` and `develop` with concurrency cancellation, calling:
  1. `frontend-checks.yml`: Node `22`, `pnpm 12.4.2`, frozen install, `pnpm run type-check`, `pnpm run lint`, `pnpm run test`, `pnpm --filter @opportunity-os/web build`.
  2. `backend-checks.yml`: Two jobs: (a) Python `3.13` + `uv`: `ruff check .`, `ruff format --check .`, `mypy app`, `pytest tests/unit -q`; (b) Python `3.12`: runs offline ML tests (`test_extraction.py`, `test_multilingual.py`, `test_eligibility.py`, `test_verification.py`).
  3. `security-checks.yml`: `gitleaks/gitleaks-action@v2` scanning full Git history (`fetch-depth: 0`) against `.gitleaks.toml`.
- **Auto-Deploy Pipeline:** Pushes merged into `main` trigger automatic rebuild & rollout on both **Vercel** (`nexteras`) and **Railway** (`nexteras-api` + `nexteras-worker`).
