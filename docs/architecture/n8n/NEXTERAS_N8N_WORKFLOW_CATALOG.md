# NexteRaS (Opportunity OS) — n8n Workflow Catalog & Detailed Blueprints

**Document Status:** Architecture Research & Planning Proposal *(Zero Workflows Created in n8n; Zero Code Modified)*  
**Coverage:** Complete Use-Case Discovery across **Categories A–O** + Engineering Blueprints **`WF-01` through `WF-10`**.

> **Notation Guide:** Every capability, route, or schema referenced uses exact codebase names and explicit implementation tags:
> - `[IMPLEMENTED]` — Exists and verified in codebase today.
> - `[PARTIAL]` — Scaffold/endpoint exists, missing wiring, worker extra, or template config.
> - `[PROPOSED ENDPOINT]` / `[PROPOSED EVENT]` / `[PROPOSED TABLE]` — Does **not** exist yet; required for full n8n integration.

---

## 1. Comprehensive Use-Case Discovery (Categories A–O)

### Category A — Account, Authentication & Onboarding Automation

**Critical Architectural Answer — When Should the Personalized Welcome Email Trigger?**
- **DO NOT trigger on raw `auth.users` INSERT (`signup`) before email verification:** On unverified signup (`email_verified: false`), an attacker could abuse registration forms to spam arbitrary victim inboxes. Furthermore, Google OAuth users skip email signup verification completely and arrive directly with an authenticated session!
- **Canonical Trigger Design:** Trigger `WF-01` cleanly **exactly once per user** using an idempotent PostgreSQL boolean/timestamp marker on `public.profiles` (`welcome_sent_at TIMESTAMPTZ` `[PROPOSED]` or `automation_delivery_logs` unique constraint `(workflow_id='wf01_welcome', entity_id=user_id)`), fired upon the earliest of:
  1. **First Verified Session Provisioning (`user.first_login` `[PROPOSED EVENT]`):** Covers **all three** onboarding paths uniformly — PKCE Email Link verification (`/auth/callback`), 6-digit Email OTP verification (`verifyOtp`), AND Google OAuth registration (`AuthProvider` calling `PUT /api/v1/users/me` on first load)!
  2. **Welcome vs. Login Notification Policy (Zero Spam):**
     - **First Login Ever:** Send the rich personalized **Welcome & Getting Started Email** (account ready confirmation, personalized greeting using `preferred_language`, how hybrid matching works, direct CTAs to `/onboarding`, `/career-passport`, and `/resume`).
     - **Subsequent Logins:** Do **NOT** email on every routine JWT refresh or normal login (severe inbox fatigue). Emit `user.login.security_alert` `[PROPOSED]` **only** when reliable security heuristics trigger (e.g., new country/ASN or unknown device fingerprint parsed inside FastAPI auth middleware `[PROPOSED]`, or password/OAuth provider linked). Respect Supabase Auth's native secure flows for Password Reset and Confirmation links (`{{ .ConfirmationURL }}` / `{{ .Token }}`).

| # | Use Case | Status | Trigger | Key Systems / APIs | Priority |
|---|---|---|---|---|---|
| A1–A4 | Unified First-Verified Welcome Email (Signup Link, OTP, Google OAuth) | `[PROPOSED]` | `user.first_login` outbox event | FastAPI Outbox, Gemini (optional intro personalization), Resend/SMTP | **P0** |
| A5–A6 | Security Login / New Device Alert (anti-spam gated) | `[PROPOSED]` | `user.login.security_alert` (anomaly only) | FastAPI IP/UA fingerprint tracker, Resend/SMTP | **P2** |
| A7–A11 | Incomplete Onboarding & Career Passport Sequence (24h / 72h / 7d) | `[PROPOSED]` | Scheduled check (`GET /internal/automation/incomplete-onboarding`) | FastAPI, Postgres `student_profiles`, Resend | **P0** |
| A9 | Missing Resume Upload Nudge (triggered 48h post-onboarding if `resumes == 0`) | `[PROPOSED]` | Cron -> check `resumes` count | FastAPI + Resend | **P1** |
| A12 | First High-Match Opportunity Trio After Onboarding Completion | `[PROPOSED]` | `onboarding.completed` -> `POST /opportunities/discover` | FastAPI Matching Engine + Resend + Notification | **P0** |
| A13 | Re-engagement Digest for Inactive Users (14d / 30d zero activity) | `[PROPOSED]` | Scheduled `analytics_events` inactivity query | FastAPI + Gemini + Resend (opt-in) | **P2** |
| A14–A15 | Password Reset / Email Change Security Audit Copy | `[PARTIAL]` | Supabase Auth Hook `[PROPOSED]` / Auth logs | Respects Supabase native GoTrue reset link; optional audit log | **P2** |

---

### Category B — Career Passport Automation

