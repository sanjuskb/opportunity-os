# NexteRaS × n8n — Known Limitations & Explicit Deferrals

## 1. n8n Cloud Trial Tier (`v3.4.1`, `14 days left`, `0/1000 Executions`)
- **Public REST API Locked on Trial:** `/settings/api` displays `"Upgrade to use API"` on the active 14-day free trial. Workflow imports and variable creation must be performed through the authenticated web UI until upgrading to n8n Pro.
- **Monthly Execution Budget (`1000` executions on trial):** All `15` imported workflows are intentionally kept **Unpublished / Inactive** locally and in `sanjusk.app.n8n.cloud` (`0/1000` consumed). High-frequency schedules (`WF-03a`, `WF-07`, `WF-10`) should not be activated continuously until production launch or Pro upgrade.
- **No Built-In `resendApi` Node/Credential Type in `v3.4.1`:** Catalog inspection across `540` n8n credential types confirmed `resendApi` is unavailable. `WF-00b` uses native `httpRequest` + `httpBearerAuth` targeting `https://api.resend.com/emails`.

## 2. Cloud Workflow Sync vs. Repo Blueprints (`BUG-013`)
- While the `15` sanitized workflow blueprints (`infra/n8n/workflows/*.json`) already include `"inputSource": "passthrough"` on all `9` `executeWorkflowTrigger` `v1.1` nodes (verified by `test_n8n_workflows_static.py`), the drafts imported earlier into `sanjusk.app.n8n.cloud` still need either UI adjustment (`Input data mode` → `Accept all data`) or re-import of the updated JSON files, plus manual binding of user `httpBearerAuth` credentials (Resend API key + `N8N_SERVICE_TOKEN`).
- Re-checking `WF-00b` trigger UI and verifying `resume_exported` in PostHog `project/781302/activity/events` via Chrome DevTools paused cleanly because Chrome requested a new `"Allow remote debugging?"` user approval following a mid-session server restart.

## 3. Intentional Pre-Deployment Deferrals (User Scope Boundaries)
- **No Production Deployment:** Neither Next.js (`Vercel`) nor FastAPI/ARQ (`Railway`) has been deployed.
- **No Custom `.xyz` Domain or Resend Verification:** Domain DNS (`SPF`/`DKIM`/`DMARC`) and production Resend SMTP sending remain deferred per explicit user instructions. `NEXTERAS_API_BASE_URL` and `RESEND_FROM_EMAIL` in n8n `$vars` currently hold safe placeholder `.example.com` values.
- **No n8n Pro Promo Redemption:** Billing, upgrade plans, and promotional codes remain untouched.

## 4. Architecture & Runtime Notes
- **Next.js 15 `127.0.0.1` vs `localhost` Loopback Normalization:** Next.js 15's internal `NextURL.parseURL()` rewrites `127.0.0.1` to `localhost` during Edge middleware redirects (`next-url.js`). Public marketing `<Link>` CTAs targeting protected routes now use `prefetch={false}` (eliminating all unauthenticated RSC prefetch console errors across public pages), while production deployments on custom domains (`nexteras.xyz`) preserve exact hostnames via `buildSameOriginRedirectUrl`.
- **Single-Host E2E Test Dependencies:** Phase 8 E2E and Playwright browser verification ran against local PostgreSQL 17, local Redis, local FastAPI (`127.0.0.1:8000`), and local Next.js (`127.0.0.1:3000` / `localhost:3000`) with an ephemeral mock GoTrue HTTP server (`127.0.0.1:54399`) for authenticated browser sessions. Hosted production Supabase Auth OAuth flows require live production callback URLs after deployment.
