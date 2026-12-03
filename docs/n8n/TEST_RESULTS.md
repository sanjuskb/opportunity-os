# NexteRaS × n8n — Automation Verification & Test Results

All checks recorded below ran directly against this workspace after final fixes, without deploying to production, without modifying `.xyz`/Resend domain verification, and without consuming paid n8n Cloud trial executions (`0/1000` executions preserved on `https://sanjusk.app.n8n.cloud`).

## 1. Automated Unit, Static & Security Tests

| Check | Command | Scope & Assertions Verified | Result |
| :--- | :--- | :--- | :--- |
| **Backend Lint** | `apps/api/.venv/Scripts/ruff.exe check .` | Clean code style across all backend modules & tests | **PASS** (`All checks passed!`) |
| **Backend Static Types** | `apps/api/.venv/Scripts/mypy.exe app` | Strict typing across `73` source files | **PASS** (`Success: no issues found in 73 source files`) |
| **n8n Automation Security Suite** | `pytest tests/unit/test_n8n_automation_security.py` | HMAC-SHA256 signing & `300s` replay guard, dual-secret rotation (`WEBHOOK_HMAC_PREVIOUS_SECRET`), outbox PII/secret/raw-resume scrubbing, RFC 8058 unsubscribe tokens & `.ics` generation, DPDP consent & `Asia/Kolkata` quiet hours (`22:00`–`07:00`), outbox retry backoff & `400` DLQ, spoofed `work_email` / `PUT /users/me` escalation block (`403`/`pending`), `N8N_SERVICE_TOKEN` auth (`SUPABASE_SERVICE_ROLE_KEY` rejected with `403`), M11 callback `403` block, SSRF `127.0.0.1` rejection on `ingest-batch`, Company/University cross-tenant `403` isolation, deterministic `eligible`-only matching, and non-blocking `try_upsert_student_embedding` timeout | **PASS** (`10/10` included in final `126 passed`) |
| **n8n Workflow Blueprint Static Suite** | `pytest tests/unit/test_n8n_workflows_static.py -v` | All `15` JSON exports (`WF-00a`..`WF-10`) parse cleanly, `active: false`, `sanitizedExport: true`, `errorWorkflow` chaining (`WF-10` uses `null`), zero secrets/PII, zero forbidden M11 URLs (`/execute-approved`, `/prepare-automation`, `/approvals/`, `/decision`, `/users/me/role-request`), `httpBearerAuth` (no unsupported `resendApi`), `<untrusted_opportunity_description>` prompt isolation, and `executeWorkflowTrigger` `inputSource: "passthrough"` | **PASS** (`3 passed in 3.35s`) |
| **Full Backend Unit Suite** | `pytest tests/unit` | Complete backend unit regression post final edit | **PASS** (`126 passed in 63.93s`) |

## 2. Live Local PostgreSQL 17, Outbox & Worker Verification

| Check | Command / Environment | Verified Behavior | Result |
| :--- | :--- | :--- | :--- |
| **Schema, RLS & Live Outbox Integration** | `pytest tests/integration/test_database_schema.py tests/integration/test_n8n_outbox_postgres_live.py -v` | Live PG17 tables (`automation_outbox_events`, `automation_delivery_logs`, `user_preferences`), RLS enabled (`rowsecurity=true`), `ON CONFLICT DO NOTHING` outbox deduplication, `FOR UPDATE SKIP LOCKED` dispatch, `/users/me/preferences` GET/PUT, RFC 8058 `/preferences/unsubscribe`, `/opportunities/{id}/calendar.ics`, `/internal/automation/ops-health-audit`, `/internal/opportunities/ingest-batch`, and `/expire` PG CHECK constraint parity (`accessible_verified`, `newly_discovered`, `expired_or_removed`) | **PASS** (`3 passed in 6.14s`) |
| **ARQ Worker Healthcheck** | `python -m app.tasks.worker --healthcheck` (with worker daemon active) | `worker_liveness=True database=True redis=True`, confirms `10` functions and `6` cron jobs including `dispatch_outbox_events` & `purge_automation_logs` | **PASS** (`exit code 0`) |
| **End-to-End Signed Webhook Dispatch** | Phase 8 E2E Runner against ephemeral local HTTP receiver (`127.0.0.1:8789`) | Dispatched `9` queued outbox events from live PG17 with `X-NexteRaS-Timestamp` + `X-NexteRaS-Signature`; receiver validated HMAC-SHA256 on all `9/9` deliveries (`all_hmac_valid: true`) | **PASS** (`9/9` verified) |

## 3. Live Cloud & Browser Verification

- **n8n Cloud (`https://sanjusk.app.n8n.cloud`, v3.4.1 Trial — `14 days left`):**
  - Inspected via authenticated Chrome session (`Project Personal / YEgZWxIJaNdifNkc`).
  - Confirmed `/settings/api` is trial-gated (`"Upgrade to use API"`), `Variables` (`$vars`) and `Data tables` are unlocked, and `resendApi` credential does not exist in n8n v3.4.1 (`httpBearerAuth` is present).
  - Created `2` non-secret `$vars` (`NEXTERAS_API_BASE_URL`, `RESEND_FROM_EMAIL`).
  - Imported and saved **all `15` sanitized workflows** (`WF-00a`..`WF-10`) via native `[data-test-id="workflow-import-input"]`.
  - Kept all `15` workflows **Inactive / Unpublished** (`0/1000 Executions`, `No executions`).
  - *Post-import blueprint refinement (`BUG-013`):* `WF-00b` inspection showed `executeWorkflowTrigger` `v1.1` requires `"inputSource": "passthrough"`; fixed across all `9` sub-workflows in `infra/n8n/workflows/*.json` and verified by `test_n8n_workflows_static.py`. Re-syncing the `9` Cloud drafts or clicking `Accept all data` in UI remains pending Chrome re-authorization.
- **PostHog US Cloud (`https://us.posthog.com/project/781302`, `NexteRaS`):**
  - Enabled **`"Discard client IP data"`** on `/settings/project-privacy` and confirmed persistence (`role="switch"`, `aria-checked="true"`) after reload.
  - Note: Re-checking the PostHog Activity Events view after Phase 8 E2E's `GET /resumes/{id}/pdf` call was blocked when Chrome requested a new `"Allow remote debugging?"` approval after a host restart; backend emissions during E2E and existing PostHog tests (`sanitizePostHogProperties`) passed.
