# 13. PostHog Implementation Report

**Date:** 2026-12-01  
**Branch:** `feat/nexteras-complete-architecture`  
**Project:** `NexteRaS` (`Project ID: 781302`, Region: `US Cloud`, `https://us.posthog.com`)  

---

## 1. Account & Ingestion Setup

- **Project Configuration:** Renamed the free-tier slot project (`781302`) to **`NexteRaS`** in US Cloud (`https://us.i.posthog.com`), avoiding extra billing or secondary organizations.
- **Credential Hygiene:** Configured exclusively with the public write-only project token (`phc_*`, redacted). No personal API keys (`phx_*`) were generated or stored in any repository or browser artifact.
- **Environment Variable Configuration (Redacted):**
  - Root `.env`: `POSTHOG_API_KEY` = Configured, `POSTHOG_HOST` = `https://us.i.posthog.com`, `NEXT_PUBLIC_POSTHOG_KEY` = Configured, `NEXT_PUBLIC_POSTHOG_HOST` = `https://us.i.posthog.com`.
  - `apps/web/.env.local`: `NEXT_PUBLIC_POSTHOG_KEY` = Configured, `NEXT_PUBLIC_POSTHOG_HOST` = `https://us.i.posthog.com`.

---

## 2. Frontend Architecture (`apps/web`)

- **SDK:** `posthog-js@^1.456.2`
- **Core Files:**
  - `apps/web/src/lib/observability/posthog.ts`
  - `apps/web/src/lib/observability/sentry-scrub.ts` (`sanitizePostHogProperties`)
  - `apps/web/src/components/providers/PostHogProvider.tsx` (wrapped in `<Suspense fallback={null}>` and mounted in `apps/web/src/app/layout.tsx`)
  - `apps/web/src/app/settings/page.tsx` (user-facing **Anonymous Product Analytics** consent toggle backed by `nexteras_analytics_consent`)
- **Consent & Privacy Controls:**
  - Manual `$pageview` tracking per route transition (`capture_pageview: false`, `autocapture: false`, `disable_session_recording: true`, `respect_dnt: true`, `person_profiles: 'identified_only'`).
  - `sanitizePostHogProperties` preserves PostHog's required ingestion `token` (`phc_*`) while stripping user/auth tokens (`access_token`, `refresh_token`, `id_token`), passwords, OTPs, emails, phones, names, CGPAs, resume raw text, transcripts, and `$ip`, plus URL query-parameter redaction on `$current_url` / `$referrer`.
  - Pseudonymous identification uses `supabase.user.id` (UUID only) and traits limited to `{ role, preferredLanguage, environment }`, cleanly cleared via `resetPostHogUser()` (`posthog.reset()`) on sign-out.
- **Instrumented Product Events:**
  - `user_signed_up`, `user_logged_in`, `user_logged_out`, `onboarding_started`, `onboarding_step_completed`, `onboarding_completed`, `opportunity_search_performed`, `opportunity_viewed`, `opportunity_saved`, `resume_generation_started`, `resume_generation_completed`, `application_created`, `voice_session_started`.

---

## 3. Backend Architecture (`apps/api`)

- **SDK:** `posthog==8.3.0`
- **Core File:** `apps/api/app/core/observability.py` (`configure_observability`, `track_product_event`, `scrub_posthog_event`, `shutdown_observability`)
- **Configuration:** `disable_geoip=True`, `enable_exception_autocapture=False`, `before_send=scrub_posthog_event`, test suppression under pytest unless `force_in_tests=True`.
- **Instrumented Events:** `canonical_passport_updated`, `resume_generated_from_passport`, `resume_tailored`, `resume_exported` (PDF/DOCX), `application_status_changed`, `human_approval_completed`, `mock_interview_started`, `mock_interview_completed`, `voice_session_completed`, `agent_workflow_started`, `agent_workflow_completed`, `human_approval_requested`.

---

## 4. Live Verification & Discoveries

1. **Defect Caught & Fixed During Live Testing (`400 failed to hydrate events from request`):**
   - Putting `'token'` in `property_denylist` and `SENSITIVE_PROP_KEYS` stripped `properties.token` (`phc_*`), causing `POST https://us.i.posthog.com/e/` to return `HTTP 400`.
   - Fixed in `sentry-scrub.ts` & `posthog.ts` (`sanitizePostHogProperties`) so only `token` values prefixed with `phc_` pass through while non-`phc_` tokens and all sensitive properties are dropped, backed by a regression test in `apps/web/tests/observability.test.js`.
2. **Playwright Full-Journey Verification (Desktop UA Context):**
   - Verified `13/13` PostHog ingestion requests (`https://us.i.posthog.com/e/` and `/i/v0/e/`) returned `HTTP 200 OK`.
   - Verified 1:1 `$pageview` events per visited route (`/login`, `/overview`, `/opportunities`, `/opportunities/[id]`, `/resume`, `/settings`) without duplicates.
   - Verified `user_logged_in`, `$identify`, `$set`, `opportunity_viewed`, `resume_generation_started`, `user_logged_out`, post-logout `distinct_id` reset, and `0` leaked sensitive strings.
3. **PostHog UI Verification Findings (`https://us.posthog.com/project/781302/activity/explore`):**
   - Confirmed all `web` events landed under `NexteRaS` (`781302`) with pseudonymous UUIDs, `environment: development`, `source: web`, and zero PII fields (`email`, `phone`, `rawText`, `transcript`, query secrets absent).
   - **Open Finding — Server-side IP/GeoIP:** PostHog Cloud US Ingestion still extracted `$ip` and GeoIP metadata because `"Discard client IP data"` was not enabled in PostHog Project Settings (and `posthog-js` client `ip: false` is ignored by ingestion). Recommended enabling **"Discard client IP data"** in PostHog `NexteRaS` (`781302`) Project Settings prior to production launch.
   - **Backend `resume_exported` Follow-Up:** Python SDK `track_product_event` returned `HTTP 200` (`events=1 ok=1 drop=0` verified via `debug=True`), though earlier check of the last-24h UI table showed frontend events only; live API `resume_exported` UI visibility will be re-checked during Phase 8 end-to-end verification.
