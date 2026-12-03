# NexteRaS × n8n Workflow Exports (`infra/n8n/workflows`)

Sanitized, import-ready n8n workflow blueprints aligned with FastAPI transactional outbox contracts, HMAC-SHA256 webhook verification, DPDP consent & quiet-hours enforcement, and strict LangGraph M11 human-approval boundaries.

## Workflow Inventory (Categories A–O)

| File | ID | Categories | Trigger | Core Responsibility |
| :--- | :--- | :--- | :--- | :--- |
| `WF-00a_Shared_HMAC_Router.json` | `WF-00a` | Infra | Webhook (`POST /webhook/nexteras-events`) | Verifies `X-NexteRaS-Signature` HMAC-SHA256 & 300s replay guard; routes outbox events |
| `WF-00b_Resend_Notification_Dispatcher.json` | `WF-00b` | M | Sub-workflow | Shared multilingual Resend + in-app dispatcher with RFC 8058 `List-Unsubscribe` headers |
| `WF-01_Smart_Registration_And_Welcome.json` | `WF-01` | A | `user.first_login` | Role-aware onboarding tracks (`student`/`company`/`university`) |
| `WF-02_Career_Passport_Assistant.json` | `WF-02` | B | Cron (`0 10 * * *`) + Sub-workflow | Incomplete onboarding / Career Passport completion guidance |
| `WF-03a_Opportunity_Discovery_Sync.json` | `WF-03a` | C | Cron (`0 */4 * * *`) | Trusted feed ingestion with `<untrusted_opportunity_description>` prompt isolation |
| `WF-03b_Dead_Link_And_Expiration_Sweep.json` | `WF-03b` | D | Cron (`0 3 * * *`) | Nightly dead-link probe & opportunity expiration PATCH |
| `WF-04_Personalized_Matching_And_Alerts.json` | `WF-04` | E | `opportunity.verified` / `discovered` | Dispatches only deterministic `eligible` matches (daily cap `<= 2`) |
| `WF-05_Resume_Processing_Coordinator.json` | `WF-05` | F | `resume.*` | ATS ready, tailored preview & Career Passport skill sync nudges |
| `WF-06a_Application_Approval_M11_Gate.json` | `WF-06a` | G | `approval.requested` | High-priority M11 review alert; strictly read-only (zero auto-approve) |
| `WF-06b_Post_Application_FollowUp_Tracker.json` | `WF-06b` | H | Cron (`0 11 * * *`) + `application.*` | Post-submission status & 7-day follow-up check-ins |
| `WF-07_Deadline_Watchtower_And_Reminders.json` | `WF-07` | H, L | Cron (`0 */2 * * *`) | 72h/24h/6h deadline reminders with RFC 5545 `.ics` links |
| `WF-08_Interview_Prep_And_Calendar.json` | `WF-08` | I, J, M | `interview.*` | Prep dossier notifications, `.ics` holds & post-interview score recaps |
| `WF-09a_Weekly_Career_Intelligence_Digest.json` | `WF-09a` | K | Cron (`0 9 * * 1`) | Consolidated weekly student career intelligence email digest |
| `WF-09b_University_And_Voice_Recap.json` | `WF-09b` | I, K, N | Cron (`0 8 * * 5`) + `voice_session.completed` | University cohort aggregate placement digest & post-voice action recap |
| `WF-10_Platform_Ops_And_Recovery.json` | `WF-10` | O | Error Trigger + Cron (`*/30 * * * *`) | Ops backlog monitor & Sentry alert bridge (`errorWorkflow: null`) |

## Required n8n Configuration (Never Hardcode Secrets in Exports)

Configure these Variables (`$vars`) and Credentials inside the n8n workspace before activating workflows:

- **Variables (`$vars`):** `NEXTERAS_API_BASE_URL`, `RESEND_FROM_EMAIL`, `WEBHOOK_HMAC_SECRET`, `WEBHOOK_HMAC_PREVIOUS_SECRET`, `N8N_SERVICE_TOKEN`
- **Credentials Vault:** `httpBearerAuth` (Resend API Bearer Token — n8n 3.4.1 does not bundle a standalone `resendApi` credential type), optional Google Calendar OAuth2 (`googleCalendarOAuth2Api`) / Google Gemini (`googlePalmApi`) / WhatsApp (`whatsAppApi`)
- **Security Guarantee:** Never store `SUPABASE_SERVICE_ROLE_KEY`, `SUPABASE_JWT_SECRET`, database URLs, or student PII/resumes/transcripts inside n8n.
