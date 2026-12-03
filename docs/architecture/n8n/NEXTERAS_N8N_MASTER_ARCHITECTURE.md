# NexteRaS (Opportunity OS) — Master n8n Automation Architecture

**Document Status:** Architecture Research & Planning Proposal *(No Source Code, Schema, or n8n Modifications Made)*  
**Audited Repository Baseline:** Branch `fix/runtime-e2e-verification` (built cleanly over `feat/ws8-autonomous-agents` / `4344f84` and `develop` @ `d7ccac9`)  
**Central Architectural Thesis:** **n8n Cloud Pro is the event-driven automation, multi-channel notification, third-party integration, and scheduled orchestration glue of NexteRaS — never a replacement for FastAPI business logic, Supabase PostgreSQL RLS/auth, PyTorch/Sentence-Transformers ML services, LangGraph stateful reasoning, or Redis/ARQ high-throughput Python workers.**

---

## 1. Answering the Core Product & Architecture Question

> *"If NexteRaS were to use n8n Cloud Pro to its fullest meaningful potential, what should we automate, what should trigger each automation, which systems and agents should participate, and how will those automations improve the student's entire career journey?"*

NexteRaS is designed around a continuous 9-stage student employability loop:

```text
DISCOVER → UNDERSTAND → MATCH → PREPARE → APPROVE → APPLY → VERIFY → MONITOR → IMPROVE
```

Inspection of the live NexteRaS codebase reveals a critical engineering reality: NexteRaS already possesses strong internal execution engines — **83 FastAPI HTTP operations + 1 WebSocket endpoint**, **33 PostgreSQL tables** (including LangGraph checkpoint tables and `pgvector`), a **9-node LangGraph orchestrator (`orchestrator.py`)**, **Chromium Playwright HITL automation (`playwright_runner.py`)**, **fine-tuned ML models (`minilm-nexteras-v1`, NLI verifier, 10-rule eligibility engine)**, **Gemini REST/Live clients**, and **Olostep/Crustdata HTTP clients** — **but almost zero external user communication, lifecycle triggers, or cross-channel orchestration exist outside in-app HTTP polling.**

Specifically:
- Database `public.notifications` is write-only in-app (`GET /api/v1/notifications`) with **0 emails, 0 WhatsApp messages, 0 calendar invites, and 0 daily/weekly career digests**.
- Signup & sign-in emails rely solely on Supabase Auth's generic mailer (`noreply@mail.app.supabase.io`), sending bare confirmation links with **no onboarding nudges, no personalized Career Passport welcome sequence, and no post-login activation**.
- High-value stateful actions — such as LangGraph pausing at `M11` (`approval_requests(status='pending')`), approaching opportunity deadlines (`check_opportunity_deadlines`), interview sessions finishing (`interview.py`), or ARQ embedding backfills failing (`EmbeddingSubsystemUnavailableError` in slim Python runtimes) — remain invisible unless a student happens to refresh the dashboard.

Integrating **n8n Cloud Pro** cleanly solves this **"last-mile event orchestration, external integration, and lifecycle intelligence gap"** across every stage of the student journey without bloating Python services or duplicating LangGraph's stateful graph engine.

---

## 2. Repository Baseline Audit Across Relevant NexteRaS Capabilities

Every item below reflects verified inspection of the current repository (`apps/`, `ml/`, `packages/`, `supabase/`, `docs/`).