| # | Use Case | Real-World Student Scenario | Trigger & Actions | Systems / Status |
|---|---|---|---|---|
| B1–B2 | AI Career Passport Summary & Bio Polish | 1st-year student finishes onboarding with sparse bio `"Looking for tech roles"`. | `user.profile.updated` -> n8n reads skills/projects via scoped FastAPI API -> Gemini crafts concise ATS headline -> pushes suggestion notification (student applies with 1 click). | **Gemini + FastAPI** `[PROPOSED]` (`P1`) |
| B3–B4 | Resume-to-Passport Enrichment Diff | Student uploads a PDF resume containing 3 hackathon projects not yet in `career_passports.projects`. | `resume.processed` -> n8n diffs extracted vs Passport items -> sends review prompt: *"Add 3 extracted projects to your Verified Passport?"* -> FastAPI writes only upon confirmation (`never silent unverified edits`). | **FastAPI + ML Extractor** `[PROPOSED]` (`P1`) |
| B5–B8 | Missing Field & Completeness Scoring (`0–100%`) | Student has `cgpa=8.5` & `skills`, but `0` education items (`public.education == 0`) & `0` projects. | FastAPI computes completeness score -> `career_passport.incomplete` -> n8n sends weekly checklist or confirmation badge notification on 100% completion. | **FastAPI** `[PROPOSED]` (`P1`) |
| B9–B10 | Periodic Semester Refresh Reminder | Every ~120 days (end of semester), student's CGPA and coursework may be stale. | Scheduled cron -> targets accounts untouched >90 days -> gentle reminder email + link to `/settings` & `/career-passport`. | **n8n Cron + FastAPI** `[PROPOSED]` (`P2`) |

---

### Category C — Opportunity Discovery Automation

*Split Principle:* Direct Python ML indexing & PG17 SQL deduplication run inside FastAPI + ARQ (`[IMPLEMENTED]`: `IntelligenceService` & `refresh_live_opportunities_and_monitors`). n8n excels at **scheduled orchestration of diverse external sources, webhooks, RSS/JSON campus boards, and multi-source normalization pipelines** calling FastAPI ingestion endpoints!

| # | Use Case | Scheduling vs Event Pattern | Priority |
|---|---|---|---|
| C1–C6 | Internship, Full-Time, Scholarship, Fellowship, Hackathon & Research Feeds | **n8n Scheduled Crons** (`every 6h` internships/hackathons; `daily` fellowships/scholarships/research) querying curated APIs, RSS/Atom feeds, university feeds, and Olostep search/crawl -> `POST /api/v1/internal/opportunities/ingest` `[PROPOSED]`. | **P0/P1** |
| C7–C8 | Company Career Page & University Portal Monitors | **Olostep Monitors Webhook / n8n Poll** -> `/api/v1/watchtower/monitors` `[IMPLEMENTED]` -> triggers ingestion + notifications cleanly. | **P1** |
| C9–C10 | Olostep + Crustdata Coordinating Batch | n8n batches newly seen company domains -> calls FastAPI `POST /api/v1/companies/enrich` `[IMPLEMENTED]` (respecting Crustdata `24h` DB cache & API quotas) instead of calling Crustdata directly inside unthrottled loops. | **P0** |
| C11–C15 | Noise Filtering, Listicle Split, Normalization & Categorization | n8n strips obvious job-board aggregator listicles (`"400 Python Internships"`), extracts individual posting links via Olostep scrape, sanitizes HTML, passes to FastAPI deduplication & `type` classifier (`internship`, `fellowship`, `hackathon`, etc.). | **P0** |
| C16 | Opportunity Publication Digest Fan-Out | FastAPI emits `opportunity.verified` `[PROPOSED]` -> triggers Category E (`WF-04`) to match & notify eligible students. | **P0** |

---

### Category D — Opportunity Intelligence & Verification

**Critical Anti-Hallucination & Safety Rule:** An LLM **MUST NEVER** declare a listing "verified" on prose alone. Verification uses deterministic evidence states: `verified_official` (official ATS/company domain + active Crustdata firmographics + HTTP 200), `community_sourced` (known board, unverified org), `uncertain_needs_review`, or `expired_or_unreachable`.

| # | Use Case | What n8n Coordinates | Status |
|---|---|---|---|
| D1, D6, D7 | Freshness & Dead-Link Sweep | Daily cron fetches active `opportunities` (`limit` batches) -> HTTP `HEAD`/`GET` URL status check -> `404`/`410` or `"application closed"` DOM markers trigger `PATCH /api/v1/internal/opportunities/{id}/expire` `[PROPOSED]`. | `[PROPOSED]` (`P0`) |
| D2–D4 | Deadline, Eligibility & Company Enrichment | New external URL -> Olostep structured scrape -> Gemini **strict JSON extraction** for missing deadline/CGPA/batch -> FastAPI deterministic parser cross-check -> Crustdata `/company/enrich` `[IMPLEMENTED]` attached to `public.organizations`. | `[PARTIAL]` (`P1`) |
| D5, D9, D11, D12 | Domain Trust & Suspicious Listing Quarantine | Checks if `source_url` matches verified corporate ATS (`greenhouse.io`, `lever.co`, official `.com`/`.ac.in`) vs suspicious payment/Telegram patterns -> flags `uncertain` / `quarantined` without publishing to student feeds until reviewed. | `[PROPOSED]` (`P1`) |
| D10 | Listing Change Detection (Deadline Extended / Stipend Updated) | Monitor triggers change diff -> updates opportunity & re-runs `embed_opportunity` `[IMPLEMENTED]` if `content_hash` changes -> alerts bookmarked students (`saved_opportunities`). | `[PARTIAL]` (`P2`) |

---

