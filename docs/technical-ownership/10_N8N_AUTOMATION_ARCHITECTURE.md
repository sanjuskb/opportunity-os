# 10 — n8n Automation & Outbox Architecture

NexteRaS offloads **asynchronous scheduling, multi-step notifications, link hygiene, and email/digest workflows** to **15 n8n Cloud workflows (`WF-00a` through `WF-10`)** under `infra/n8n/workflows/`, synchronized with PostgreSQL via a **Transactional Outbox** (`app/services/automation_outbox.py`). Crucially, n8n **never** holds database passwords, Supabase `service_role` keys, or M11 approval authority.

---

## 1. Architectural Boundary: Transactional Outbox + Scoped Service Token

```text
FastAPI Transaction (e.g., User registers / Approval requested / Application submitted)
  │  Writes domain row + AutomationOutboxEvent row atomically in ONE SQL commit!
  │  (Scrubs PII/secrets; sets idempotency_key UNIQUE; status = 'pending')
  ▼
ARQ Worker Cron (:01, :16, :31, :46) -> dispatch_pending_outbox_events()
  │  Claims batch via SELECT ... FOR UPDATE SKIP LOCKED (prevents duplicate dispatch)
  │  Signs canonical compact JSON with HMAC-SHA256 (WEBHOOK_HMAC_SECRET + Unix timestamp)
  ▼
POST https://sanjusk.app.n8n.cloud/webhook/nexteras-events (WF-00a_Shared_HMAC_Router)
  │  1. Verifies X-NexteRaS-Signature & 300s replay guard (pure-JS SHA256 fallback)
  │  2. Switch node routes eventType -> sub-workflow (WF-01..WF-09b)
  │  3. Calls scoped FastAPI /api/v1/internal/* APIs using N8N_SERVICE_TOKEN
  │  4. WF-00b checks DPDP consent & quiet hours -> POST https://api.resend.com/emails
  │     or /internal/automation/notifications/dispatch -> posts /internal/webhooks/delivery-receipt
```

### Why Use Transactional Outbox Instead of Calling n8n Inline?
If an API route tried calling n8n Cloud synchronously over HTTP and n8n had a 2-second hiccup, the student's signup or application save would either fail or lose the email forever. Writing to `automation_outbox_events` in PostgreSQL guarantees **at-least-once delivery** with exponential backoff (`30s * 2^(retry-1)`, capped at `3600s`, max `5` retries) before moving persistent failures to `dead_letter` for `WF-10` ops inspection.

---

## 2. Complete Inventory of All 15 Workflows (`infra/n8n/workflows/*.json`)

All 15 exported JSON blueprints have `"active": false` and `"sanitizedExport": true` in Git (zero hardcoded secrets) and are **Published (`15/15`)** on `https://sanjusk.app.n8n.cloud` (`v3.4.1` Trial).

