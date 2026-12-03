# NexteRaS — Phase 11: Pre-Deployment Readiness Checklist (No Premature Deployment Performed)

**Prepared:** 2026-11-30  
**Scope:** Hosting manifests, database cutover readiness, external provider prerequisites, and remaining manual owner tasks prior to go-live. **No deployment to Vercel, Railway/Render, or Docker Hub was performed.**

---

## 1. Repository Deployment Artifacts Audited

| Artifact | Purpose | Observed Configuration |
| :--- | :--- | :--- |
| `apps/web/vercel.json` | Vercel Next.js build & deploy config | `framework: "nextjs"`, `installCommand: "cd ../.. && pnpm install --frozen-lockfile"`, `buildCommand: "cd ../.. && pnpm --filter @opportunity-os/web build"`, `outputDirectory: ".next"` (`34/34` routes verified) |
| `docker-compose.prod.yml` | Containerized API, ARQ Worker, Web & Redis orchestration | Sets `ENVIRONMENT=production`, `DEBUG=false`, `TORCH_NUM_THREADS=4`, `PLAYWRIGHT_HEADLESS=true`, requires `DATABASE_URL`, `SUPABASE_URL`, `NEXT_PUBLIC_*` |
| `infra/docker/Dockerfile.api` | Non-root FastAPI runtime (`nexteras` user) | `python:3.13-slim`, `uv sync --frozen --no-dev --extra automation --extra observability`, healthcheck `GET /api/v1/health` (cold-connect safe now with `5.0s` DB ping timeout + `normalize_async_database_url` handling `?sslmode=require` / `:6543?pgbouncer=true`) |

---

## 2. Deployment Blockers Resolved During Stabilisation

- **`apps/api/app/db/session.py`:** Fixed `?sslmode=require` crash on `asyncpg` + PgBouncer `statement_cache_size=0` for Supabase transaction pooler + `health_check(timeout_seconds=5.0)` for cross-region Supabase TLS handshakes.
- **Hosted Supabase Schema & Catalog:** `36/36` `public` tables with RLS enabled, `13/13` reconciled migrations, hardened LangGraph checkpoint tables (`401` on PostgREST `anon`), `139/139` Environment A + `3/3` Environment B `ready` 384-d embeddings.
- **JWT Clock Drift (`apps/api/app/core/security.py`):** Added `leeway=5` on `jwt.decode` preventing `0.8s` NTP clock-skew `401` errors against Supabase Cloud `ES256` JWKS.

---

## 3. Manual Owner Cutover Checklist (Before Flipping Live Traffic)

1. **Connect `.xyz` Domain & Email Authentication (Blocking Live Signup Emails):**
   - Point `.xyz` DNS records cleanly and verify `mail.<yourdomain>.xyz` in Resend (`SPF`, `DKIM`, `DMARC`, `MX`).
   - Enable Custom SMTP (`smtp.resend.com`) in Hosted Supabase Auth Dashboard and update `Site URL` + `Redirect URLs` to `https://<yourdomain>.xyz/**`.
2. **External OAuth App Production URLs:**
   - Update Google, GitHub, and LinkedIn OAuth app settings with production homepage & Supabase callback URI (`${SUPABASE_URL}/auth/v1/callback`).
3. **Production Hosting Secrets (`Never Commit to Git`):**
   - **Frontend (`Vercel`):** set `NEXT_PUBLIC_APP_URL`, `NEXT_PUBLIC_API_BASE_URL` (HTTPS backend API URL), `NEXT_PUBLIC_SUPABASE_URL`, `NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY` (and `NEXT_PUBLIC_SUPABASE_ANON_KEY`).
   - **Backend & Worker (`Docker / Render / Cloud Run / VPS`):** set `ENVIRONMENT=production`, `DEBUG=false`, `DATABASE_URL` (Hosted Supabase Pooler/Direct URL), `REDIS_URL` (managed TLS Redis), `CORS_ORIGINS=["https://<yourdomain>.xyz"]`, `SUPABASE_URL`, `SUPABASE_JWT_AUDIENCE=authenticated`, `SUPABASE_SERVICE_ROLE_KEY`, `GEMINI_API_KEY`, `OLOSTEP_API_KEY`, `CRUSTDATA_API_KEY`, `RESEND_API_KEY`, `PLAYWRIGHT_SANDBOX_ALLOWED_HOSTS` (exclude `localhost,127.0.0.1` unless Sandbox portal runs on production domain), `SENTRY_DSN`, `POSTHOG_API_KEY`.
4. **Post-Deploy Verification Gate:**
   - Verify `GET https://<api-host>/api/v1/health` -> `database_connected: true`, `redis_connected: true`.
   - Smoke-test real signup email delivery via Resend Logs (`Delivered`), Google/GitHub/LinkedIn OAuth login, Environment A read-only discovery, and Sandbox Environment B flow.
5. **Intentionally Deferred Scope (Separate Future Phases):**
   - **n8n Cloud Pro** automated scheduling & notifications.
   - **DigiLocker / NAD** institutional credential verification.