### Category E — Personalized Matching & Recommendation Automation

**Strict Rule:** Never implement cosine vector matching or eligibility logic inside n8n JavaScript nodes. n8n triggers FastAPI's ML/SQL engine (`POST /api/v1/opportunities/discover` & `EligibilityEngine`) and strictly orchestrates digests, explanations, and delivery.

| # | Use Case | Trigger & Behavior | Status |
|---|---|---|---|
| E1–E2 | Instant Match Refresh After Onboarding or Skill Update | `user.profile.updated` / `onboarding.completed` -> n8n calls FastAPI match endpoint `[PROPOSED batch/user scope]` -> delivers Top 3 explained matches. | `[PROPOSED]` (`P0`) |
| E3–E4 | Daily Match Digest & Weekly Career Summary | Cron (`08:00 IST` daily / Sunday `19:00 IST`) respects `user_preferences.notification_frequency` (`daily`, `weekly`, `none`) -> batches matches from FastAPI -> Gemini creates concise 1-paragraph pitch per role in student's `preferred_language` -> sends digest. | `[PROPOSED]` (`P1`) |
| E5–E9 | High-Match Real-Time Alert (`>= 85%` Match + `is_eligible == true`) | `opportunity.matched` `[PROPOSED]` -> bypasses batch wait (respecting quiet hours & daily rate cap `<= 2/day`) -> sends urgent match explanation + missing prerequisites summary. | `[PROPOSED]` (`P0`) |
| E10–E11 | Preference Learning Feedback Loop | Tracking digest click / bookmark (`saved_opportunities`) feeds `analytics_events` `[IMPLEMENTED]` toward the 500-session threshold for GBDT training. | `[PARTIAL]` (`P2`) |

---

### Category F — Resume Intelligence Automation

| # | Use Case | End-to-End Integration | Status |
|---|---|---|---|
| F1–F5 | Upload -> Parse -> Ready/Failure Notification | `POST /api/v1/resumes/upload` `[IMPLEMENTED]` enqueues ARQ `process_uploaded_resume` `[IMPLEMENTED]` -> FastAPI emits `resume.processed` or `resume.processing_failed` `[PROPOSED]` -> n8n emails parsing summary (`skills found`, `ATS baseline`) or clear re-upload troubleshooting instructions. | `[PARTIAL]` (`P1`) |
| F6–F10 | Opportunity-Specific Tailoring & Version Alert | `resume.tailored` `[PROPOSED]` (triggered after `POST /resumes/{id}/tailor`) -> notifies student of ATS score delta and downloadable signed link (`/resumes/{id}/pdf` or Storage short-TTL link). | `[PARTIAL]` (`P1`) |
| F11–F13 | Resume Improvement & Stale Resume Nudge | Monthly cron flags resumes scoring `< 70%` ATS completeness or unchanged `> 60` days with target roles -> recommends specific Career Passport projects to strengthen gaps. | `[PROPOSED]` (`P2`) |

---

### Category G — Autonomous Application Workflows (Human-Controlled M11 Gate)

**Non-Negotiable Safety Contract:** NexteRaS enforces **zero unauthorized submissions**:
- No AI prompt or unauthenticated n8n webhook can click "Submit" (`HTTP 403 Forbidden` verified live in `playwright_runner.py`).
- Every external submission pauses in LangGraph `m08_human_approval_gate` -> `public.approval_requests(status='pending')`.
- Approval from n8n alerts **ONLY** via: (a) authenticated session deep link `/applications?approvalId=...`, or (b) `[PROPOSED]` HMAC-signed single-use short-TTL confirmation token verifying student identity before triggering `POST /api/v1/agents/approvals/{id}/decision`.
- CAPTCHA / OTP / 2FA (`requires_manual_completion`) halts Playwright cleanly and triggers an immediate manual-completion handoff alert containing the official `portal_url`.

| # | Use Case | Integration & Outcome | Priority |
|---|---|---|---|
| G1–G7 | Application Preparation Notification (`ready_for_review`) | `POST /api/v1/agents/runs` runs `m01..m07` (eligibility revalidation, best resume selection, grounded cover letter/answer prep, Chromium dry-run screenshot) -> `application.approval.requested` `[PROPOSED]` fires when halted at M11. | **P0** |
| G8–G9 | Out-of-Band M11 Approval Request Notification | n8n sends rich approval email / opt-in WhatsApp with company name, role, filled fields summary, grounded resume match %, expiry timer, and *"Review & Approve Submission"* link (`/applications`). | **P0** |
| G10–G13 | Post-Approval Playwright Result & CAPTCHA Escalation | Approval triggers LangGraph `Command(resume=...)` + `execute_approved_submission()` inside FastAPI -> emits `application.submitted` or `application.manual_required` or `application.failed` -> n8n sends final receipt screenshot confirmation or manual CAPTCHA handoff link. | **P0** |
| G14–G16 | Duplicate Prevention & Post-Apply History Sync | FastAPI enforces unique constraint `applications(user_id, opportunity_id)` `[IMPLEMENTED]`; n8n updates student log, triggers 7-day follow-up timer (`WF-07`), and logs timeline receipt. | **P1** |

---

### Category H — Application Memory & Follow-Up Automation

