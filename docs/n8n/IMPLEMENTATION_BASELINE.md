# NexteRaS × n8n — Implementation Baseline Inventory

**Date:** 2026-12-01  
**Branch:** `feat/nexteras-complete-architecture` (`HEAD` at `e2ae40b` + uncommitted Sentry/PostHog observability & audit work preserved)  
**Audit Method:** Direct repository code inspection (`apps/`, `packages/`, `supabase/`, `infra/`, `ml/`), previous report cross-verification (`docs/architecture/n8n/*`, `docs/stabilisation/*`, `docs/final/*`), local environment key-presence verification, and Chrome remote debugging inspection of the authenticated Sentry/PostHog sessions and n8n Cloud tab.

---

## 1. Existing n8n Files & Reports Found in Repository

Inspection via `rg -l -i "n8n|outbox" apps/ packages/ infra/ docs/ supabase/ .github/` confirmed that **zero** n8n runtime code, SQL migrations, workflow JSONs, webhooks, or CI validators exist in the codebase today. All references live exclusively in architecture planning documents:

| Artifact Path | Role / Content | Actual Runtime Alignment |
| :--- | :--- | :--- |
| `docs/architecture/n8n/NEXTERAS_N8N_EXECUTIVE_SUMMARY.md` | High-level roadmap, cost framing, P0 gates | Historical planning spec (cites stale/superseded branch baseline) |
| `docs/architecture/n8n/NEXTERAS_N8N_MASTER_ARCHITECTURE.md` | Target FastAPI + LangGraph + ML/ARQ + n8n boundaries | Blueprint only; internal endpoints/outbox not built yet |
| `docs/architecture/n8n/NEXTERAS_N8N_WORKFLOW_CATALOG.md` | WF-01..WF-10 & Categories A–O catalog | Blueprint only; zero live workflows active |
| `docs/architecture/n8n/NEXTERAS_N8N_EVENT_AND_WEBHOOK_SPECIFICATION.md` | Outbox schemas, HMAC headers, 20 event envelopes | `automation_outbox_events` & `automation_delivery_logs` do not exist |
| `docs/architecture/n8n/NEXTERAS_N8N_SECURITY_AND_RELIABILITY.md` | RBAC, HMAC, M11, consent/DPDP, SSRF, prompt injection rules | Correctly flags missing consent/unsubscribe & RBAC hardening items |
| `docs/architecture/n8n/NEXTERAS_N8N_INTEGRATION_MATRIX.md` | Target Pro limits & 15+ external system mappings | Sentry & PostHog now live; Resend domain, WhatsApp, GCal pending |
| `docs/architecture/n8n/NEXTERAS_N8N_AGENT_COLLABORATION_DESIGN.md` | LangGraph M01–M14 vs n8n coordination contract | LangGraph 9-node `orchestrator.py` exists; n8n handoff missing |
| `docs/architecture/n8n/NEXTERAS_N8N_IMPLEMENTATION_ROADMAP.md` | Phase 1–5 sequence & workflow budget framing | Planning document |
| `docs/implementation/NEXTERAS_N8N_AUTOMATION_IMPLEMENTATION_PLAN.md` | Deferred `n8n_event_outbox` / `/webhooks/n8n/*` summary | Explicitly notes nothing implemented yet |

---

## 2. Existing Workflows & Account Status Discovered in n8n Cloud

Inspected via Chrome remote debugging in the `sanju.skb.191144@gmail.com` browser session (`https://sanjusk.app.n8n.cloud`):

- **Instance URL:** `https://sanjusk.app.n8n.cloud`
- **Account Shell Observed Before Session Redirect:**
  - Account label: `SK sanjay kumar`
  - Trial Status Banner: **`14 days left`**, Execution Usage: **`0/1000 Executions`** (`Upgrade Now` CTA untouched).
  - Workflow Workspace View: `"Let's build your first automation"` (`0` existing workflows visible).
  - Sidebar Capabilities Observed: `Overview`, `Personal`, `Inbox`, `Templates`, `Insights`, `Instance settings`.
- **Current Blocker on Live Cloud Editor / Settings Inspection:**
  - Navigating to `Instance settings` (`https://sanjusk.app.n8n.cloud/signin`) and Cloud Console (`https://app.n8n.cloud/login`, prefilled `Instance name: sanjusk`) revealed an expired login session requiring human re-authentication.
  - Per security policy, no password guessing, billing interaction, or auth bypass was attempted.
  - **Impact:** Live n8n Cloud API availability, existing Cloud credentials vault entries, exact trial concurrency/folder limits, and Cloud workflow deployment remain **`BLOCKED_BY_EXTERNAL_CONFIGURATION`** (human sign-in on `sanjusk.app.n8n.cloud/signin`) until re-authenticated. Backend implementation, migrations, security hardening, and sanitized workflow JSON export generation proceed independently.

