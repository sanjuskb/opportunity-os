# 12. Sentry Implementation Report

**Date:** 2026-12-01  
**Branch:** `feat/nexteras-complete-architecture`  
**Organization:** `b-v-raju-institute-of-technolo` (EU region, `ingest.de.sentry.io`)  

---

## 1. Account, CLI & Project Setup

- **Sentry CLI (`v0.51.0`):** Installed locally and authenticated against org `b-v-raju-institute-of-technolo` via user-approved OAuth device login (`sentry auth status`: Authenticated, 1 organization). The one-time handoff string was never written to repository files or logs.
- **Projects Created & Verified:**
  - **Frontend Project:** `nexteras-frontend` (`platform: javascript-nextjs`, Project ID: `4512526832435280`)
  - **Backend Project:** `nexteras-backend` (`platform: python-fastapi`, Project ID: `4512526832631888`)
- **Environment Variable Configuration (Redacted):**
  - Root `.env`: `SENTRY_DSN` = Configured (backend), `NEXT_PUBLIC_SENTRY_DSN` = Configured (frontend).
  - `apps/web/.env.local`: `NEXT_PUBLIC_SENTRY_DSN` = Configured (browser-safe DSN only; no auth tokens or backend keys).
  - `.env.example`, `apps/web/.env.local.supabase-cloud.example`, `apps/web/.env.local.supabase-local.example`, `docker-compose.prod.yml`: Updated with empty placeholder declarations only; no live credentials committed.
  - Pre-modification backups stored in gitignored `logs/env_backups/`.

---

## 2. Backend & ARQ Worker Integration (`apps/api`)

- **SDK:** `sentry-sdk==3.0.1` (`FastApiIntegration`, `HttpxIntegration`, and `ArqIntegration` enabled in worker mode).
- **Files Updated:**
  - `apps/api/app/core/observability.py`
  - `apps/api/app/core/config.py`
  - `apps/api/app/tasks/worker.py`
  - `apps/api/app/agents/orchestrator.py`
  - `apps/api/tests/unit/test_observability.py`
- **Privacy & Payload Filtering (`sentry-sdk 3.0` native `data_collection` + custom hooks):**
  - `data_collection` configured with `user_info: False`, `cookies: {"mode": "off"}`, `http_headers.request` denylist (`authorization`, `cookie`, `set-cookie`, `x-api-key`, `apikey`, `x-olostep-secret`, `x-supabase-auth`, `x-forwarded-for`, `x-real-ip`, `forwarded`), `http_bodies: []`, `url_query_params` denylist (`token`, `otp`, `password`, `code`, `api_key`, etc.), `gen_ai` inputs/outputs disabled, `mcp` inputs/outputs disabled, `database_query_data: False`, `queues: False`, `stack_frame_variables: {"mode": "off"}`, and `max_request_body_size: "never"`.
  - `before_send` (`scrub_sentry_event`) drops expected `ProblemDetailError` `<500` domain responses to limit alert noise and recursively strips credentials (`Bearer`, JWT, `phc_`/`phx_`, `sntry*`, Gemini/Resend keys), resume text, interview transcripts, and user PII (retaining pseudonymous UUID `user.id` only when present).
  - `before_send_span` (`scrub_sentry_transaction`) applies equivalent scrubbing on spans (`traces_sample_rate=0.1` in production, `0.0` in development).
  - Test isolation: `_running_under_pytest()` skips network emission during unit tests unless `force_in_tests=True`.

---

## 3. Frontend Next.js Integration (`apps/web`)

- **SDK:** `@sentry/nextjs@^11.21.0` wired via Next.js 15 instrumentation and error boundaries.
- **Files Created / Updated:**
  - `apps/web/src/lib/observability/sentry-scrub.ts` (shared scrubbing rules, `getSharedSentryOptions()`, `beforeSend`, `beforeSendSpan`)
  - `apps/web/src/instrumentation-client.ts` (client initialization + `onRouterTransitionStart` export)
  - `apps/web/src/instrumentation.ts` (server/edge runtime registration + `onRequestError` hook)
  - `apps/web/sentry.server.config.ts` and `apps/web/sentry.edge.config.ts`
  - `apps/web/src/app/error.tsx` and `apps/web/src/app/global-error.tsx` (`Sentry.captureException` in error boundaries)
  - `apps/web/next.config.ts` (wrapped with `withSentryConfig` from `@sentry/nextjs/config`, source-map upload disabled unless `SENTRY_AUTH_TOKEN` is intentionally set in CI)
  - `apps/web/tests/observability.test.js`

---

## 4. Live Verification Results (CLI + Chrome Dashboard UI)

Temporary local verification triggers (`_verify-sentry-backend`, `_verify_sentry_worker_error`, `verify-sentry-local`) were executed in development mode and completely removed after verification:

| Target | Issue Key | Environment & Release | Verified Telemetry & Privacy |
| :--- | :--- | :--- | :--- |
| Frontend (`nexteras-frontend`) | `NEXTERAS-FRONTEND-1` | `development`, `nexteras-web@0.1.0` | React stack trace (`VerifySentryPage`), `url` query params redacted (`token=[Filtered]`, `otp=[Filtered]`), navigation breadcrumb filtered, no cookies/PII/local vars (`count: 1`). |
| FastAPI (`nexteras-backend`) | `NEXTERAS-BACKEND-1` | `development`, `nexteras-api@0.1.0` | `service: api`, `router.py` stack trace, headers `Authorization`/`Cookie`/`X-Api-Key`=`[Filtered]`, query `token`/`otp`=`[Filtered]`, request body completely omitted, zero PII (`count: 1`). |
| ARQ Worker (`nexteras-backend`) | `NEXTERAS-BACKEND-2` | `development`, `nexteras-worker@0.1.0` | `service: worker`, `mechanism: arq`, `arq_task_id: verify_sentry_worker_once`, `worker.py:203` stack trace, zero `vars` captured, zero PII/transcripts (`count: 1`). |

---

## 5. Remaining Pre-Deployment Notes

- Production `SENTRY_DSN` and `NEXT_PUBLIC_SENTRY_DSN` must be configured in Railway and Vercel environment variables prior to public release.
- Source-map upload (`SENTRY_AUTH_TOKEN`) remains optional and intentionally omitted to avoid adding organization-wide tokens locally; if CI source-map uploads are desired later, provision a least-privilege project CI token in GitHub/Vercel build settings only.