| # | Use Case | Trigger & Behavior | Status |
|---|---|---|---|
| H1–H2, H7–H9 | Status Transition Alerts & Stale Pending Draft Reminders | `application.status.updated` `[PROPOSED]` notifies student cleanly (`shortlisted`, `interview_scheduled`, `accepted`, `rejected` — deduplicated per `(application_id, status)`). Cron reminds students if `approval_requests(status='pending')` sits unreviewed `> 24h`. | `[PROPOSED]` (`P1`) |
| H3, H10 | 7-Day Follow-Up & Post-Application Feedback | `7` days after `applied_at` if status still `submitted`, n8n sends polite LinkedIn/recruiter follow-up email draft via Gemini + collects interview feedback prompt. | `[PROPOSED]` (`P2`) |
| H4–H6 | Verified Interview / Offer / Rejection Celebration or Coaching | Triggered strictly on verified Company Portal action (`PATCH /company/applications/{id}/advance` `[IMPLEMENTED]`) or explicit student status update — Offer triggers onboarding/verification congrats; verified Rejection triggers constructive skill-gap recovery plan (`WF-08` / Category I). | `[PARTIAL]` (`P1`) |
| H11–H12 | Outcome Analytics Aggregation | Status transitions record `analytics_events` cleanly without duplicate notifications (`idempotency_key = sha256(app_id:status)`). | `[PARTIAL]` (`P2`) |

---

### Category I — Career Coach & Learning Automation

| # | Use Case | Trigger & Behavior | Priority |
|---|---|---|---|
| I1–I3 | Skill-Gap Learning & Project Roadmap | `skill_gap.detected` `[PROPOSED]` (when eligibility check reveals recurring missing skills across top saved roles) -> Gemini builds 2-week structured project blueprint -> emailed + saved as coach message (`conversations`). | **P1** |
| I4–I6 | Milestone & Project Completion Reminders | Scheduled weekly nudge checking active roadmap milestones -> rewards completion (`career_milestone.completed` `[PROPOSED]`) + suggests adding finished project to Career Passport. | **P2** |
| I7–I10 | Internship Readiness Index & Weekly Growth Digest | Weekly `WF-09` calculates Passport completeness, ATS trend, interview scores, and skill-gap closure rate. | **P1** |

---

### Category J — Interview Preparation Automation

| # | Use Case | Integration & English Readiness Focus | Priority |
|---|---|---|---|
| J1–J5 | Interview Scheduled -> Research Packet -> Calendar Invite | `interview.scheduled` `[PROPOSED]` (via company shortlist or student update) -> fetches Crustdata company profile + opportunity JD -> calls `POST /api/v1/interview/sessions` `[IMPLEMENTED]` -> creates **Google Calendar** prep blocks + emails Company Research Dossier. | **P1** |
| J6–J10 | Mock Interview Performance Report & Multilingual-to-English Bridge | `interview.completed` `[PROPOSED]` -> reads score & rubric breakdown -> Gemini generates a dual-track coaching email: concise encouragement in student's preferred native language (e.g., Telugu/Hindi) + concrete **Professional English phrasing upgrades & STAR bullet rewrites** + schedules 48h follow-up reflection. | **P1** |

---

### Category K — Multilingual Voice AI Automation

**Latency & Path Separation Rule:** Real-time speech streaming (`WS /api/v1/voice/stream`, Gemini Live 16kHz PCM audio, barge-in interruption, and quick career tool queries `/ai/chat`) requires sub-second round-trips and **MUST NEVER route through n8n**.

| # | Use Case | Why n8n Works Here (Async Post-Session Only) | Status |
|---|---|---|---|
| K1–K3, K5–K6 | Voice Session Recap, Task Handoff & Reminder Creation | When `WS /voice/stream` closes (`voice_session.completed` `[PROPOSED]`), FastAPI posts summary/intent -> n8n emails a multilingual bulleted transcript recap + creates student-approved Google Calendar reminders / triggers Discovery search (`POST /opportunities/discover`) asynchronously. | `[PROPOSED]` (`P2`) |
| K4, K8 | Voice-Guided Onboarding Continuation | Student starts onboarding via voice on mobile, drops early -> 2h later n8n sends a WhatsApp/Email resume link with pre-extracted fields awaiting confirmation. | `[PROPOSED]` (`P2`) |
| K7 | Voice Gateway Failure Alert | Sustained Gemini Live WS `1011`/`429` error spikes emit `system.ops.failed` -> triggers `WF-10` alert to engineering. | `[PROPOSED]` (`P1`) |

---

### Category L — Opportunity Watchtower

**Division Between Backend & n8n:** Basic database deadline scanning (`check_opportunity_deadlines`) and Crustdata API caching stay cleanly inside FastAPI/ARQ. n8n handles **multi-channel alerts (`72h` / `24h` / `6h` deadline tiers), saved-role urgency notifications, and Olostep Monitor webhook fan-out**.