---

## 3. Existing Usable Backend Endpoints

Verified directly in `apps/api/app/api/v1/` (`router.py`, `automation.py`, `portals.py`, `sandbox.py`, `ml.py`, `voice.py`):

- **Health & Readiness:** `GET /api/v1/health`, `GET /api/v1/health/ready` (`ALREADY_IMPLEMENTED_AND_VERIFIED`)
- **Users & Profiles:** `GET/PUT /api/v1/users/me`, `POST /api/v1/users/me/role-request`, `GET /api/v1/users/me/role-requests`, `GET/PUT /api/v1/users/me/student-profile`, `GET/POST/DELETE /api/v1/users/me/education` (`PARTIALLY_IMPLEMENTED` — RBAC security gap in `role-request`; no `/users/me/preferences` consent endpoints)
- **Career Passport:** `GET/PATCH /api/v1/career-passport/canonical`, `GET /api/v1/career-passport`, `POST/DELETE /api/v1/career-passport/items` (`ALREADY_IMPLEMENTED_AND_VERIFIED`)
- **Opportunities & Discovery:** `GET /api/v1/opportunities`, `GET /api/v1/opportunities/saved`, `GET /api/v1/opportunities/{id}`, `POST /api/v1/opportunities/discover`, `POST /api/v1/opportunities/{id}/save` (`ALREADY_IMPLEMENTED_AND_VERIFIED`)
- **Research, Crustdata & Watchtower:** `POST /api/v1/research/discover`, `GET /api/v1/research/olostep/metrics`, `POST /api/v1/research/verify-freshness`, `POST /api/v1/research/olostep/webhook`, `POST /api/v1/companies/enrich`, `GET /api/v1/companies`, `GET /api/v1/companies/{id}`, `GET/POST/PATCH/DELETE /api/v1/watchtower/monitors` (`ALREADY_IMPLEMENTED_AND_VERIFIED` — though scheduled system discovery uses synthetic nil `UUID("00000000-...")` risking `olostep_usage_logs` FK violations if user_id not nullable)
- **Resumes:** `GET/POST /api/v1/resumes`, `POST /api/v1/resumes/generate`, `POST /api/v1/resumes/upload`, `PATCH/GET/DELETE /api/v1/resumes/{id}`, `GET /api/v1/resumes/{id}/download-url` (5-min 300s expiry), `GET /api/v1/resumes/{id}/versions`, `POST /api/v1/resumes/{id}/analyze`, `POST /api/v1/resumes/{id}/tailor`, `GET /api/v1/resumes/{id}/pdf`, `GET /api/v1/resumes/{id}/docx` (`ALREADY_IMPLEMENTED_AND_VERIFIED`)
- **Eligibility & ML:** `POST /api/v1/eligibility/evaluate`, `/api/v1/ml/*` (`ALREADY_IMPLEMENTED_AND_VERIFIED`)
- **Applications, M11 Approvals & LangGraph/Playwright:** `GET/POST /api/v1/applications`, `GET/PATCH/DELETE /api/v1/applications/{id}`, `GET /api/v1/agents/approvals/pending`, `GET /api/v1/agents/approvals/{id}`, `POST /api/v1/agents/approvals/{id}/decision`, `POST /api/v1/applications/{id}/prepare-automation`, `POST /api/v1/applications/{id}/execute-approved`, `GET /api/v1/browser-logs`, `GET /api/v1/browser-logs/{id}/screenshot`, `POST /api/v1/agents/runs`, `GET /api/v1/agents/sessions/*`, `POST/GET /api/v1/jobs/*` (`ALREADY_IMPLEMENTED_AND_VERIFIED`)
- **Interview, Portals & Analytics:** `POST/GET /api/v1/interview/sessions/*`, `GET /api/v1/analytics/overview`, `POST/GET/PATCH /api/v1/company/*`, `GET/POST /api/v1/university/*` (`PARTIALLY_IMPLEMENTED` — cross-company & cross-university isolation gaps found in `portals.py`)
- **Voice AI & Notifications:** `POST /api/v1/voice/ticket`, `WS /api/v1/voice/stream`, `POST/GET /api/v1/voice/sessions`, `POST /api/v1/ai/chat`, `GET /api/v1/conversations/*`, `GET /api/v1/notifications`, `PATCH /api/v1/notifications/{id}/read` (`ALREADY_IMPLEMENTED_AND_VERIFIED`)
- **n8n Internal / Scoped Endpoints (`/api/v1/internal/automation/*`, `/api/v1/internal/opportunities/*`, `/api/v1/internal/webhooks/delivery-receipt`, `/api/v1/preferences/unsubscribe`):** `NOT_IMPLEMENTED`