| Product Capability | 1. Existing Implementation | 2. Current Code Location | 3. Existing API / Event | 4. Current Status | 5. Missing Implementation | 6. Does n8n Add Meaningful Value? |
|---|---|---|---|---|---|---|
| **Auth & Onboarding Emails** | Supabase SSR Auth, PKCE callback, profile auto-provision (`ensure_for_user`), 5-step onboarding wizard | [middleware.ts](file:///d:/ai%20career%20intelligence%20autonomous%20system/apps/web/src/middleware.ts), [route.ts](file:///d:/ai%20career%20intelligence%20autonomous%20system/apps/web/src/app/auth/callback/route.ts), [onboarding/page.tsx](file:///d:/ai%20career%20intelligence%20autonomous%20system/apps/web/src/app/onboarding/page.tsx) | `GET/PUT /api/v1/users/me`, Supabase `handle_new_user()` trigger | **Implemented (Auth/UI)**; generic Supabase mail only | Custom welcome email, `{{ .Token }}` OTP template, personalized post-login/first-onboarding sequence, inactivity nudges, custom SMTP | **YES — Very High (P0).** Owns welcome sequence, incomplete onboarding nudges, and custom email formatting via Resend/SMTP. |
| **Career Passport & Profile Completeness** | PG17 `career_passports`, `student_profiles`, `education`, `skills` tables + Passport CRUD | [career_passports.py](file:///d:/ai%20career%20intelligence%20autonomous%20system/apps/api/app/services/career_passports.py), [career-passport/page.tsx](file:///d:/ai%20career%20intelligence%20autonomous%20system/apps/web/src/app/career-passport/page.tsx) | `GET /api/v1/career-passport`, `POST/DELETE /career-passport/items`, `GET/POST/DELETE /users/me/education` | **Implemented (Core)**; `public.education` UI missing (`0` DB rows) | Completeness scorer event, resume-to-passport diff approval loop, periodic skill freshness reminders | **YES — High (P1).** Triggers completion reminders, AI bio polish prompts, and matching refresh when Passport updates. |
| **Opportunity Discovery (Olostep + Crustdata)** | `OlostepClient` (`search/scrape/crawl/maps/monitors`), `CrustdataClient` (`2025-11-01` enrich + 24h DB cache), `IntelligenceService` | [olostep.py](file:///d:/ai%20career%20intelligence%20autonomous%20system/apps/api/app/integrations/olostep.py), [crustdata.py](file:///d:/ai%20career%20intelligence%20autonomous%20system/apps/api/app/integrations/crustdata.py), [intelligence.py](file:///d:/ai%20career%20intelligence%20autonomous%20system/apps/api/app/services/intelligence.py) | `POST /api/v1/research/discover`, `POST /api/v1/companies/enrich`, `GET/POST/DELETE /api/v1/watchtower/monitors`, ARQ `refresh_live_opportunities_and_monitors` | **Implemented & Live**; `6` older rows had aggregator listicle noise; Crustdata `/job/search` returned `0` live hits | RSS/board connectors (Unstop/AICTE/fellowships/hackathons), multi-job listicle filter + deep link scrape, external webhook ingestion | **YES — High (P0/P1).** Ideal scheduler & multi-source aggregator (RSS, university feeds, Notion/Airtable campus feeds, Olostep webhooks) pushing normalized payloads into FastAPI. |
| **Opportunity Verification & Expiry** | Heuristic domain host extraction + deterministic eligibility columns + `is_active` boolean | [intelligence.py](file:///d:/ai%20career%20intelligence%20autonomous%20system/apps/api/app/services/intelligence.py), [opportunities.py](file:///d:/ai%20career%20intelligence%20autonomous%20system/apps/api/app/services/opportunities.py) | Internal DB queries & Watchtower table | **Partial** (no URL liveness sweep or fraud scoring pipeline) | Scheduled HTTP URL health checks (`HEAD/GET`), expired listing deactivation, Crustdata verification cross-check + uncertainty flagging | **YES — High (P1).** Periodic link-check workflows + Crustdata cross-check calling FastAPI verify/deactivate endpoints. |
| **Semantic Matching, Eligibility & ML** | Fine-tuned `minilm-nexteras-v1`, 10-rule eligibility engine, DeBERTa NLI, heuristic 6-weight ranker, gated GBDT | [eligibility.py](file:///d:/ai%20career%20intelligence%20autonomous%20system/apps/api/app/services/eligibility.py), [ml/src/](file:///d:/ai%20career%20intelligence%20autonomous%20system/ml/src/ranking/baseline_ranker.py) | `POST /api/v1/opportunities/discover`, `POST /api/v1/eligibility/evaluate`, `/api/v1/ml/*` | **Implemented (`ml/.venv`) / Degraded (`api/.venv`)**: slim API venv lacks `sentence-transformers`; `student_embeddings` = `0`; GBDT `<500` events | Automated match fan-out after new ingestion (`opportunity.verified` -> score students -> alert top matches) | **MEDIUM (Orchestration only).** n8n **never runs ML**; it triggers FastAPI matching APIs on new postings and formats/delivers alerts. |
| **Resume Intelligence & Storage** | Multipart upload, PDF/DOCX extraction, Supabase Storage client, NLI-grounded `/tailor`, ATS `/pdf` | [resumes.py](file:///d:/ai%20career%20intelligence%20autonomous%20system/apps/api/app/services/resumes.py), [supabase_storage.py](file:///d:/ai%20career%20intelligence%20autonomous%20system/apps/api/app/integrations/supabase_storage.py) | `POST /api/v1/resumes/upload`, `/analyze`, `/tailor`, `/pdf`, `/versions`, `/download-url`; ARQ `process_uploaded_resume` | **Implemented & Live** (hosted Supabase bucket cutover pending) | Post-parse notification ("Resume parsed — 3 new skills extracted"), Passport sync prompt, parsing failure escalation | **YES — Medium-High (P1).** Coordinates notifications, reminders for stale resumes, and Passport sync approvals after FastAPI/ARQ finishes parsing. |
| **Autonomous LangGraph Agents & M11 HITL** | 9-node compiled `StateGraph` + PG17 checkpointer (`_SyncPostgresAsyncAdapter`), M11 `interrupt()`, SSE stream, Live Control Center | [orchestrator.py](file:///d:/ai%20career%20intelligence%20autonomous%20system/apps/api/app/agents/orchestrator.py), [contracts.py](file:///d:/ai%20career%20intelligence%20autonomous%20system/apps/api/app/agents/contracts.py), [approvals.py](file:///d:/ai%20career%20intelligence%20autonomous%20system/apps/api/app/services/approvals.py) | `POST /api/v1/agents/runs`, `POST /agents/approvals/{id}/decision`, `GET /agents/sessions/{id}/stream` | **Implemented & Live** (13 events, 66 checkpoints verified) | Out-of-band Email/WhatsApp push when an agent pauses at `M11` waiting for approval + expiring review deep link | **NO (Execution) / YES (Notifications & Triggers).** LangGraph stays on FastAPI; n8n delivers urgent M11 approval pings and dispatches scheduled/triggered runs. |
| **Playwright Portal Automation** | Headless Chromium form filler, pre-submit PNG capture, CAPTCHA/OTP detector, `403` guard | [playwright_runner.py](file:///d:/ai%20career%20intelligence%20autonomous%20system/apps/api/app/automation/playwright_runner.py), [automation.py](file:///d:/ai%20career%20intelligence%20autonomous%20system/apps/api/app/api/v1/automation.py) | `POST /applications/{id}/prepare-automation`, `POST /applications/{id}/execute-approved`, `GET /browser-logs/{id}/screenshot` | **Implemented (Sandbox/Standard Forms)** | Manual completion alert (`requires_manual_completion` when CAPTCHA hits), submission receipt email, failure recovery | **NO (Browser run) / YES (Alerts/Follow-up).** FastAPI owns Chromium execution; n8n alerts students immediately on CAPTCHA halts or submission receipts. |
| **Voice AI & Mock Interviews** | `WS /api/v1/voice/stream`, Gemini Live relay, `POST /api/v1/ai/chat`, rubric-scored `/interview/sessions` | [voice.py](file:///d:/ai%20career%20intelligence%20autonomous%20system/apps/api/app/api/v1/voice.py), [voice_sessions.py](file:///d:/ai%20career%20intelligence%20autonomous%20system/apps/api/app/services/voice_sessions.py), [interview.py](file:///d:/ai%20career%20intelligence%20autonomous%20system/apps/api/app/services/interview.py) | `POST /ai/chat`, `POST /voice/tickets`, `WS /voice/stream`, `POST /interview/sessions/{id}/respond` | **Implemented & Live** (uses `gemini-3.1-flash-lite` fallback; `voice_sessions` table has `0` rows) | Calendar booking for mock prep, post-interview AI scorecard emails, English progression digests, conversation action follow-ups | **NO (Real-time audio) / YES (Post-session).** Never proxy live audio through n8n; trigger summaries, calendar invites, and study plans after session end. |
| **Notifications & Watchtower** | `public.notifications`, `public.opportunity_monitors` (`0` rows), ARQ `check_opportunity_deadlines` (72h window) | [embeddings.py](file:///d:/ai%20career%20intelligence%20autonomous%20system/apps/api/app/tasks/embeddings.py), [notifications.py](file:///d:/ai%20career%20intelligence%20autonomous%20system/apps/api/app/services/notifications.py) | `GET /api/v1/notifications`, `PATCH /notifications/{id}/read` | **In-App Only (Partial)** | **Zero** Email/WhatsApp/Push/Calendar delivery, **no** consent/quiet-hours/unsubscribe checks (`user_preferences` has `0` rows) | **YES — Transformative (P0/P1).** Core strength of n8n Cloud Pro. |
| **Company & University Portals** | Role RBAC endpoints (`20261127000004`), candidate/applicant views, university verification API | [portals.py](file:///d:/ai%20career%20intelligence%20autonomous%20system/apps/api/app/api/v1/portals.py) | `/api/v1/company/*`, `/api/v1/university/*`, `analytics/overview` | **Implemented** *(RBAC weakness: self-selectable role via `PUT /users/me`)* | Placement cell batch digests, recruiter applicant alert emails, university verification confirmation emails, domain verification gating | **YES — High (P2/P3).** Institutional digests, placement alerts, and campus drive notifications. |
| **Observability & Platform Ops** | Optional `sentry-sdk` + `posthog` (`observability.py`), ARQ worker heartbeat, health endpoints | [observability.py](file:///d:/ai%20career%20intelligence%20autonomous%20system/apps/api/app/core/observability.py), [worker.py](file:///d:/ai%20career%20intelligence%20autonomous%20system/apps/api/app/tasks/worker.py) | `GET /api/v1/health`, `/health/ready`, `POST /jobs`, `POST /analytics/events` | **Dormant (`SENTRY_DSN` & `POSTHOG_API_KEY` empty)**; ARQ cron backfill failing locally without `[ml]` | Incident notifications, DLQ/outbox retry monitoring, API quota alerts (Gemini `429`, Olostep/Crustdata credits), admin weekly reports | **YES — High (P1/P2).** Error Trigger workflows, health probes, Slack/Email incident alerts, and stale-job recovery triggers. |

---

## 3. Master Architectural Responsibility Boundaries

No automation belongs in n8n if FastAPI, LangGraph, ML, or ARQ can execute it faster, safer, or with transactional consistency. The system follows an **8-layer separation of concerns**:

| Architectural Layer | Must Strictly Own | Must NEVER Own |
|---|---|---|
| **1. Next.js 15 Frontend (`apps/web`)** | App Router UI, Supabase SSR session cookies, React Query state cache, Spline/Three.js scenes, WebAudio mic capture, approval confirmation UX, preference/consent UI toggles. | Direct database mutations bypassing FastAPI, API secrets, email templates, scraping, or background polling timers. |
| **2. FastAPI Backend (`apps/api`)** | Authentication (`SupabaseJWTVerifier`), RBAC & ownership guards, RFC 7807 validation, DB transactions, **transactional outbox emission (`[PROPOSED]`)**, scoped service endpoints for n8n, approval state locks (`403` guard). | Sending rich marketing/lifecycle email drips, multi-channel WhatsApp/Calendar retries, or manual no-code external feed glue. |
| **3. Supabase Auth & PostgreSQL 17** | Identity (`auth.users`), JWT issuance, RLS policies, system of record (`33` tables), `pgvector` HNSW indexes, LangGraph checkpoint persistence (`checkpoints*`), Storage buckets (`resumes`). | Calling external LLMs directly from SQL triggers or hosting complex multi-step business orchestration in Postgres functions. |
| **4. ML Intelligence Services (`ml/src`, `app/ml`)** | `minilm-nexteras-v1` 384-d embeddings, `EligibilityEngine` 10-rule filtering, NLI entailment verification, ATS parsing/extraction, `BaselineOpportunityRanker`, gated GBDT ranker. | Any HTTP webhook orchestration, scheduling, or user notifications (and **zero ML dependencies should ever be assumed inside n8n Cloud Code nodes**). |
| **5. LangGraph Orchestrator (`app/agents/orchestrator.py`)** | Stateful cyclic AI agent reasoning (`m01..m09`), `PostgresSaver` checkpointing, M11 `interrupt()` & `Command(resume=...)`, SSE telemetry streaming, multi-agent tool routing. | Multi-day waiting timers, recurring daily digests, bulk fan-out messaging, or CRM/Calendar integrations. |
| **6. Redis + ARQ Workers (`app/tasks/`)** | High-volume Python-native compute: batch 384-d embedding generation/backfill (`[ml]` image), PDF/DOCX extraction (`pymupdf`/`python-docx`), Playwright headless Chromium jobs, local fast rate limiting & WS tickets. | Complex human notification trees, external third-party SaaS fan-out (Calendar, WhatsApp, Resend, Sheets/Notion), or business retry dashboards. |
| **7. External AI / Data Providers & Playwright** | **Gemini REST/Live:** low-latency LLM reasoning, rubric scoring, native Indic audio streaming. **Olostep/Crustdata:** external web search/crawl/company enrichment. **Playwright:** isolated Chromium execution post-M11 approval. | Unvalidated direct writes into DB without FastAPI Pydantic schema sanitization or bypassing M11 HITL/CAPTCHA boundaries. |
| **8. n8n Cloud Pro (Automation & Integration Plane)** | **Event-driven lifecycle workflows**, multi-channel delivery (Email/Resend/SMTP, WhatsApp Business Cloud, Google Calendar), scheduled external feed aggregation & URL health sweeps, onboarding/inactivity drips, **out-of-band M11 HITL approval nudges**, operational health/quota monitoring, and DLQ recovery alerts. | Primary authentication (`Supabase` + `FastAPI`), direct unrestricted SQL writes (`service_role`), real-time sub-second voice audio (`WS /voice/stream`), ML inference/vectors, Playwright execution itself, or long-running CPU loops. |

### Master Automation & Responsibility Boundary Diagram

```mermaid
flowchart TB
    subgraph Client["Presentation Layer (Next.js 15 + React Query + WebAudio)"]
        WebUI["Student / Company / University Portals"]
        VoiceUI["VoiceDrawer (Gemini Live / AI Chat)"]
    end

    subgraph CoreAPI["System Brain & Authority Layer (FastAPI + PyJWT + LangGraph)"]
        Gateway["FastAPI Gateway (83 HTTP Ops + WS /voice/stream)"]
        LangGraph["LangGraph Orchestrator (m01..m09 + PostgresSaver + M11 Interrupt)"]
        MLEngine["ML Subsystem (384-d MiniLM, Eligibility, NLI, Extractor, Ranker)"]
        OutboxDispatch["Outbox Event Dispatcher ([PROPOSED]: HMAC-SHA256)"]
    end

    subgraph DataPlane["System of Record & Queue Plane"]
        PG[("PostgreSQL 17 + pgvector (33 Tables + RLS + Outbox Table)")]
        Storage[("Supabase Storage (resumes bucket)")]
        Redis["Redis 7 + ARQ Workers (Embeddings, PDF/DOCX, Chromium Playwright)"]
    end

    subgraph AutomationPlane["n8n Cloud Pro (Event Orchestration, Comms & External Automation)"]
        n8nHooks["Authenticated Webhook Receivers (HMAC + Timestamp Verify)"]
        n8nSched["Cron Schedulers (Discovery, Deadlines, Digests, Link Checks)"]
        n8nErr["Error Trigger & Platform Ops Recovery"]
        n8nAI["Gemini Content / Summary Formatter Node"]
    end

    subgraph ExternalChannels["External SaaS & Student Channels"]
        Email["Resend / Custom SMTP (Transactional & Digests)"]
        WA["WhatsApp Business Cloud (Opt-In Alerts)"]
        GCal["Google Calendar (Deadlines & Mock Interviews)"]
        Intel["Olostep Web / Crustdata / RSS Boards"]
        Obs["Sentry / PostHog"]
    end

    WebUI -->|"Bearer JWT"| Gateway
    VoiceUI -->|"WS Ticket (30s Redis) / REST"| Gateway
    Gateway --> LangGraph
    Gateway --> MLEngine
    Gateway --> PG
    Gateway --> Storage
    Gateway --> Redis
    Redis -->|"CPU/Browser Work"| PG
    PG -->|"Commit Transaction + Outbox Row"| OutboxDispatch

    OutboxDispatch -->|"Signed Webhook POST (Immediate 200 OK)"| n8nHooks
    n8nHooks --> n8nAI
    n8nSched -->|"Scoped Service JWT"| Gateway
    n8nHooks -->|"Scoped Service JWT (Never Raw DB Admin)"| Gateway
    Gateway -->|"Optional Async Enqueue / LangGraph Trigger"| LangGraph

    n8nAI --> Email
    n8nAI --> WA
    n8nHooks --> GCal
    n8nSched --> Intel
    n8nErr --> Obs
    n8nErr -->|"Retry Safe Actions / Page Admins"| Gateway
```

---

## 4. Interaction Patterns Between n8n, FastAPI, LangGraph, and ARQ

### Pattern A: Transactional Outbox -> n8n Notification Only (Low Latency, Zero Loopback Risk)
- **Use for:** Welcome email (`user.first_login`), submission confirmation (`application.submitted`), interview graded (`interview.completed`), CAPTCHA manual-action required (`application.manual_required`).
- **Flow:** FastAPI commits state change + outbox row -> Dispatcher sends HMAC-signed POST to n8n webhook -> n8n responds `200 OK` immediately -> n8n checks student consent/preferences -> formats personalized content via Gemini -> sends via Resend/WhatsApp -> calls `POST /api/v1/internal/webhooks/delivery-status` (`[PROPOSED]`).

### Pattern B: n8n Scheduled Orchestration -> FastAPI Domain API -> ARQ Worker Fan-Out
- **Use for:** Recurring opportunity discovery (`WF-03`), expired listing pruning, URL link validation, deadline digest triggers (`WF-07`).
- **Flow:** n8n Cron fires -> fetches external RSS/boards/Olostep webhooks -> pushes batch JSON to `POST /api/v1/internal/opportunities/ingest` (`[PROPOSED]`) -> FastAPI deduplicates, validates schemas, saves to PG17, and enqueues ARQ `embed_opportunity` & batch `compute_student_matches` -> FastAPI emits `opportunity.matched` outbox events for top eligible students -> n8n delivers personalized alerts obeying quiet hours.

### Pattern C: n8n Triggering Stateful LangGraph Execution (`M01..M09`)
- **When justified:** ONLY when multi-step stateful reasoning + Career Passport grounding + NLI resume tailoring + Playwright preparation is needed asynchronously (e.g., student explicitly opted into *"Auto-Prepare Top Matches >= 90%"*, or confirmed an interactive prompt from WhatsApp/Email to prepare an application).
- **Flow:** n8n calls `POST /api/v1/agents/runs` (`already implemented`) on behalf of user with scoped service-to-user assertion -> LangGraph runs `m01..m07` in FastAPI -> halts at `m08_human_approval_gate` (`approval_requests` row created) -> Outbox emits `application.approval.requested` -> n8n sends rich approval summary with screenshot expiry notice & in-app deep link (`/applications?approvalId=...`).
- **Strict Safety Rule:** Final approval (`POST /api/v1/agents/approvals/{id}/decision`) **must happen via authenticated Next.js session or short-lived cryptographically signed single-use verification token**, NEVER autonomously from an unverified n8n AI step.

### Pattern D: Real-Time Paths That Must NEVER Enter n8n
1. **Multilingual Voice Audio (`WS /api/v1/voice/stream` & `/ai/chat`):** Sub-second 16kHz PCM streaming and function calling remain directly inside FastAPI + Gemini Live. n8n only receives post-session summary events (`voice_session.completed`, `[PROPOSED]`).
2. **Vector Embedding Generation (`384`-d MiniLM):** PyTorch inference requires ~700–1200 MB RAM (`max_loaded_models=1`); stays exclusively in ARQ worker (`Dockerfile.worker`) or dedicated ML container.
3. **Headless Chromium Form Filling (`playwright_runner.py`):** Runs strictly inside FastAPI/ARQ worker sandbox holding DB session + local/Storage screenshot capture.

---

## 5. End-to-End Student Journey Automation Map

```mermaid
flowchart LR
    S1["1. Register & Verify\n(Supabase Auth + /auth/callback)"] -->|"WF-01: Welcome Drip\n(Idempotent Once)"| S2["2. Onboarding & Passport\n(5-Step Wizard + Education)"]
    S2 -->|"WF-02: Completeness Check\n& Missing Field Nudge"| S3["3. Resume Upload & Tailor\n(PDF/DOCX + NLI Grounding)"]
    S3 -->|"WF-05: Parse Receipt &\nPassport Sync Suggestion"| S4["4. Opportunity Discovery\n(Olostep + Crustdata + Feeds)"]
    S4 -->|"WF-03/04: Verify, Embed &\nHigh-Match Digest (WF-04)"| S5["5. Agent Application Prep\n(LangGraph m01..m07 + PNG)"]
    S5 -->|"WF-06: M11 Approval Alert\n(Email / In-App / Opt-in WA)"| S6["6. Human Authorizes Submit\n(/applications One-Click Gate)"]
    S6 -->|"WF-06: Playwright Receipt &\nStatus Sync"| S7["7. Interview & Watchtower\n(Deadline Alerts & Prep Plans)"]
    S7 -->|"WF-07/08: GCal + Rubric Plan"| S8["8. Weekly Career Coach\n(WF-09 Readiness Report)"]
    S8 -.->|"Improves Skills & Targets"| S2
```
