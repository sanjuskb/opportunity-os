# NexteRaS (Opportunity OS) — Event Taxonomy, Outbox & Webhook Specification

**Document Status:** Architecture Research & Planning Proposal *(Zero Schema or Code Modified)*  
**Golden Rule:** **Never expose `SUPABASE_SERVICE_ROLE_KEY` to n8n Cloud Pro.** All communication from NexteRaS to n8n flows through authenticated, HMAC-signed Outbox Webhooks; all n8n writebacks enter strictly through scoped, Pydantic-validated FastAPI endpoints.

---

## 1. Event Delivery Architecture Evaluation

| Mechanism | Reliability | Security / Least Privilege | Latency | Verdict for NexteRaS |
|---|---|---|---|---|
| **1. Transactional Outbox (`[PROPOSED]`) + FastAPI/ARQ HMAC Dispatcher** | **Highest.** Domain write & outbox row commit in **one atomic PostgreSQL transaction** (`ACID`). Guaranteed at-least-once delivery with retries, DLQ, and replay. | **Highest.** Payload is curated explicitly by Pydantic serializer (no accidental leakage of full DB rows or secrets); signed via HMAC-SHA256. | Low (`~100–500ms` background push + immediate n8n `200 OK`). | **RECOMMENDED PRIMARY PATTERN** across all domain, ML, application, interview, and agent events. |
| **2. Supabase Database Webhooks (`pg_net`)** | **Moderate.** Async trigger post-commit via `pg_net`; limited debugging when remote endpoint times out or Postgres is self-hosted locally without `pg_net` hooks configured. | **Lower.** Often forwards raw table tuples (`record` / `old_record`), risking accidental PII / encrypted path leakage unless wrapped cleanly. | Fast (`~100ms`). | **Secondary / Backup Only** (e.g., emergency `auth.users` audit if FastAPI bypassed). Currently NexteRaS runs data PG17 in local Docker + hosted Supabase Auth separately, so DB Webhooks won't even fire symmetrically across split DB/Auth! |
| **3. Supabase Edge Functions** | **High** in full hosted Supabase, **Split Friction** today (NexteRaS hosts API logic in Python/FastAPI + PG17 in Docker locally). | High (Deno runtime). | Low. | **Not Recommended Now.** Adds a second TypeScript backend alongside Python FastAPI unnecessarily; keep Deno Edge Functions optional only for future native GoTrue Auth Email Hooks. |
| **4. Direct n8n Scheduled Polling** | **Robust** against webhook downtime (pull recovery). | Needs scoped read APIs (`cursor` / `since`). | High (`15m–24h`). | **Recommended ONLY for Scheduled Batch Workflows (`WF-03` Discovery, `WF-07` Deadlines, `WF-09` Weekly Digest) and Outbox Reconciliation Sweeps.** |

---

## 2. Recommended Hybrid Event & Outbox Architecture

```mermaid
sequenceDiagram
    participant Service as "FastAPI Service / LangGraph Node / ARQ Worker"
    participant DB as "PostgreSQL 17 (Domain Table + automation_outbox_events)"
    participant Dispatch as "Outbox Dispatcher (FastAPI AsyncTask + ARQ Safety Sweep)"
    participant n8n as "n8n Cloud Pro Webhook (Respond: Immediately)"
    participant APIWrite as "FastAPI /api/v1/internal/* (Scoped Service JWT)"

    Service->>DB: BEGIN TX -> Mutate Domain Row + INSERT outbox_event(idempotency_key, status='pending') -> COMMIT
    Dispatch->>DB: Claim pending rows (FOR UPDATE SKIP LOCKED)
    Dispatch->>n8n: POST /webhook/<workflow> (Headers: X-NexteRaS-Event-Id, X-NexteRaS-Timestamp, X-NexteRaS-Signature HMAC-SHA256)
    n8n-->>Dispatch: HTTP 200 OK (Immediately within <50ms -> avoids 100s timeout)
    Dispatch->>DB: Mark status='dispatched' (or backoff retry_count++ / dead_letter after 5 fails)
    n8n->>n8n: Verify HMAC + Deduplicate + Format AI + Send Resend/WhatsApp/Calendar
    n8n->>APIWrite: POST /api/v1/internal/webhooks/delivery-receipt (Service JWT)
    APIWrite->>DB: INSERT automation_delivery_logs (unique idempotency_key)
```

