# NexteRaS — Phase 7: Observability & Environment Classification Readiness

**Audited:** 2026-11-30  
**Scope:** Backend (`apps/api/app/core/observability.py`, `app/core/config.py`), Frontend (`apps/web`), and `.env` / `apps/web/.env.local` secret hygiene.

---

## 1. Sentry & PostHog Integration Status

| Layer | Implementation State | Credential State in `.env` | Assessment & Behavior |
| :--- | :--- | :--- | :--- |
| **Backend Error Tracking (Sentry)** | Implemented in `apps/api/app/core/observability.py` (`sentry_sdk.init` with `FastApiIntegration`, `HttpxIntegration`, `send_default_pii=False`, `traces_sample_rate=0.1` in prod) | `SENTRY_DSN` not set (`""` default) | Fails safely / dormant when `SENTRY_DSN` is empty (`No-op`). Activate in production simply by setting `SENTRY_DSN`. |
| **Backend Product Telemetry (PostHog)** | Implemented in `apps/api/app/core/observability.py` (`track_product_event`) and invoked in `router.py` (`canonical_passport_updated`, `approval_decided`, `resume_generated_from_passport`, `resume_tailored`), `portals.py` (`interview_session_started`), `sandbox.py` (`sandbox_application_submitted`) | `POSTHOG_API_KEY` not set (`""` default) | Dormant when unset. Inspected all 6 call sites: only sends opaque `UUID`s, numeric scores, booleans, `language`, and `confirmationCode` — **zero emails, phones, names, or PII** emitted. |
| **Frontend Error & Client Telemetry** | `apps/web/next.config.ts` enforces HTTP security headers (`X-Frame-Options: DENY`, `nosniff`, `Referrer-Policy`, `Permissions-Policy`) | Not configured in `apps/web/.env.local` | No client `sentry.*.config.ts` or browser PostHog SDK bundled; backend owns product event telemetry safely without client-side key bloat. |

---

## 2. Environment Variable Classification Matrix

Verified programmatically via `phase7_env_audit.py` across `52` root `.env` keys and `5` `apps/web/.env.local` keys (**zero secrets printed or leaked**):

### A. Public Browser-Safe Variables (`apps/web/.env.local` & `NEXT_PUBLIC_*`)
- `NEXT_PUBLIC_APP_URL` — Public site base URL (`http://localhost:3000` locally; change to production HTTPS origin before deployment)
- `NEXT_PUBLIC_API_BASE_URL` — Public API proxy/base URL (`http://localhost:8000/api/v1` locally)
- `NEXT_PUBLIC_SUPABASE_URL` — Public Supabase project HTTPS endpoint
- `NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY` / `NEXT_PUBLIC_SUPABASE_ANON_KEY` — Public RLS-governed Supabase client keys (must be paired with strict PostgreSQL RLS, verified `36/36` public tables + `4` `storage.objects` policies)

### B. Server-Only Secrets (`secret_server_only`, Never Expose to Frontend)
- `DATABASE_URL`, `TEST_DATABASE_URL`, `DIRECT_URL`, `HOSTED_DATABASE_URL`, `HOSTED_DIRECT_URL`
- `REDIS_URL`
- `SUPABASE_SERVICE_ROLE_KEY`, `SUPABASE_JWT_SECRET`, `SUPABASE_ANON_KEY`
- `GEMINI_API_KEY`, `GEMINI_FALLBACK_API_KEYS`
- `OLOSTEP_API_KEY`, `CRUSTDATA_API_KEY`, `GOOGLE_CLIENT_SECRET`, `RESEND_API_KEY`
- *(Production Add-Ons)*: `SENTRY_DSN`, `POSTHOG_API_KEY`, `PORTAL_INVITE_CODE`

### C. Local-Only vs Production-Overridable Runtime Configuration (`config_non_secret`)
- **Must Change for Production Deployments:** `ENVIRONMENT=production`, `DEBUG=false`, `CORS_ORIGINS` (exact production `.xyz` / Vercel origins), `NEXT_PUBLIC_APP_URL`, `NEXT_PUBLIC_API_BASE_URL`, `DATABASE_URL` (Hosted Supabase / PgBouncer URL — now safe via `normalize_async_database_url` + `statement_cache_size=0`), `REDIS_URL` (managed TLS Redis), `SANDBOX_PORTAL_BASE_URL`, `PLAYWRIGHT_SANDBOX_ALLOWED_HOSTS`, `HF_HUB_OFFLINE`.
- **Safe Operational Defaults:** `ML_MATCHING_MODEL_PATH`, `ML_MAX_LOADED_MODELS`, `TORCH_NUM_THREADS`, `ARQ_MAX_CONCURRENT_TASKS`, `ARQ_TASK_TIMEOUT_SECONDS`, `PLAYWRIGHT_HEADLESS`, `SUPABASE_STORAGE_BUCKET`, `CRUSTDATA_API_VERSION`.

---

## 3. Cleanliness Guarantee

`apps/web/.env.local` was verified to contain strictly the `5` `NEXT_PUBLIC_*` variables with **zero server secrets**. `.gitignore` protects `.env` and `.env.local` from repository commits.