| # | Use Case | Best Execution Owner | Priority |
|---|---|---|---|
| L1–L5 | Target Company & Watchlist Change Alerts | **Olostep Monitors Webhook -> n8n** (`HTTP Trigger`) -> calls FastAPI `POST /api/v1/internal/opportunities/ingest` -> alerts subscribers watching `opportunity_monitors.target_organization`. | **P1** |
| L6–L9 | Saved Opportunity & Draft Application Deadline Alerts (`72h` / `24h`) | **ARQ computes candidates (`check_opportunity_deadlines` `[IMPLEMENTED]`) -> emits `opportunity.expiring` -> n8n dispatches Email / Opt-in WhatsApp / Calendar Hold**. | **P0** |
| L10 | Daily & Weekly Watchlist Rollups | **n8n Scheduled Trigger** (`WF-07` / `WF-09`) queries active monitor diffs -> sends consolidated watchlist update. | **P2** |

---

### Category M — Notifications & Communication Infrastructure

**Critical Reality Check:** n8n Cloud Pro is an **orchestration layer, NOT an email MTA or transactional deliverability engine**. Passing high-volume HTML student digests through basic consumer Gmail SMTP triggers spam throttling immediately. NexteRaS should pair **n8n Cloud Pro** with a dedicated API transactional email provider (**Resend** via native `n8n-nodes-resend` or Postmark/AWS SES over authenticated domain DNS `SPF`/`DKIM`/`DMARC`).

| Channel | Technology Choice | Native n8n Support | Role & Rules in NexteRaS |
|---|---|---|---|
| **Transactional & Personalized Email** | **Resend** (dedicated sending domain) orchestrated by n8n | `n8n-nodes-resend` & `n8n-nodes-base.emailSend` | Primary out-of-band channel (`WF-01`, `WF-04`, `WF-06`, `WF-07`, `WF-09`). Must include RFC 8058 `List-Unsubscribe` header and track bounces via Resend webhooks back to FastAPI. |
| **In-App Notifications** | PostgreSQL `public.notifications` `[IMPLEMENTED]` | HTTP Request to FastAPI | Always populated atomically for critical states (M11 approvals, deadline alerts, submission receipts). |
| **WhatsApp Notifications** | **Meta WhatsApp Business Cloud API** (`[PROPOSED]`) | `n8n-nodes-base.whatsApp` | **Strictly opt-in only** via verified phone + Meta pre-approved template messages for high-urgency alerts: M11 Approval Gate (`WF-06`), 24h Deadline Expiry (`WF-07`), and Interview Invites (`WF-08`). Never bulk promotional blasts. |
| **Calendar Reminders** | **Google Calendar API** (`[PROPOSED]`) | `n8n-nodes-base.googleCalendar` (per-user OAuth) or `.ics` email attachment | Adds `.ics` attachments by default in deadline/interview emails (zero extra OAuth scopes needed!) plus optional 1-click Google Calendar OAuth sync. |
| **Web Push** | Future PWA / Web Push (`OneSignal` / VAPID) | HTTP Request / Community check | Deferred until mobile/PWA launch (`P2/P3`). |

**Notification Governance Rules (`public.user_preferences` + `[PROPOSED]` `notification_preferences` JSONB):**
1. Explicit opt-in consent per channel (`email_digest`, `email_urgent`, `whatsapp_urgent`, `calendar_invites`).
2. Enforce student local timezone **Quiet Hours** (`22:00 – 07:30 IST` for non-critical digests; urgent M11 approvals may deliver immediately only on explicit user setting).
3. Strict daily frequency caps (`max 1 digest/day`, `max 2 instant high-match alerts/day`).
4. Idempotency deduplication key required on every outbound message.

---

### Category N — University & Campus Automation

*Feature Status Distinction:* NexteRaS currently implements Company (`4` pages + `/company/*` endpoints) and University (`3` pages + `/university/*` endpoints + `university_verifications` table) portals in FastAPI/Next.js `[IMPLEMENTED]`, **with** RBAC governance caveats flagged in Security (`PUT /users/me`). The automated outbound workflows below are `[PROPOSED]` enhancements:

| # | Use Case | Trigger & Audience | Priority |
|---|---|---|---|
| N1–N2, N7–N8 | Campus Placement, Hackathon & Scholarship Digests | Weekly campus-wide opportunities filtered by `graduation_year`, `branch`, and institutional tags -> emailed to placement officers + eligible cohorts. | **P3** |
| N3–N4, N9–N10 | Student Placement Readiness & Department Reports | Monthly analytics rollup per `college_name` / `branch` (`GET /api/v1/university/overview`) -> formatted executive PDF/HTML briefing for Placement Deans. | **P3** |
| N5–N6 | Verification Queue Alerts for Placement Officers | Student submits Career Passport verification request -> alerts institutional officer queue (`POST /university/students/{id}/verify`) & notifies student upon approval. | **P2** |

---

### Category O — Internal Administration & Platform Operations

| # | Use Case | Trigger & Operational Benefit | Priority |
|---|---|---|---|
| O1–O4, O9 | API / Worker / n8n Failure & DLQ Recovery | n8n **Error Trigger** + periodic `GET /api/v1/health/ready` probe + ARQ heartbeats -> classifies `transient (429/503)` vs `fatal`, retries safe idempotent webhooks (`outbox` failed rows), and sends immediate Slack/Discord/Ops email alerts (catching issues like `EmbeddingSubsystemUnavailableError` cleanly). | **P1** |
| O5–O8 | Data Consistency, Un-embedded & Duplicate Hygiene | Nightly cron calls FastAPI admin health summary -> detects `opportunities` missing `opportunity_embeddings` (currently `3/35`), stale pending applications, noisy org strings, and triggers ARQ backfill once worker `[ml]` is active. | **P1** |
| O10–O15 | API Quota Monitoring (Gemini `429`, Olostep, Crustdata), Daily Usage & Security Alerts | Tracks external provider HTTP `429`/`402`/`503` counters & unusual auth failure spikes -> generates founder morning health digest & threshold alerts before external credits exhaust. | **P1** |

