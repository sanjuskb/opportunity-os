# NexteRaS × n8n — Workflow Inventory (`WF-00a`–`WF-10`, Categories `A`–`O`)

All workflow templates live sanitized under `infra/n8n/workflows/` (`sanitizedExport: true`, `active: false` on export, zero hardcoded credentials, schema-tested in `apps/api/tests/unit/test_n8n_workflows_static.py`).

| File | ID | Categories | Triggers & Schedule | Backend Endpoints / Events Used | Error Workflow | Trial / Cloud Notes |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `WF-00a_Shared_HMAC_Router.json` | `WF-00a` | Infra | Webhook `POST /webhook/nexteras-events` | Verifies `X-NexteRaS-Signature` & `300s` replay window; routes all emitted events; logs via `/api/v1/internal/webhooks/delivery-receipt` | `WF-10` | Compatible with Trial |
| `WF-00b_Resend_Notification_Dispatcher.json` | `WF-00b` | M (Email/In-App) | Sub-workflow (`Execute Workflow Trigger`) | Resend `POST https://api.resend.com/emails` (`httpBearerAuth` credential + `Idempotency-Key` + RFC 8058 `List-Unsubscribe` headers) or `/api/v1/internal/automation/notifications/dispatch` | `WF-10` | Uses `httpBearerAuth` (verified in n8n `3.4.1`) |
| `WF-01_Smart_Registration_And_Welcome.json` | `WF-01` | A | Sub-workflow (`user.first_login`, `user.registered`) | `GET /internal/automation/students/{id}/summary`, `/internal/automation/notifications/dispatch` | `WF-10` | Respects `welcome_sent_at` |
| `WF-02_Career_Passport_Assistant.json` | `WF-02` | B | Daily `0 10 * * *` + `onboarding.completed` / `career_passport.completed` | `GET /internal/automation/incomplete-onboarding`, `/internal/automation/notifications/dispatch` | `WF-10` | Cursor-paginated `limit=50` |
| `WF-03a_Opportunity_Discovery_Sync.json` | `WF-03a` | C | Cron `0 */4 * * *` (4h trial-safe) | Wraps JDs in `<untrusted_opportunity_description>`, `POST /internal/opportunities/ingest-batch` (`StrictCamelModel`) | `WF-10` | SSRF/HTML sanitized in FastAPI |
| `WF-03b_Dead_Link_And_Expiration_Sweep.json` | `WF-03b` | D | Nightly `0 3 * * *` | `GET /opportunities?limit=50`, `HEAD` probe (`neverError: true`), `PATCH /internal/opportunities/{id}/expire` | `WF-10` | Marks 404/410 inactive cleanly |
| `WF-04_Personalized_Matching_And_Alerts.json` | `WF-04` | E | Sub-workflow (`opportunity.verified`, `opportunity.discovered`) | `POST /internal/automation/match-students`, `/internal/automation/notifications/dispatch` | `WF-10` | Enforces `elig.status == "eligible"`, `<= 2/day` |
| `WF-05_Resume_Processing_Coordinator.json` | `WF-05` | F | `resume.uploaded`, `resume.processed`, `resume.processing_failed`, `resume.tailored` | `/internal/automation/notifications/dispatch` | `WF-10` | Never handles raw resume bytes |
| `WF-06a_Application_Approval_M11_Gate.json` | `WF-06a` | G (M11 HITL) | `application.approval.requested`, `application.manual_required` | `/internal/automation/notifications/dispatch` (`urgency: "high"`, links `/agent-control-center`) | `WF-10` | **Strict M11 Non-Bypass** (validated by static test) |
| `WF-06b_Post_Application_FollowUp_Tracker.json` | `WF-06b` | H | `0 11 * * *` + `application.submitted`, `application.status.updated` | `GET /internal/automation/due-deadlines-and-followups`, `/internal/automation/notifications/dispatch` | `WF-10` | 7-day submitted check-in |
| `WF-07_Deadline_Watchtower_And_Reminders.json` | `WF-07` | H, L | Cron `0 */2 * * *` (2h trial-safe) | `GET /internal/automation/due-deadlines-and-followups`, includes `/opportunities/{id}/calendar.ics` | `WF-10` | 72h / 24h / 6h tiers + quiet hours |
| `WF-08_Interview_Prep_And_Calendar.json` | `WF-08` | I, J, M (Calendar) | `interview.scheduled`, `interview.completed` | `/internal/automation/notifications/dispatch` (links `/interview`, `/interview/sessions/{id}/calendar.ics`) | `WF-10` | Zero transcript exposure |
| `WF-09a_Weekly_Career_Intelligence_Digest.json` | `WF-09a` | K | Weekly Monday `0 9 * * 1` | `GET /internal/automation/weekly-career-digest`, `/internal/automation/notifications/dispatch` | `WF-10` | 1 digest/week + RFC 8058 footer |
| `WF-09b_University_And_Voice_Recap.json` | `WF-09b` | I, K, N | Weekly Friday `0 8 * * 5` + `voice_session.completed` | `GET /internal/automation/university-digests` (aggregates only), `/internal/automation/notifications/dispatch` | `WF-10` | Cohort-isolated university digest |
| `WF-10_Platform_Ops_And_Recovery.json` | `WF-10` | O | `errorTrigger` + `*/30 * * * *` | `GET /internal/automation/ops-health-audit`, `POST /internal/automation/sentry-alert` | `null` | `errorWorkflow: null` prevents recursion |

## Cloud Workspace Deployment Status

- **Observed Workspace State (`https://sanjusk.app.n8n.cloud`, n8n `v3.4.1`):**
  - Authenticated browser audit verified `SK sanjay kumar`, **14-day free trial (`0/1000` executions)**, **$2.00 Gateway credits**, `540` credential types, and `986` built-in node types.
  - **Trial Limitation Observed:** Public REST API (`/settings/api`) displays `"Upgrade to use API"` on Trial, and the Cloud web session experienced `sessionExpired=true` timeouts during inspection.
  - Consequently, all 15 JSON exports are **locally verified, schema-tested (`test_n8n_workflows_static.py`), and ready for one-click UI import / Cloud import once signed in** (`IMPLEMENTED WITH EXTERNAL CONFIGURATION PENDING` for live Cloud workflow activation).
