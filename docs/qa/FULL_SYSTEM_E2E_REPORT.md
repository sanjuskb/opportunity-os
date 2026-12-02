# NexteRaS — Phase 8 Full-System End-to-End Verification Report

## 1. Execution Environment
- **Backend API:** Live FastAPI (`http://127.0.0.1:8000/api/v1`) connected to live local **PostgreSQL 17** and **Redis**.
- **Web Frontend:** Next.js 15.2.1 (`next start` at `http://127.0.0.1:3000` for public/redirect verification; isolated `--turbopack` at `http://localhost:3000` with mock GoTrue `:54399` for authenticated UI hydration).
- **Worker:** ARQ background worker (`python -m app.tasks.worker`) verified via `--healthcheck` (`worker_liveness=True database=True redis=True`, exit code `0`).
- **Database Cleanliness:** All synthetic `e2e-*` rows created during live E2E execution were deleted inside `finally` cleanup blocks and verified afterward (`SELECT count(*) FROM auth.users WHERE email LIKE 'e2e-%'` → `0`).

## 2. Backend & Cross-Layer User Journeys (Journeys `A`–`H`)

| Journey | Verified Flow & Assertions | Live HTTP / DB Result |
| :--- | :--- | :--- |
| **A — Auth & Role Guard** | Verified `GET /users/me` (`200 OK`), `POST /users/me/role-request` (`201 Created`, unmatched `workEmail` forced to `pending`), and `PUT /users/me` role escalation rejection (`403 Forbidden`). | **PASS** |
| **B — Career Passport & DPDP Preferences** | Updated canonical passport (`PATCH /career-passport/canonical`, `200 OK`, verified non-blocking `try_upsert_student_embedding` after `BUG-010`), toggled notification consent (`PUT /users/me/preferences`, `GET /users/me/preferences`), and verified signed RFC 8058 suppression via `POST /preferences/unsubscribe` (`200 OK`, `emailDigest=False`). | **PASS** |
| **C — Discovery Ingestion (SSRF + Valid), Eligibility & `.ics`** | Submitted mixed batch to `POST /internal/opportunities/ingest-batch`: localhost SSRF target (`http://127.0.0.1:8000/...`) rejected while valid internship row inserted (`insertedCount=1`, `rejected=1`) with valid PG CHECK status (`BUG-012`); ran `POST /eligibility/evaluate` (`status="eligible"`); downloaded RFC 5545 calendar (`GET /opportunities/{id}/calendar.ics` → `200`, `BEGIN:VCALENDAR`). | **PASS** |
| **D — Resume Create, Analyze, Tailor & PDF Export** | Created resume (`POST /resumes` → `201`), ran analysis (`POST /resumes/{id}/analyze` → `200`), tailored (`POST /resumes/{id}/tailor` → `200`), and exported binary PDF (`GET /resumes/{id}/pdf` → `200`, `%PDF` signature). | **PASS** |
| **E — Application & M11 Human Approval Gate** | Created application (`POST /applications` → `201`), seeded `agent_sessions` + pending `approval_requests` row, verified signed n8n callback `POST /internal/webhooks/n8n-callback` attempting `"action": "approve"` rejected (`403 Forbidden`), verified stale timestamp replay (`-600s`) rejected (`403`), and verified explicit student decision `POST /agents/approvals/{id}/decision` succeeded (`200 OK`, `status="approved"`). | **PASS** |
| **F — Watchtower & Due Deadlines** | Created monitor (`POST /watchtower/monitors` → `201`, Olostep external call degraded gracefully when unconfigured without failing local persistence) and queried `GET /internal/automation/due-deadlines-and-followups` with `N8N_SERVICE_TOKEN` (`200 OK`). | **PASS** |
| **G — Interview, Calendar `.ics`, Voice Ticket & Analytics** | Created mock interview (`POST /interview/sessions` → `201`), confirmed unauthenticated `GET /interview/sessions/{id}/calendar.ics` fails closed (`401 Unauthorized`), confirmed authenticated owner downloads `.ics` (`200 OK`, `BEGIN:VCALENDAR`), generated `POST /voice/tickets` (`200 OK` with `ticket`), and queried `GET /analytics/overview` (`200 OK`). | **PASS** |
| **H — Company & University Tenant Isolation** | Scoped opportunity to Org A; confirmed cross-org Officer C2 (`PATCH /company/applications/{id}/advance`) blocked (`403 Forbidden`) while owner Officer C1 succeeded (`200 OK`). Confirmed University Officer U1 blocked from verifying out-of-institution student (`403 Forbidden`) and permitted for cohort student (`200 OK`); queried `GET /internal/automation/university-digests` (`200 OK`). | **PASS** |

## 3. Outbox Signed Webhook Dispatch Verification
- `dispatch_pending_outbox_events` drained **`9`** live queued events from PG17 to an ephemeral local HTTP webhook receiver (`http://127.0.0.1:8789`).
- Every request included `X-NexteRaS-Timestamp` and `X-NexteRaS-Signature`; `verify_webhook_signature` verified **`9/9`** deliveries (`all_hmac_valid: true`).