---

## 2. Detailed Blueprints for Top Workflows (`WF-01` – `WF-10`)

### WF-01: Smart Registration & Welcome Automation

```mermaid
flowchart LR
    T["Outbox Event: user.first_login\n(FastAPI ensure_for_user -> Outbox Dispatcher)"] --> W["Webhook: POST /webhook/nexteras-user-welcome\nRespond Immediately (200 OK)"]
    W --> HMAC["Code Node (JS): Verify X-NexteRaS-Signature\n(HMAC-SHA256 + 5m Timestamp Guard)"]
    HMAC --> AuthOK{"Valid Sig?"}
    AuthOK -->|"No"| Drop["Log Security Alert & Abort (Stop)"]
    AuthOK -->|"Yes"| Fetch["HTTP Request -> FastAPI (Service JWT)\nGET /internal/automation/students/{user_id}/summary"]
    Fetch --> Idemp{"welcome_sent_at IS NULL\nAND consent allows?"}
    Idemp -->|"Already Sent"| AckDup["Exit Cleanly (Idempotent No-Op)"]
    Idemp -->|"First Time"| Lang{"preferred_language\n!= en?"}
    Lang -->|"Yes"| Gem["Gemini Chat Node: Generate Personalized\nBilingual Welcome Note (JSON Schema)"]
    Lang -->|"en / Fast"| Tpl["Deterministic Personal HTML Template\n+ Onboarding / Passport / Resume Deep Links"]
    Gem --> Send["Resend Node: Send Welcome Email\n+ List-Unsubscribe Header"]
    Tpl --> Send
    Send --> Mark["HTTP Request -> FastAPI\nPOST /internal/webhooks/delivery-receipt\n(Sets welcome_sent_at & in-app Notification)"]
    Send -->|"Resend 5xx/429"| Err["Retry 3x Exp Backoff -> Error Trigger (WF-10)"]
```

- **Exact Trigger:** FastAPI Transactional Outbox webhook triggered on `user.first_login` `[PROPOSED EVENT]` (when `ProfileRepository.ensure_for_user()` or `PUT /users/me` confirms first active profile initialization across Signup link, OTP, or Google OAuth).
- **Input Payload:** `{ "event_id": "uuid", "event_type": "user.first_login", "occurred_at": "iso8601", "user_id": "uuid", "auth_provider": "email|google", "preferred_language": "en|hi|..." }`.
- **Output Payload:** Receipt posted to `POST /api/v1/internal/webhooks/delivery-receipt` `[PROPOSED ENDPOINT]` containing `{ "event_id", "workflow": "WF-01", "channel": "email", "provider_message_id", "status": "sent" }`.
- **n8n Node Sequence:** `Webhook (Immediate Response)` -> `Code (HMAC Verify)` -> `HTTP Request (FastAPI GET Student Summary)` -> `IF (Already Welcomed?)` -> `Switch (Language)` -> `Google Gemini Chat (optional greeting snippet)` -> `Resend (Send Email)` -> `HTTP Request (Mark Delivered)`.
- **APIs / DB Reads & Writes:** Reads `public.profiles`, `public.student_profiles`; writes delivery receipt + sets `welcome_sent_at` `[PROPOSED COLUMN]` and optional `public.notifications` welcome toast.
- **Auth & Security:** Outbound HMAC-SHA256 verification; n8n calls FastAPI with scoped `N8N_SERVICE_TOKEN` (no raw Postgres/Supabase `service_role`).
- **Idempotency:** `idempotency_key = "wf01:welcome:" + user_id`. Even if webhook replays 5 times, `welcome_sent_at` check prevents duplicate email.
- **Retry / Failure:** n8n node retry `3` attempts (`5s` backoff); permanent failures route to `WF-10` without blocking user login in Next.js.
- **Human Approval Gate:** None (standard transactional welcome).

---

### WF-02: Career Passport Completion Assistant
- **Trigger:** Outbox event `user.profile.updated` `[PROPOSED]` (post `/onboarding` or `/settings`) AND Daily `09:00 IST` schedule querying profiles `24h–72h` old with completeness `< 80%`.
- **Node Sequence:** `Trigger` -> `HTTP (GET /internal/automation/passport-completeness/{user_id} [PROPOSED])` -> `IF (score < 80 AND cooldown > 48h)` -> `Google Gemini Chat (1-sentence encouraging missing-section suggestion from grounded fields only)` -> `Resend / HTTP POST In-App Notification` -> `HTTP (Record Nudge Timestamp)`.
- **Data Read/Write:** Reads `student_profiles`, `career_passports`, `education`, `resumes`; writes `notifications` & `automation_delivery_logs` `[PROPOSED]`.
- **Idempotency Key:** `wf02:nudge:{user_id}:{YYYY-WW}` (max 1 automated email nudge per week).
- **Failure Path:** Skip email cleanly if student has zero verified email or opted out; log `skipped_opt_out`.