### Proposed Automation Database Tables (`[PROPOSED SCHEMA]` — Do Not Apply Without Approval)

1. **`public.automation_outbox_events` `[PROPOSED]`:**
   - `id UUID PRIMARY KEY`
   - `event_type VARCHAR(100) NOT NULL` (e.g. `application.approval.requested`)
   - `aggregate_type VARCHAR(50) NOT NULL` (`user`, `opportunity`, `resume`, `application`, `interview`, `agent_session`)
   - `aggregate_id UUID NOT NULL`
   - `user_id UUID REFERENCES public.profiles(id) ON DELETE SET NULL`
   - `idempotency_key TEXT UNIQUE NOT NULL`
   - `payload JSONB NOT NULL` (strictly minimized non-secret JSON fields)
   - `status VARCHAR(20) NOT NULL DEFAULT 'pending'` (`pending | dispatched | failed | dead_letter`)
   - `retry_count INT NOT NULL DEFAULT 0`
   - `next_attempt_at TIMESTAMPTZ NOT NULL DEFAULT NOW()`
   - `last_error TEXT`, `dispatched_at TIMESTAMPTZ`, `created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()`
2. **`public.automation_delivery_logs` `[PROPOSED]`:**
   - `id UUID PRIMARY KEY`, `outbox_event_id UUID`, `workflow_name VARCHAR(80)`, `channel VARCHAR(30)` (`email | whatsapp | calendar | ops`), `user_id UUID`, `idempotency_key TEXT UNIQUE NOT NULL`, `provider_message_id TEXT`, `status VARCHAR(30)` (`sent | skipped_opt_out | skipped_quiet_hours | failed | bounced`), `delivered_at TIMESTAMPTZ DEFAULT NOW()`.

*(Note: Adding an optional `welcome_sent_at TIMESTAMPTZ` & `notification_consent JSONB` column on `public.profiles` / `public.user_preferences` completes consent + welcome deduplication cleanly.)*

---

## 3. Complete Event Taxonomy Specification

*Implementation Distinction:* FastAPI currently creates rows in `public.agent_events`, `public.notifications`, and `public.analytics_events` (`[IMPLEMENTED]`). **None** of the outbound webhook events below emit outside FastAPI today (`100%` `[PROPOSED EVENTS]` powered by the recommended Outbox pattern).

