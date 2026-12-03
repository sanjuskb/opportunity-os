# NexteRaS — Security Regression Verification Report

## 1. Authentication, Role & Multi-Tenant Boundaries

| Security Control | Verification Coverage | Result |
| :--- | :--- | :--- |
| **Privilege Escalation Prevention (`BUG-001`)** | `test_spoofed_work_email_cannot_auto_approve_role_upgrade` + Phase 8 Journey A: submitting arbitrary corporate/university `workEmail` leaves `role_upgrade_requests` in `pending` unless `PORTAL_INVITE_CODE` matches or `workEmail == current_user.email`; direct `PUT /users/me` role tampering returns `403`. | **PASS** |
| **Company Portal Tenant Isolation (`BUG-002`)** | `test_portals_tenant_isolation_company_and_university` + Phase 8 Journey H: requires verified `verified_organization_id`; cross-org application advancement returns `403`. | **PASS** |
| **University Portal Cohort Isolation (`BUG-003`)** | `test_portals_tenant_isolation_company_and_university` + Phase 8 Journey H: requires `verified_university_name`; cross-institution student verification returns `403`. | **PASS** |
| **UI Role-Guard Browser Enforcement** | Phase 8 Authenticated Matrix: student session loading `/company/dashboard` and `/university/dashboard` receives `403 Forbidden` from FastAPI tenant APIs. | **PASS** |
| **Unauthenticated Interview `.ics` Access** | Phase 8 Journey G: anonymous `GET /interview/sessions/{id}/calendar.ics` fails closed with `401 Unauthorized`; only owning student token returns `200`. | **PASS** |

## 2. n8n Automation, M11 Gate, Webhooks & SSRF

| Security Control | Verification Coverage | Result |
| :--- | :--- | :--- |
| **M11 Human Approval Boundary** | `test_internal_endpoints_service_auth_m11_guard_and_ssrf` + `test_workflows_contain_zero_secrets_and_no_m11_bypass_urls` + Phase 8 Journey E: `/internal/webhooks/n8n-callback` rejects `"action": "approve"` with `403 Forbidden`; all `15` workflow JSONs contain zero calls to `/approvals/`, `/decision`, `/execute-approved`, `/prepare-automation`, or `/users/me/role-request`. | **PASS** |
| **Service Token Least Privilege** | `test_internal_endpoints_service_auth_m11_guard_and_ssrf`: `/internal/automation/*` accepts `N8N_SERVICE_TOKEN` / `N8N_SERVICE_TOKEN_PREVIOUS` via constant-time comparison and rejects `SUPABASE_SERVICE_ROLE_KEY` with `403 Forbidden`. | **PASS** |
| **HMAC-SHA256 + 300s Replay Protection** | `test_hmac_signing_replay_and_secret_rotation` + Phase 8 E2E: `WEBHOOK_HMAC_SECRET` & dual-secret rotation verified; `600s` stale timestamp replay returns `403 Forbidden`; `9/9` live outbox webhook dispatches validated cleanly. | **PASS** |
| **SSRF Block on Opportunity Ingestion** | `test_internal_endpoints_service_auth_m11_guard_and_ssrf` + Phase 8 Journey C: `http://127.0.0.1:8000/...` rejected in `/internal/opportunities/ingest-batch` cleanly while public HTTPS URLs proceed. | **PASS** |
| **Outbox Payload PII & Secret Scrubbing** | `test_outbox_payload_scrubber_strips_pii_secrets_and_raw_resumes` + `test_observability`: outbox JSONB strips raw resume content, interview transcripts, `email`/`phone`/`password`, and token prefixes (`phc_`, `sntry*`, `re_`, `AIza`, `sb_secret_`). | **PASS** |
| **PostgreSQL Row-Level Security (RLS)** | `test_live_pg_outbox_idempotency_rls_preferences_unsubscribe_and_ics` + `test_schema_tables_rls_and_vector_indexes`: verified `rowsecurity=true` on `automation_outbox_events`, `automation_delivery_logs`, `user_preferences`, and core user tables. | **PASS** |
| **Repo Secret Hygiene Scan** | Executed regex scan across all `80` `git status --short` modified/untracked files (filtering placeholders/fixtures): `0` leaked live credentials committed or written to tracked files or workflow JSON exports. | **PASS** |