---

### WF-03: Automated Opportunity Discovery Pipeline

```mermaid
flowchart TD
    Cron["n8n Schedule: Every 6h (Internships/Hackathons)\n& Daily (Fellowships/Scholarships)"] --> Feeds["Parallel Sources:\n1. Olostep Batch Searches/Scrapes\n2. RSS / Campus Career Boards / Curated JSON"]
    Feeds --> Filter["Code Node (JS): Drop Listicles\n('400 Python Jobs', 'Telegram Updates') &\nValidate URL / Title Hygiene"]
    Filter --> Ingest["HTTP POST -> FastAPI [PROPOSED]\n/api/v1/internal/opportunities/ingest-batch\n(Auth: Scoped Service JWT)"]
    Ingest --> APIWork["FastAPI Backend + ARQ:\n- Pydantic + SSRF validation\n- Deduplicate by source_url / hash\n- Enrich Orgs via Crustdata (24h cache)\n- Enqueue ARQ embed_opportunity (384-d)"]
    APIWork --> Resp["Return newly_created_ids & matched_org_ids"]
    Resp -->|"newly_created_ids > 0"| Emit["FastAPI Outbox Emits:\nopportunity.verified -> Triggers WF-04"]
```

- **Trigger:** n8n Schedule (`0 */6 * * *` and `0 2 * * *`) OR Olostep Monitor webhook (`opportunity_monitors`).
- **Inputs / Outputs:** In: curated search queries + RSS URLs. Out: `{ "created_ids": [...], "deduplicated_count": N, "flagged_uncertain": M }`.
- **APIs Required:** Olostep API (`/v1/searches`, `/v1/scrapes` via `HTTP Request`), `[PROPOSED]` FastAPI `POST /api/v1/internal/opportunities/ingest-batch`, existing `POST /api/v1/companies/enrich` (internal cache check).
- **Idempotency & Deduplication:** FastAPI enforces canonical `source_url` + normalized `(title, organization)` hash uniqueness before DB insert.
- **Retry / Rate Limits:** Split batches into chunks of `10` URLs (`SplitInBatches` + `Wait` 1s) so Olostep/Crustdata rate limits (`429`) never overload API quotas. Reject non-HTTPS / private IPs cleanly in FastAPI (`validate_public_http_url`).

---

### WF-04: Personalized Opportunity Matching & Alerting
- **Trigger:** Outbox event `opportunity.verified` `[PROPOSED]` (high-priority match) OR Daily Digest Cron (`08:00 IST`).
- **Node Sequence:** `Trigger` -> `HTTP (POST /internal/automation/match-students [PROPOSED] wrapping EligibilityEngine + BaselineRanker + pgvector 384-d)` -> `SplitInBatches (per eligible student)` -> `Check Preferences (frequency, quiet_hours, daily_cap <= 2)` -> `Gemini Chat (translate concise match explanation into preferred_language)` -> `Resend Email + HTTP (Create In-App Notification)` -> `Record Delivery`.
- **Approval Gate:** None (read-only recommendation); respects `user_preferences.notification_frequency` strictly.
- **Idempotency Key:** `wf04:match:{user_id}:{opportunity_id}` (never alert twice for the same posting).

---

### WF-05: Resume Processing & Intelligence Coordinator
- **Trigger:** Outbox event `resume.uploaded`, `resume.processed`, or `resume.processing_failed` `[PROPOSED]` emitted by `ResumesService` / ARQ `process_uploaded_resume`.
- **Node Sequence:** `Webhook` -> `HMAC Verify` -> `Switch (status)` ->
  - `processed`: `HTTP (GET /resumes/{id} metadata)` -> `Diff extracted projects/skills vs Career Passport` -> `Resend + In-App Notification ("Resume parsed: 82% ATS, 4 new items ready to sync to Career Passport")` -> triggers `WF-04` recommendation refresh.
  - `failed`: `Resend troubleshooting guide` (check non-scanned PDF, `.docx` formatting, `<10MB` limit) + alert Ops (`WF-10`) on repeated parser crashes.
- **Security Rule:** Pass zero raw PDF binary or long-lived signed URLs inside workflow logs; use short-lived in-app deep link `/resume?id={resume_id}`.

---

### WF-06: Autonomous Application Preparation & M11 Approval Workflow

```mermaid
sequenceDiagram
    actor Student
    participant UI as "Next.js (/opportunities & /applications)"
    participant API as "FastAPI + LangGraph (orchestrator.py)"
    participant PG as "PostgreSQL 17 (PostgresSaver + Outbox)"
    participant n8n as "n8n Cloud Pro (WF-06)"
    participant PW as "Playwright Worker (playwright_runner.py)"

    Student->>UI: Clicks "Run Autonomous Agent"
    UI->>API: POST /api/v1/agents/runs
    API->>PG: m01..m07 (Eligibility, Tailor, Form Fill, PNG)
    API->>PG: LangGraph interrupt() + approval_requests('pending') + Outbox
    PG-->>n8n: Webhook: application.approval.requested (HMAC Signed)
    n8n-->>n8n: Check consent & render summary + Screenshot expiry warning
    n8n->>Student: Email / Opt-in WhatsApp: "Ready to Review (Expires 48h)"
    Note over n8n,PW: SAFETY BOUNDARY: n8n NEVER calls /execute-approved itself!
    Student->>UI: Logs in -> Reviews PNG & filled fields -> Clicks Approve
    UI->>API: POST /api/v1/agents/approvals/{id}/decision {approved: true}
    API->>PW: Command(resume) -> Execute Approved Submit -> Save confirmation
    API->>PG: application='submitted' + Outbox (application.submitted OR manual_required)
    PG-->>n8n: Webhook: application.submitted / manual_required
    n8n->>Student: Confirmation Email Receipt (or Manual CAPTCHA Link if halted)
```