---

## 4. Existing Database Events, Tables & Schema Gaps

- **36 `public` tables + 4 `checkpoint_*` tables** verified in PG17 across 13 migrations (`supabase/migrations/20261123000001`..`20261130000001`), with 100% RLS enabled and private `resumes` Storage bucket.
- **`public.user_preferences` exists in SQL** (`20261123000001`) with only `preferred_roles`, `preferred_locations`, `remote_only`, `min_stipend`, `notification_frequency` — missing an ORM model in `entities.py`, missing API endpoints, and missing DPDP consent flags (`email_digest`, `email_urgent`, `whatsapp_urgent`, `calendar_invites`, timezone, quiet hours, `unsubscribed_all`).
- **Missing Automation Schema:** `automation_outbox_events`, `automation_delivery_logs`, `profiles.welcome_sent_at`, outbox indexes, and retention purge functions are `NOT_IMPLEMENTED`.

---

## 5. Existing Integrations & Credential Readiness

| Integration | Code Status | Credential Status (`.env`) | Notes / Blockers |
| :--- | :--- | :--- | :--- |
| PostgreSQL 17 + pgvector + Redis 7 + ARQ | `ALREADY_IMPLEMENTED_AND_VERIFIED` | `CONFIGURED` | Local Docker PG17 (`54332`) & Redis (`6379`) running |
| Supabase Auth & Private Storage | `ALREADY_IMPLEMENTED_AND_VERIFIED` | `CONFIGURED` | Custom SMTP `.xyz` domain deferred cleanly per user scope |
| Google Gemini REST + Live WS | `ALREADY_IMPLEMENTED_AND_VERIFIED` | `CONFIGURED` | Fallback chain configured; rate-limit fallback hardened |
| Olostep Web Intelligence | `ALREADY_IMPLEMENTED_AND_VERIFIED` | `CONFIGURED` | Monitor webhook (`X-Olostep-Secret`) mounted |
| Crustdata Enrichment | `ALREADY_IMPLEMENTED_AND_VERIFIED` | `CONFIGURED` | 24h DB cache active |
| Sentry (Frontend + Backend + ARQ) | `ALREADY_IMPLEMENTED_AND_VERIFIED` | `CONFIGURED` | Live events verified (`NEXTERAS-FRONTEND-1`, `BACKEND-1/2`) |
| PostHog Analytics (US Cloud `781302`) | `ALREADY_IMPLEMENTED_AND_VERIFIED` | `CONFIGURED` | Live web events verified; `"Discard client IP data"` toggle recommended |
| Resend Email | `PARTIALLY_IMPLEMENTED` | `RESEND_API_KEY` `CONFIGURED` | `.xyz` sending domain intentionally deferred to deployment phase |
| n8n Webhook / Service Auth | `NOT_IMPLEMENTED` | `UNSET` | `WEBHOOK_HMAC_SECRET`, `N8N_SERVICE_TOKEN`, `N8N_WEBHOOK_BASE_URL` missing |
| WhatsApp Business Cloud API | `NOT_IMPLEMENTED` | `UNSET` | Meta Business WABA token & approved utility templates unavailable |
| Google Calendar API / `.ics` | `NOT_IMPLEMENTED` | `UNSET` | Zero-auth `.ics` generation can be built immediately; OAuth blocked on GCal client creds |
| Web Push (VAPID / OneSignal) | `NOT_APPLICABLE` / Deferred | `UNSET` | Deferred to mobile/PWA milestone per architecture catalog |

---

## 6. Discovered Security & Architecture Gaps (Verified in Current Code)

1. **`P0` RBAC Role Auto-Approval (`apps/api/app/services/profiles.py:230-260`):** While `PUT /api/v1/users/me` checks `role_verification_status == 'verified'` + verified org/university fields (`403` when missing), `POST /api/v1/users/me/role-request` auto-approves `company` and `university` roles simply if `work_email` uses a non-consumer or academic domain suffix **without** verifying email ownership (`current_user.email == work_email`) or `PORTAL_INVITE_CODE`.
2. **`P0` Cross-Company Applicant Leakage (`apps/api/app/api/v1/portals.py:564-567, 607-618`):** `list_company_applicants` includes `| (Opportunity.organization_id.is_(None))` and `advance_company_application` permits updates when `org_id is None` or `opp.organization_id is None`.
3. **`P0` Cross-University Student Data & Verification Bypass (`apps/api/app/api/v1/portals.py:669-775`):** `get_university_overview`, `list_university_students` (delegating to `list_company_candidates`), and `verify_university_student` do not filter or authorize against the officer's `verified_university_name`.
4. **`P1` Missing Transactional Outbox, Consent & Quiet Hours:** Notifications write only to `public.notifications`; no outbox table, no HMAC-SHA256 webhook signing/replay window, no scoped `automation_worker` service token, no RFC 8058 unsubscribe endpoint, and no DPDP channel/quiet-hour gating.
5. **`P1` Prompt-Injection Isolation Gap for Scraped JDs:** Future n8n LLM formatting nodes need strict `<untrusted_job_description>` delimiters and zero mutating tools.
6. **`P2` Nil System UUID FK Risk (`apps/api/app/services/intelligence.py:1098`):** `sync_live_catalog_and_monitors` passes nil `UUID("00000000-...")` to `research_opportunities`, which could violate FK constraints if `olostep_usage_logs.user_id` is non-null unless passed as `None`.

