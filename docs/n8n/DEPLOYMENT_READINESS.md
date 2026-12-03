# NexteRaS × n8n — Production Deployment Readiness Checklist

**Policy Note:** No deployment actions (Vercel, Railway, domain DNS, or git push) have been executed. Complete every prerequisite below in order before activating any workflow in n8n Cloud.

## 1. Database & Backend Prerequisites

1. **Apply Database Migrations on Production Supabase:**
   - Apply `supabase/migrations/20261201000001_n8n_automation_outbox_and_consent.sql` (plus all prior migrations in order).
   - Verify RLS is enabled on `public.automation_outbox_events`, `public.automation_delivery_logs`, and `public.user_preferences`.
2. **Provision Backend Production Secrets (Railway):**
   - `WEBHOOK_HMAC_SECRET` (high-entropy random 32+ byte hex; set `WEBHOOK_HMAC_PREVIOUS_SECRET` during key rotation)
   - `N8N_SERVICE_TOKEN` (dedicated non-Supabase-service-role scoped bearer token shared only between FastAPI and n8n; set `N8N_SERVICE_TOKEN_PREVIOUS` for zero-downtime rotation)
   - `UNSUBSCRIBE_SIGNING_SECRET` (dedicated HMAC secret for stateless RFC 8058 unsubscribe tokens)
   - `N8N_WEBHOOK_BASE_URL` = your production n8n Cloud webhook origin (once webhooks are published)
   - `N8N_WORKFLOW_WEBHOOK_PATHS` = JSON map or keep default `/webhook/nexteras-events` (`WF-00a` single-router ingress)
   - `NEXT_PUBLIC_APP_URL` = `https://<your-production-domain>` (used for `.ics` links and RFC 8058 unsubscribe URLs)
   - `OUTBOX_DISPATCH_BATCH_SIZE=25`, `WEBHOOK_REPLAY_WINDOW_SECONDS=300`
3. **Verify FastAPI + ARQ Worker:**
   - Confirm ARQ worker runs alongside FastAPI in Railway (`python -m app.tasks.worker`) and passes `python -m app.tasks.worker --healthcheck` (`worker_liveness=True database=True redis=True`) so `dispatch_outbox_events` drains queued events every `60s` and `purge_automation_logs` retains compliance hygiene (`90` days).

## 2. External Provider Prerequisites

1. **Resend Domain & SMTP Setup (Deferred per User Plan):**
   - Verify custom `.xyz` sending domain DNS records (`DKIM`, `SPF`, `DMARC`) in Resend before switching emails from sandbox to production.
2. **n8n Cloud Variables (`Personal` / Production Project):**
   - Update non-secret `$vars` in n8n UI (`/variables`):
     - `NEXTERAS_API_BASE_URL` → live `https://api.<your-domain>`
     - `RESEND_FROM_EMAIL` → `notifications@<verified-sending-domain>`
   - Ensure n8n Variables hold ONLY non-secret runtime values (never DB URLs, JWT secrets, or service-role keys) unless gated as paid/encrypted secrets.
3. **n8n Cloud Credentials (Never Exported to Git):**
   - Create **`Header Auth` / `Bearer Auth` (`httpBearerAuth`)** credential for Resend API (`Authorization: Bearer <RESEND_API_KEY>`) and attach it to **`Send Email via Resend API`** inside `WF-00b`.
   - Create **`Bearer Auth` (`httpBearerAuth`)** credential for **`N8N_SERVICE_TOKEN`** and bind it to internal API HTTP Request nodes (`WF-01`..`WF-10`).
   - Provide `WEBHOOK_HMAC_SECRET` (and optional `WEBHOOK_HMAC_PREVIOUS_SECRET`) via n8n Variables/Credentials (never hardcoded) for `WF-00a`'s signature verification node.
   - If enabling AI extraction in `WF-03a`, bind Gemini API credential (`<untrusted_opportunity_description>` isolation already embedded).

## 3. n8n Cloud Activation Sequence

1. **Sync Trigger Fixes (`BUG-013`):** Re-import updated sub-workflows (`WF-00b`, `WF-01`, `WF-02`, `WF-04`, `WF-05`, `WF-06a`, `WF-06b`, `WF-08`, `WF-09b`) or ensure `"Input data mode"` is set to **`Accept all data`** (`"inputSource": "passthrough"`) on every `Execute Sub-Workflow Trigger`.
2. **Publish Bottom-Up:**
   - First publish `WF-10` (global error handler) and verify its `errorWorkflow` remains `null`.
   - Next publish `WF-00b` (dispatcher), verify `0` node validation issues, then publish `WF-00a` (HMAC webhook router).
   - Enable domain workflows (`WF-01`..`WF-09b`) conservatively only after verifying trial execution quota vs. Pro upgrade (`TRIAL_AND_PRO_UPGRADE_CHECKLIST.md`).
3. **Security Gate Verification Prior to Go-Live:**
   - Confirm zero workflows call M11 human-approval routes (`/agents/approvals/*/decision`, `/agents/*/execute-approved`, `/prepare-automation`).
   - Test one RFC 8058 `List-Unsubscribe` one-click POST and confirm email suppression persists in `public.user_preferences`.
   - Confirm PostHog `project/781302` privacy toggle `"Discard client IP data"` stays enabled and Sentry captures no unredacted tokens/PII.
