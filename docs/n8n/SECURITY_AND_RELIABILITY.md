# NexteRaS × n8n — Security & Reliability Design

## 1. Remediated P0 Authorization & Tenant Isolation Vulnerabilities

1. **Blocked Role-Upgrade Auto-Approval Spoofing (`apps/api/app/services/profiles.py`):**
   - Previously, `POST /api/v1/users/me/role-request` auto-approved `company` or `university` roles purely based on non-consumer/academic domain suffixes inside `work_email`.
   - **Fix Applied:** Auto-approval now succeeds **only** if a matching `PORTAL_INVITE_CODE` is presented OR `current_user.email.lower() == work_email` (verifying authenticated JWT email ownership). All mismatched claims remain `pending` with `user_role="student"`. `PUT /api/v1/users/me` continues returning `403` on unverified escalation.
2. **Closed Cross-Company Applicant Leakage (`apps/api/app/api/v1/portals.py`):**
   - Previously, `list_company_applicants` and `advance_company_application` permitted rows where `Opportunity.organization_id IS NULL`.
   - **Fix Applied:** Enforced `_require_verified_company_org(comp_profile)` and strict `Opportunity.organization_id == org_id` scoping; cross-org or unowned modifications return `403`.
3. **Closed Cross-University Student Data & Verification Bypass (`apps/api/app/api/v1/portals.py`):**
   - **Fix Applied:** Enforced `_require_verified_university(uni_profile)` and `_college_matches_university(...)` scoping across `get_university_overview`, `list_university_students`, and `verify_university_student`. Cross-institution verification returns `403`.

---

## 2. Webhook Cryptography, Replay Protection & Service Auth

- **Outbound & Inbound HMAC-SHA256 (`apps/api/app/services/automation_outbox.py`):**
  - Signed over `{timestamp}.{raw_body}` (`X-NexteRaS-Signature: sha256=<hex>`, `X-NexteRaS-Timestamp`).
  - Constant-time `hmac.compare_digest` verification (`timingSafeEqual` in `WF-00a` n8n Code node).
  - Enforces replay tolerance `<= WEBHOOK_REPLAY_WINDOW_SECONDS` (`300s`).
  - Supports zero-downtime key rotation via `WEBHOOK_HMAC_PREVIOUS_SECRET`.
- **Scoped Service Authentication (`require_n8n_service_caller` in `apps/api/app/api/v1/n8n_internal.py`):**
  - Accepts only `N8N_SERVICE_TOKEN` (and `N8N_SERVICE_TOKEN_PREVIOUS`), rejecting placeholder tokens and **explicitly returning `403` if `SUPABASE_SERVICE_ROLE_KEY` or `SUPABASE_JWT_SECRET` is supplied**.
  - Production startup validator (`apps/api/app/core/config.py`) fails closed if `N8N_WEBHOOK_BASE_URL` is configured without `>= 32` char `WEBHOOK_HMAC_SECRET` and `N8N_SERVICE_TOKEN`.

---

## 3. LangGraph M11 Human-in-the-Loop & SSRF / Prompt Injection Defenses

- **M11 Non-Bypass Boundary:** `receive_signed_n8n_callback` (`POST /api/v1/internal/webhooks/n8n-callback`) explicitly blocks `action` in `{"approve", "approve_application", "execute_submission", "submit_application", "change_role"}` with `403 urn:problem:m11_boundary_violation`. Static CI tests (`test_n8n_workflows_static.py`) forbid any n8n HTTP node from targeting `/approvals/`, `/decision`, `/prepare-automation`, or `/execute-approved`.
- **SSRF & Content Sanitization (`internal_ingest_opportunities_batch`):** Validates every `source_url` via `validate_public_http_url()`, strips HTML/scripts via `sanitize_scraped_text()`, rejects `127.0.0.1` / private IPs cleanly, and never lets untrusted feeds set `verified_official` without trusted ATS/academic/gov domain verification.
- **LLM Prompt Isolation (`WF-03a`):** Wraps scraped descriptions inside `<untrusted_opportunity_description>` XML tags after stripping `<script>` blocks and tag injection sequences.

---

## 4. DPDP Consent, Quiet Hours, Unsubscribe & Retention

- **Granular Consent (`public.user_preferences` + `/users/me/preferences`):** Tracks `notification_frequency` (`instant|daily|weekly|none`), `email_digest`, `email_urgent`, `whatsapp_urgent`, `whatsapp_verified`, `calendar_invites`, `timezone`, `quiet_hours_start`, `quiet_hours_end`, and `unsubscribed_all`.
- **Quiet Hours & Daily Anti-Spam Caps (`evaluate_delivery_consent`):** Suppresses `normal` urgency external notifications during local timezone quiet hours (default `22:00`–`07:00` `Asia/Kolkata`) while permitting `high` urgency alerts (e.g., M11 review requests, 6h urgent deadlines) only if opted in; enforces daily caps (`<= 2` alerts, `<= 1` digest).
- **RFC 8058 One-Click Unsubscribe (`/api/v1/preferences/unsubscribe`):** HMAC-signed login-free GET and POST handlers update `user_preferences` immediately.
- **Reliability & 90-Day Retention:** Outbox dispatcher uses `SELECT ... FOR UPDATE SKIP LOCKED`, exponential backoff (`30s * 2^retry`, capped 1h, `max_retries=5`), transient (`408/425/429/5xx`) vs permanent (`4xx`) DLQ classification, `errorWorkflow: null` on `WF-10`, and ARQ daily purge (`purge_automation_logs` at `02:20`) deleting dispatched/dead-lettered records older than 90 days.