---

## 7. Baseline Implementation Status — Workflows `WF-01`–`WF-10` & Categories `A`–`O`

| ID | Workflow / Category Scope | Baseline Status | Notes |
| :--- | :--- | :--- | :--- |
| `WF-01` | Smart Registration & Welcome (Cat A) | `NOT_IMPLEMENTED` | Missing `welcome_sent_at`, `user.first_login` outbox, n8n workflow, Resend domain |
| `WF-02` | Career Passport Assistant (Cat B) | `PARTIALLY_IMPLEMENTED` | Completeness scoring works in `career_passports.py`; reminders/outbox missing |
| `WF-03` | Opportunity Discovery & Dead Links (Cat C, D) | `PARTIALLY_IMPLEMENTED` | `sync_live_catalog_and_monitors`, `verify_opportunities_freshness`, ARQ tasks exist; n8n ingest/expire endpoints & coordination missing |
| `WF-04` | Personalized Matching & Alerts (Cat E) | `PARTIALLY_IMPLEMENTED` | `EligibilityEngine`, `pgvector`, `BaselineOpportunityRanker` implemented; outbox alerts & daily digest missing |
| `WF-05` | Resume Processing Coordinator (Cat F) | `PARTIALLY_IMPLEMENTED` | Upload, parse, tailor, ATS analyze, PDF/DOCX, ARQ `process_uploaded_resume` exist; outbox notifications & Passport diff alerts missing |
| `WF-06` | Application Prep & M11 Gate (Cat G, H) | `PARTIALLY_IMPLEMENTED` | LangGraph M11 pause, `ApprovalService`, `playwright_runner.py` M11/Env A guards exist; out-of-band notifications & 7-day follow-up missing |
| `WF-07` | Deadline & Follow-Up Watchtower (Cat H, L) | `PARTIALLY_IMPLEMENTED` | ARQ `check_opportunity_deadlines` (72h in-app) & Watchtower monitors CRUD exist; 24h/6h windows, `.ics`, quiet hours, n8n outbox missing |
| `WF-08` | Interview Preparation Assistant (Cat I, J) | `PARTIALLY_IMPLEMENTED` | `/interview/sessions` & Crustdata exist; prep dossier webhook, `.ics`/GCal holds & coaching digests missing |
| `WF-09` | Weekly Career Intelligence & Campus (Cat I, K, N) | `PARTIALLY_IMPLEMENTED` | Voice sessions & university metrics exist; weekly batch summary endpoint, post-voice recap outbox, institution placement digest missing |
| `WF-10` | Platform Operations & Recovery (Cat O) | `PARTIALLY_IMPLEMENTED` | Sentry/PostHog, `/health/ready`, `EmbeddingSubsystemUnavailableError` handling exist; Error Trigger workflow, outbox DLQ/retry endpoints missing |
| `M-Email` | Transactional Email via Resend (Cat M) | `BLOCKED_BY_EXTERNAL_CONFIGURATION` | `RESEND_API_KEY` set, `.xyz` custom domain DNS intentionally deferred until deployment phase |
| `M-InApp` | In-App Notifications (Cat M) | `ALREADY_IMPLEMENTED_AND_VERIFIED` | `public.notifications` + `GET/PATCH /notifications` live |
| `M-WhatsApp` | WhatsApp Business Cloud (Cat M) | `BLOCKED_BY_EXTERNAL_CONFIGURATION` | No Meta Business WABA token or approved templates available |
| `M-Calendar` | Google Calendar / `.ics` (Cat M) | `NOT_IMPLEMENTED` (OAuth `BLOCKED_BY_EXTERNAL_CONFIGURATION`) | `.ics` export can be implemented directly; Google Calendar OAuth lacks client credentials |
| `M-Push` | Web Push Notifications (Cat M) | `NOT_APPLICABLE` | Deferred to future PWA/mobile milestone |