- **Human Approval Gate (Mandatory):** **Only** the authenticated student in Next.js (`POST /api/v1/agents/approvals/{id}/decision`) transitions `approval_requests.status = 'approved'`. Even if an optional expiring single-use signed URL (`[PROPOSED]`) is added later inside email, clicking it MUST open a confirmation summary page requiring student verification before final POST.
- **CAPTCHA / MFA Failure Path:** If `playwright_runner.py` encounters reCAPTCHA/Turnstile/OTP, it transitions to `requires_manual_completion` -> Outbox emits `application.manual_required` `[PROPOSED]` -> `WF-06` immediately sends urgent email/WhatsApp with the exact `portal_url` so the student finishes manually before deadline.
- **Idempotency Key:** `wf06:approval_notify:{approval_request_id}` & `wf06:submit_receipt:{application_id}`.

---

### WF-07: Deadline & Follow-Up Watchtower
- **Trigger:** Scheduled Cron (`every 6h` for deadlines within `72h`/`24h`; `daily 10:00 IST` for 7-day post-application follow-ups) + `opportunity_monitors` change webhooks.
- **Node Sequence:** `Cron` -> `HTTP (GET /internal/automation/due-deadlines-and-followups [PROPOSED])` -> `Switch (deadline_72h | deadline_24h | unapproved_m11_24h | followup_7d)` -> `Check User Consent & Quiet Hours` -> `Attach .ics Calendar Hold (deadlines)` -> `Send Email / Opt-in WhatsApp` -> `HTTP (Log Notification)`.
- **Idempotency Key:** `wf07:{tier}:{user_id}:{opportunity_id}`. Guarantees exact once-per-tier delivery (`72h`, `24h`).

---

### WF-08: Interview Preparation Assistant
- **Trigger:** Outbox event `interview.scheduled` (student/company update) OR `interview.completed` (`POST /api/v1/interview/sessions/{id}/respond` `[IMPLEMENTED]`).
- **Node Sequence (Scheduled):** `Webhook` -> `Fetch Crustdata Company Info + Role Description + Existing Student Gaps` -> `Gemini Chat (Generate Company Dossier, 5 behavioral & 5 technical prompts)` -> `Google Calendar / .ics Invite` -> `Resend Prep Packet + Direct Link to /interview`.
- **Node Sequence (Completed):** `Webhook` -> `Fetch Session Score & Rubric` -> `Gemini Chat (Bilingual summary + English fluency upgrade tips)` -> `Schedule 48h Follow-Up Practice Reminder` -> `Resend`.
- **Latency Rule:** Live voice/text turns stay on FastAPI (`/interview/sessions/{id}/respond` & `WS /voice/stream`), never in n8n.

---

### WF-09: Weekly AI Career Intelligence Report
- **Trigger:** Weekly Cron (Sundays `18:30 IST`, batched in pages of `100` active students).
- **Node Sequence:** `Cron` -> `HTTP (GET /internal/automation/weekly-career-digest?cursor=... [PROPOSED])` -> `SplitInBatches` -> `Check Opt-In` -> `Gemini Chat (Synthesize weekly progress: apps submitted, ATS score delta, top 3 open opportunities, 1 skill-gap weekend mini-project)` -> `Resend Rich Digest + HTTP In-App Notification` -> `Cursor Pagination Loop`.
- **Cost & Scale Guard:** Pre-compute numerical stats cleanly in SQL inside FastAPI; feed only compact JSON summaries (`< 600` tokens) to Gemini Flash Lite (`gemini-3.1-flash-lite`) inside n8n.

---

### WF-10: Platform Operations & Failure Recovery
- **Trigger:** Native n8n **Error Trigger** node (catches any failed active n8n execution) + `5-min` Health Check Cron (`GET /api/v1/health/ready` `[IMPLEMENTED]`) + Nightly Audit Cron (`/internal/automation/ops-health-audit` `[PROPOSED]`).
- **Node Sequence:** `Error Trigger / Probe` -> `Classify Failure (429 Rate Limit | 5xx Downstream | DB/Redis Down | Worker [ml] Missing | Auth/Schema Error)` ->
  - **Safe Idempotent Outbox Event Failed?** -> Requeue via `POST /internal/automation/outbox/{id}/retry` `[PROPOSED]` (up to `max_retries=3`).
  - **Persistent Failure / Un-embedded Opps / Worker Cron Crash / Quota Spike?** -> Create incident entry + alert Engineering Slack/Discord/Ops Email + update status metrics.
- **No-Loop Guard:** `WF-10` itself uses a minimal fallback notification node with `Error Workflow = None` so `WF-10` can never trigger an infinite error cascade against itself.