| ID | File Name | Cat | Trigger / Cron Schedule | Key Nodes & FastAPI Endpoints Called | Safety & Special Controls |
|---|---|---|---|---|---|
| `WF-00a` | `WF-00a_Shared_HMAC_Router.json` | Infra | `Webhook` (`POST /webhook/nexteras-events`) | `Verify HMAC-SHA256 & 300s Replay Window` (`Code`), `Signature Valid?` (`If v2.2`), `Respond 401`/`202`, `Route Event Domain` (`Switch`), routes to `WF-01..WF-09b`, posts `/internal/webhooks/delivery-receipt`. | Supports dual-secret rotation (`WEBHOOK_HMAC_PREVIOUS_SECRET`) + pure-JS SHA-256 fallback when `crypto` module restricted (`4a12e67`). |
| `WF-00b` | `WF-00b_Resend_Notification_Dispatcher.json` | M | `Execute Sub-Workflow Trigger` (`passthrough`) | Checks consent + builds localized content + RFC 8058 headers -> `If v2.2` -> `POST https://api.resend.com/emails` (`NexteRaS Resend API` `httpBearerAuth` credential) or `/internal/automation/notifications/dispatch` -> delivery receipt. | Binds `Idempotency-Key`, `List-Unsubscribe`, `List-Unsubscribe-Post: List-Unsubscribe=One-Click`. *(v3.4.1 lacks `resendApi` type, uses `httpBearerAuth`.)* |
| `WF-01` | `WF-01_Smart_Registration_And_Welcome.json` | A | Sub-workflow (`user.first_login`, `user.registered`) | `GET /internal/automation/students/{id}/summary`, Switch on `userRole` (`student`/`company`/`university`), sends role checklist -> invokes `WF-00b` if consented & `welcome_sent_at` null. | Stamps `profiles.welcome_sent_at` cleanly so duplicate welcome emails never fire. |
| `WF-02` | `WF-02_Career_Passport_Assistant.json` | B | Daily Cron `0 10 * * *` (IST) + Sub-workflow | `GET /internal/automation/incomplete-onboarding` (cursor-paginated `limit=50`), batches guidance alerts via `/internal/automation/notifications/dispatch`. | Respects `unsubscribed_all` and `quietHoursActive`. |
| `WF-03a` | `WF-03a_Opportunity_Discovery_Sync.json` | C | Cron `0 */4 * * *` (4h trial-safe) | Strips `<script>` tags, wraps raw job descriptions inside `<untrusted_opportunity_description>` prompt-isolation delimiters -> `POST /internal/opportunities/ingest-batch`. | Backend enforces `validate_public_http_url()` (SSRF block) & trusted domain check for `accessible_verified`. |
| `WF-03b` | `WF-03b_Dead_Link_And_Expiration_Sweep.json` | D | Nightly Cron `0 3 * * *` UTC | Fetches active opportunities, probes source URLs, `If v2.2` (`404`/`410`) -> `PATCH /internal/opportunities/{id}/expire`. | Automatically marks dead external links `is_active = false` (`expired_or_removed`). |
| `WF-04` | `WF-04_Personalized_Matching_And_Alerts.json` | E | Sub-workflow (`opportunity.verified`/`discovered`) | Calls `POST /internal/automation/match-students` -> dispatches personalized alert notifications (`<= 2/day` anti-spam cap enforced in backend). | Never alerts unless deterministic `EligibilityService` returns `eligible`. |
| `WF-05` | `WF-05_Resume_Processing_Coordinator.json` | F | Sub-workflow (`resume.*`) | Switches on `resume.ready` / `resume.tailored`, dispatches in-app alert + receipt. | Zero raw resume text ever leaves backend or enters n8n payload. |
| `WF-06a` | `WF-06a_Application_Approval_M11_Gate.json` | G | Sub-workflow (`approval.requested`) | `Code` node `Validate Non-Bypass M11 Payload` (`HUMAN_APPROVAL_REQUIRED_NO_BYPASS`), notifies student to review inside Agent Control Center. | Read-only alert: NEVER calls `/approvals/*/decision` or `/execute-approved` (enforced by static test `test_n8n_workflows_static.py`). |
| `WF-06b` | `WF-06b_Post_Application_FollowUp_Tracker.json` | H | Cron `0 11 * * *` + Sub-workflow (`application.*`) | Queries due follow-ups (`7d` post-submission), dispatches reflection notification + receipt. | Respects consent & idempotency key `wf07:followup7d:{app.id}`. |
| `WF-07` | `WF-07_Deadline_Watchtower_And_Reminders.json` | H, L | Cron `0 */2 * * *` (2h trial-safe) | Calls `GET /internal/automation/due-deadlines-and-followups` (72h / 24h / 6h tiers), dispatches deadline alert with `.ics` URL (`/opportunities/{id}/calendar.ics`). | Only `6h` tier uses `urgency=urgent`; respects `22:00`–`07:00 IST` quiet hours. |
| `WF-08` | `WF-08_Interview_Prep_And_Calendar.json` | I, J, M | Sub-workflow (`interview.scheduled`, `interview.completed`) | Sends prep link + `.ics` calendar hold notification (`/interview/sessions/{id}/calendar.ics`) + receipt. | Zero interview answers or audio transcripts passed through n8n. |
| `WF-09a` | `WF-09a_Weekly_Career_Intelligence_Digest.json` | K | Weekly Mon Cron `0 9 * * 1` | Calls `GET /internal/automation/weekly-career-digest`, dispatches consented student progress digest. | Zero cross-student leakage; includes RFC 8058 unsubscribe footer. |
| `WF-09b` | `WF-09b_University_And_Voice_Recap.json` | I, K, N | Weekly Fri Cron `0 8 * * 5` + `voice_session.completed` | Fetches cohort-isolated `/internal/automation/university-digests` & post-voice action recap notifications. | Institution metrics are aggregate counts (`cohortCount`, `verifiedStudentsCount`) only. |
| `WF-10` | `WF-10_Platform_Ops_And_Recovery.json` | O | `Error Trigger` + Cron `*/30 * * * *` | Polls `/internal/automation/ops-health-audit`, classifies transient vs permanent failures, forwards redacted alerts to `/internal/automation/sentry-alert`. | Sets **`errorWorkflow: null`** (`- No Workflow -`) to prevent infinite error-handler recursion! |

---

## 3. Consent, Quiet Hours & Production Compatibility Fixes Resolved

1. **DPDP Consent Engine (`evaluate_delivery_consent` in `automation_outbox.py`):** Blocks automation dispatches if `unsubscribed_all = True`, channel preference is disabled (`email_digest=False` / `email_urgent=False`), non-urgent message falls inside user's local quiet hours (`22:00`–`07:00` `Asia/Kolkata`), or daily workflow cap (`<= 2/day` for `WF-04`) is exceeded. WhatsApp (`whatsapp_urgent`) requires `whatsapp_verified = True` and a phone number (`[PARTIALLY IMPLEMENTED]`—consent/columns exist, Meta WABA sending credentials intentionally deferred).
2. **Real Production Fixes Applied During n8n Cloud Cutover (`2026-12-02`):**
   - `BUG-013` (`executeWorkflowTrigger v1.1`): Added `"inputSource": "passthrough"` across all 9 sub-workflows so n8n Cloud v3.4.1 accepts data cleanly.
   - Blocked `$env` -> `$vars` (`4a12e67`): Switched Cloud Code nodes from restricted `$env` to `$vars` and added pure-JS HMAC fallback.
   - `If v1` -> `If v2.2` (`670a981`): Upgraded conditional nodes in `WF-00a`, `WF-00b`, `WF-01`, `WF-03b`, `WF-10` to native v2.2 combinator format so `Signature Valid?` evaluates reliably.
   - `ForeignKeyViolationError` (`3808b56`): Updated `POST /internal/webhooks/delivery-receipt` to nullify non-existent `outbox_event_id` or `user_id` before insert on PostgreSQL, preventing HTTP `503` during synthetic/direct webhook invocations.