| Event Name | Source Service / File (Exact Code Anchor) | Idempotency Key Format | Core Curated Payload Fields | Target n8n Workflow(s) | Status |
|---|---|---|---|---|---|
| **`user.registered`** | `handle_new_user()` / `ensure_for_user()` ([profiles.py](file:///d:/ai%20career%20intelligence%20autonomous%20system/apps/api/app/repositories/profiles.py)) | `user:reg:{user_id}` | `user_id`, `auth_provider`, `user_role`, `created_at` *(Note: hold welcome email until verified login)* | Internal metrics (`analytics`) | `[PROPOSED]` |
| **`user.first_login`** | `ProfileService.update_profile` / first verified `ensure_for_user` ([services/profiles.py](file:///d:/ai%20career%20intelligence%20autonomous%20system/apps/api/app/services/profiles.py)) | `wf01:welcome:{user_id}` | `user_id`, `email`, `full_name`, `preferred_language`, `auth_provider`, `onboarding_completed` | **`WF-01`** (Welcome Email), PostHog track | `[PROPOSED]` |
| **`user.profile.updated`** | `ProfileService` & `StudentProfileService.upsert_student_profile` ([services/profiles.py](file:///d:/ai%20career%20intelligence%20autonomous%20system/apps/api/app/services/profiles.py)) | `profile:upd:{user_id}:{sha256_ts_min}` | `user_id`, `completeness_score`, `changed_fields`, `skills_count`, `preferred_language` | **`WF-02`** (Passport Coach), **`WF-04`** (Match Refresh) | `[PROPOSED]` |
| **`career_passport.completed`** | `CareerPassportService.add_item` / threshold check ([career_passports.py](file:///d:/ai%20career%20intelligence%20autonomous%20system/apps/api/app/services/career_passports.py)) | `passport:done:{user_id}` | `user_id`, `passport_id`, `projects_count`, `certifications_count` | **`WF-02`** (Congrats & Badge) | `[PROPOSED]` |
| **`resume.uploaded`** | `ResumesService.upload_resume` ([resumes.py](file:///d:/ai%20career%20intelligence%20autonomous%20system/apps/api/app/services/resumes.py)) | `resume:up:{resume_id}` | `user_id`, `resume_id`, `filename`, `file_ext`, `storage_mode` *(no signed URL in logs)* | Audit / Status tracking | `[PROPOSED]` |
| **`resume.processed`** | ARQ `process_uploaded_resume` ([jobs.py](file:///d:/ai%20career%20intelligence%20autonomous%20system/apps/api/app/tasks/jobs.py)) & `ResumesService.analyze_resume` | `resume:proc:{resume_id}:{version}` | `user_id`, `resume_id`, `ats_score`, `extracted_skills`, `new_passport_candidates`, `status` (`ok|failed`) | **`WF-05`** (Parse Summary / Failure Help), **`WF-04`** | `[PROPOSED]` |
| **`opportunity.discovered`** | `IntelligenceService.research_opportunities` & `sync_live_catalog` ([intelligence.py](file:///d:/ai%20career%20intelligence%20autonomous%20system/apps/api/app/services/intelligence.py)) | `opp:disc:{opp_id}:{content_hash}` | `opportunity_id`, `title`, `organization`, `type`, `source_provider`, `source_url` | Verification queue (`WF-03` Step 2) | `[PROPOSED]` |
| **`opportunity.verified`** | Post-dedup, Org enrichment & `embed_opportunity` ready ([embeddings.py](file:///d:/ai%20career%20intelligence%20autonomous%20system/apps/api/app/tasks/embeddings.py)) | `opp:ver:{opp_id}:{content_hash}` | `opportunity_id`, `title`, `organization`, `verification_tier`, `required_skills`, `deadline` | **`WF-04`** (Eligible Match Fan-Out) | `[PROPOSED]` |
| **`opportunity.expiring`** | ARQ `check_opportunity_deadlines` ([embeddings.py](file:///d:/ai%20career%20intelligence%20autonomous%20system/apps/api/app/tasks/embeddings.py)) | `wf07:{tier}:{user_id}:{opp_id}` | `user_id`, `opportunity_id`, `title`, `organization`, `deadline`, `hours_remaining`, `window_tier` (`72h|24h`), `application_status` | **`WF-07`** (Watchtower Deadline Alerts) | `[PROPOSED]` |
| **`opportunity.matched`** | Batch match evaluation (`EligibilityEngine` + `pgvector` >= `85%`) | `wf04:match:{user_id}:{opp_id}` | `user_id`, `opportunity_id`, `match_score`, `is_eligible`, `matched_skills`, `missing_skills`, `preferred_language` | **`WF-04`** (High-Match Instant / Digest) | `[PROPOSED]` |
| **`application.preparation.started`** | `AgentOrchestratorService.start_run` ([orchestrator.py](file:///d:/ai%20career%20intelligence%20autonomous%20system/apps/api/app/agents/orchestrator.py)) | `app:prep:{session_id}` | `user_id`, `session_id`, `opportunity_id`, `workflow_type` | Observability / Live tracking | `[PROPOSED]` |
| **`application.approval.requested`** | `m08_human_approval_gate` M11 interrupt (`orchestrator.py`) & `prepare_application_automation` | `wf06:appr:{approval_id}` | `user_id`, `approval_request_id`, `session_id`, `application_id`, `opportunity_id`, `opportunity_title`, `organization`, `portal_url`, `filled_fields_keys`, `expires_at` | **`WF-06`** (Urgent HITL Review Notification) | `[PROPOSED]` |
| **`application.approved`** | `ApprovalService.decide_approval` (`approved=True`, [approvals.py](file:///d:/ai%20career%20intelligence%20autonomous%20system/apps/api/app/services/approvals.py)) | `app:decided:{approval_id}:approved` | `user_id`, `approval_request_id`, `application_id`, `decision_at` | Internal Audit / Playwright trace | `[PROPOSED]` |
| **`application.submitted`** | `execute_approved_submission()` ([playwright_runner.py](file:///d:/ai%20career%20intelligence%20autonomous%20system/apps/api/app/automation/playwright_runner.py)) / `m09` | `wf06:sub:{application_id}` | `user_id`, `application_id`, `opportunity_id`, `opportunity_title`, `organization`, `submission_method`, `submitted_at` | **`WF-06`** (Receipt Confirmation), **`WF-07`** (Follow-up) | `[PROPOSED]` |
| **`application.status.updated`** | `ApplicationsService.transition_status` & `PortalService.advance_application` ([portals.py](file:///d:/ai%20career%20intelligence%20autonomous%20system/apps/api/app/api/v1/portals.py)) | `app:stat:{app_id}:{new_status}` | `user_id`, `application_id`, `opportunity_id`, `old_status`, `new_status`, `source` (`recruiter|student|system`) | **`WF-08`** (if shortlisted/interview), Status Email | `[PROPOSED]` |
| **`interview.scheduled`** | Recruiter advance / Student session booking ([interview.py](file:///d:/ai%20career%20intelligence%20autonomous%20system/apps/api/app/services/interview.py)) | `int:sched:{session_id}` | `user_id`, `interview_session_id`, `opportunity_id`, `role_title`, `company_name`, `scheduled_for` | **`WF-08`** (Research Dossier + `.ics` / GCal) | `[PROPOSED]` |
| **`interview.completed`** | `InterviewService.submit_response` final turn ([interview.py](file:///d:/ai%20career%20intelligence%20autonomous%20system/apps/api/app/services/interview.py)) | `int:done:{session_id}` | `user_id`, `interview_session_id`, `overall_score`, `strengths`, `improvements`, `preferred_language` | **`WF-08`** (Bilingual Feedback + English Plan) | `[PROPOSED]` |
| **`skill_gap.detected`** | `EligibilityEngine` recurring missing skills (`eligibility.py`) | `gap:{user_id}:{skill_hash}:{YYYY-MM}` | `user_id`, `missing_skills`, `target_roles`, `recommended_category` | **Category I** (Weekly Coach Plan) | `[PROPOSED]` |
| **`career_milestone.completed`** | Verified project added / 100% Passport / milestone check | `mile:{user_id}:{milestone_code}` | `user_id`, `milestone_code`, `title`, `xp_or_readiness_delta` | **`WF-09`** / Achievement Badge Email | `[PROPOSED]` |
| **`system.ops.failed`** *(extra)* | Outbox max retries exceeded / ARQ `EmbeddingSubsystemUnavailableError` / Gemini `429` spike | `ops:{component}:{hash_hour}` | `component`, `error_type`, `severity`, `recoverable`, `correlation_id` *(no secrets)* | **`WF-10`** (Ops Alert & Safe Retry) | `[PROPOSED]` |

---

## 4. Proposed FastAPI Endpoints Needed for Safe n8n Integration (`[PROPOSED ENDPOINTS]`)

All endpoints below are **new proposals** (none exist today in `router.py`); they MUST reside under an internal service prefix guarded by scoped service authentication + narrow Pydantic schemas (replacing direct DB queries inside n8n):

1. `GET /api/v1/internal/automation/students/{user_id}/summary` — Returns sanitized profile + language + notification consent + onboarding status for `WF-01`/`WF-02`.
2. `GET /api/v1/internal/automation/incomplete-onboarding` — Cursor-paginated users needing onboarding/resume nudges (`WF-01`/`WF-02`).
3. `POST /api/v1/internal/opportunities/ingest-batch` — Validates, sanitizes, deduplicates external n8n-harvested opportunities & triggers Crustdata/ARQ (`WF-03`).
4. `PATCH /api/v1/internal/opportunities/{opportunity_id}/expire` — Marks dead/404 links `is_active=false` & logs audit (`WF-03`/Category D).
5. `POST /api/v1/internal/automation/match-students` — Executes existing `EligibilityEngine` + `pgvector` across new opportunities -> returns eligible matches + anonymized explanations (`WF-04`).
6. `GET /api/v1/internal/automation/due-deadlines-and-followups` — Queries due `72h`/`24h` saved/drafted opportunities, unapproved M11 holds `> 24h`, and 7-day submitted applications (`WF-07`).
7. `GET /api/v1/internal/automation/weekly-career-digest` — Aggregates weekly progress stats from PG17 SQL in bulk cursor pages (`WF-09`).
8. `POST /api/v1/internal/webhooks/delivery-receipt` — Persists `automation_delivery_logs`, updates `welcome_sent_at`, handles Resend bounce/unsubscribe webhooks (`GET/POST /api/v1/preferences/unsubscribe?token=...` signed token route for RFC 8058 1-click email opt-out).
9. `GET /api/v1/internal/automation/ops-health-audit` & `POST /api/v1/internal/automation/outbox/{id}/retry` — Dead-letter inspection and safe replay (`WF-10`).
