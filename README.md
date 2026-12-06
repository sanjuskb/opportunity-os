<div align="center">

# NexteRaS (`opportunity-os`)

### *The Upcoming Era.* — Multilingual Voice-First AI Career Intelligence & Autonomous Employability OS

[![License: Apache-2.0](https://img.shields.io/badge/License-Apache_2.0-blue.svg)](LICENSE)
[![Next.js](https://img.shields.io/badge/Next.js-15.5.29-black?logo=nextdotjs)](apps/web/package.json)
[![React](https://img.shields.io/badge/React-19.0.9-149ECA?logo=react)](apps/web/package.json)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115%2B-009688?logo=fastapi)](apps/api/pyproject.toml)
[![Python](https://img.shields.io/badge/Python-3.13-3776AB?logo=python)](.python-version)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-17_%2B_pgvector-4169E1?logo=postgresql)](supabase/config.toml)
[![LangGraph](https://img.shields.io/badge/LangGraph-M01--M14_Orchestrator-6366F1)](apps/api/app/agents/orchestrator.py)
[![n8n](https://img.shields.io/badge/n8n-15_Signed_Workflows-EA4B71)](infra/n8n/workflows)
[![ML Engine](https://img.shields.io/badge/ML-all--MiniLM--L6--v2_384d-FF6F00)](ml/model_configs/ml_registry.yaml)

**Built by Team SyNtRax** (`Sanju`, `Sanjeeth S`, `Ramaraju R`, `Nikhil N`)  
Production Web: `https://nexteras.terrafluxapp.xyz` · Production API: `https://api.nexteras.terrafluxapp.xyz`

[Architecture](#2-end-to-end-system-architecture) • [Core Flows](#3-end-to-end-rendered-workflows--sequence-diagrams) • [Database & pgvector](#9-database-schema--16-supabase-migrations) • [Backend API](#7-backend-api-116-http-paths--1-websocket) • [ML Engineering](#10-ml-engineering--verified-evaluation-benchmarks) • [Quickstart](#13-local-development--quickstart)

</div>

---

## Table of Contents

- [1. Executive Vision & Problem Solved](#1-executive-vision--problem-solved)
- [2. End-to-End System Architecture](#2-end-to-end-system-architecture)
- [3. End-to-End Rendered Workflows & Sequence Diagrams](#3-end-to-end-rendered-workflows--sequence-diagrams)
  - [3.1 Authentication, DB-Backed Onboarding & 4-Role Routing](#31-authentication-db-backed-onboarding--4-role-routing)
  - [3.2 Opportunity Discovery, Ranking & 4-Layer Fail-Closed Olostep Control](#32-opportunity-discovery-ranking--4-layer-fail-closed-olostep-control)
  - [3.3 LangGraph M01–M14 Agent Graph & M11 Human Approval Gate](#33-langgraph-m01m14-agent-graph--m11-human-approval-gate)
  - [3.4 Multilingual Voice AI Live Audio Pipeline (9 Languages + Hinglish)](#34-multilingual-voice-ai-live-audio-pipeline-9-languages--hinglish)
  - [3.5 Transactional Outbox, Signed n8n Event Mesh & DPDP Compliance](#35-transactional-outbox-signed-n8n-event-mesh--dpdp-compliance)
  - [3.6 PostgreSQL 17 & pgvector Entity-Relationship Architecture](#36-postgresql-17--pgvector-entity-relationship-architecture)
- [4. Monorepo & Repository Structure](#4-monorepo--repository-structure)
- [5. Complete Technology Stack & Package Inventory](#5-complete-technology-stack--package-inventory)
- [6. Frontend Architecture (`apps/web` & `packages/*`)](#6-frontend-architecture-appsweb--packages)
- [7. Backend API (`116` HTTP Paths + `1` WebSocket)](#7-backend-api-116-http-paths--1-websocket)
- [8. Background Worker, Crons & n8n Workflows](#8-background-worker-crons--n8n-workflows)
- [9. Database Schema & `16` Supabase Migrations](#9-database-schema--16-supabase-migrations)
- [10. ML Engineering & Verified Evaluation Benchmarks](#10-ml-engineering--verified-evaluation-benchmarks)
- [11. Security, Fail-Closed Credit Protection & Observability](#11-security-fail-closed-credit-protection--observability)
- [12. Infrastructure, Docker Containers & CI/CD](#12-infrastructure-docker-containers--cicd)
- [13. Local Development & Quickstart](#13-local-development--quickstart)
- [14. Automated Test Suites & Verification Matrix](#14-automated-test-suites--verification-matrix)
- [15. Documentation Index, Team Ownership & License](#15-documentation-index-team-ownership--license)

---

## 1. Executive Vision & Problem Solved

**NexteRaS** (*The Upcoming Era*) is a production-hardened, voice-first AI career intelligence and autonomous employability operating system engineered for Indian undergraduate and postgraduate students seeking internships, full-time roles, fellowships, hackathons, scholarships, and government schemes.

Unlike static job aggregators or ungrounded LLM wrappers, NexteRaS enforces **end-to-end deterministic verification, strict Role-Based Access Control (RBAC), Environment A/B execution isolation, and human-in-the-loop (M11) governance**:

| Pillar | Architectural Guarantee |
| :--- | :--- |
| **Multilingual Voice-First UX** | Understands **9 Indian languages** (`en`, `hi`, `te`, `ta`, `kn`, `ml`, `bn`, `mr`, `gu`) plus `hinglish` code-switching over bidirectional Gemini Live WebSockets proxied via 30s single-use Redis `GETDEL` tickets (API keys never touch the browser). |
| **Fail-Closed Live Web Intelligence** | **Olostep v1** search/scrape/monitor calls are **OFF by default** and protected by a **4-layer fail-closed gate** (`admin` DB profile + `OLOSTEP_ALLOWED` + PostgreSQL `platform_runtime_settings` + single-run DB/Redis lock with automatic reset to `OFF`). Scheduled `:10` crons skip with `0` provider calls while OFF. |
| **Independent Firmographics & Cached Catalog** | **Crustdata v2025-11-01** company enrichment (24h PostgreSQL cache + `sync_crustdata_company`), `384`-dim **pgvector HNSW** semantic search, and cached Environment A opportunity browsing operate continuously with zero Olostep dependency. |
| **Deterministic Eligibility & Grounded Resumes** | Separates hard programmatic eligibility gates (CGPA, degree, branch, active backlogs, batch year, deadline) from calibrated weighted ranking (`0.35 / 0.25 / 0.15 / 0.10 / 0.10 / 0.05`) and exports PDF (`fpdf2`) / DOCX (`python-docx`) resumes grounded to the student's Career Passport. |
| **LangGraph M11 Approval Firewall** | **11-node LangGraph `StateGraph`** backed by PostgreSQL `PostgresSaver` checkpoints pauses inside `m08_human_approval_gate` (`interrupt()`) prior to any submission; Playwright browser automation is strictly sandbox-locked to fictional **Environment B** partners and halts on any CAPTCHA/MFA. |
| **4-Role Ecosystem Governance** | Dedicated DB-enforced workflows across **Students**, **Verified Companies** (`NOT_SUBMITTED` to `VERIFIED` document audit), **Universities** (`bvrit.ac.in` campus affiliation & consent-scoped analytics), and **Platform Administrators**. |
| **DPDP-Compliant Signed n8n Event Mesh** | Transactional PostgreSQL outbox + ARQ dispatcher delivers HMAC-SHA256 replay-guarded webhooks across **15 n8n workflows** enforcing quiet hours (`22:00–07:00 IST`), anti-spam caps, RFC 8058 one-click unsubscribe, and `403` blocks on unattended external submissions. |

---

## 2. End-to-End System Architecture

```mermaid
flowchart TB
    subgraph Clients["Client Layer - Vercel (nexteras.terrafluxapp.xyz)"]
        UI["Next.js 15.5.29 + React 19 UI (36 Pages / 9 Languages)"]
        ThreeD["Three.js / R3F EcosystemCampus + Lazy Spline Robot"]
        Audio["Web Audio API PCM16 Capture / PCM24 Playback"]
    end

    subgraph Edge["FastAPI Gateway - Railway nexteras-api (116 HTTP Paths + 1 WS)"]
        API["FastAPI + SecurityHeadersMiddleware + RFC 7807 Errors"]
        JWT["SupabaseJWTVerifier (JWKS ES256/RS256 + HS256)"]
        RL["Redis + In-Memory Sliding Rate Limiter"]
        VRelay["GeminiLiveRelay + VoiceTicketStore (30s GETDEL)"]
    end

    subgraph WorkerPlane["Background Worker - Railway nexteras-worker (ARQ)"]
        ARQ["WorkerSettings: 10 Tasks & 6 Cron Jobs"]
        Ctrl["OlostepControlService (4-Layer Fail-Closed Coordinator)"]
        PW["Playwright Runner (Env B Sandbox Only + Captcha Halt)"]
    end

    subgraph CoreAI["Orchestration & Local ML Engine"]
        LG["LangGraph 11-Node StateGraph (PostgresSaver + M11 Interrupt)"]
        Gem["Google Gemini REST (gemini-3-flash-preview + Fallback Chain)"]
        ML["CPU PyTorch ML (all-MiniLM-L6-v2 384d + Rule Ranker + NLI)"]
    end

    subgraph DataPlane["Hosted Data & State Plane"]
        PG[("Supabase PostgreSQL 17 (46 Public Tables + pgvector HNSW)")]
        Buckets[("Supabase Storage (resumes + company-documents, 5MB RLS)")]
        Redis[("Railway Redis (ARQ Queue + Locks + Voice Tickets + Rate Limits)")]
    end

    subgraph ExternalProviders["External Providers & Automation"]
        Olo["Olostep REST v1 (Admin One-Shot Only - OFF by Default)"]
        Crust["Crustdata REST 2025-11-01 (Independent 24h DB Cache)"]
        N8N["n8n Cloud / Self-Hosted (15 HMAC Workflows + Resend Email)"]
        Obs["Sentry & PostHog (Strict PII & Secret Scrubbing)"]
    end

    UI -->|"REST + SSE + Cookies"| API
    ThreeD --> UI
    Audio <-->|"WSS /api/v1/voice/stream?ticket=..."| VRelay
    API --> JWT
    API --> RL
    API --> LG
    API --> ML
    API --> Ctrl
    API <--> PG
    API <--> Buckets
    API <--> Redis
    VRelay <-->|"Server-Side GEMINI_API_KEY"| Gem
    LG --> Gem
    LG --> ML
    LG --> PW
    LG <--> PG
    Redis <--> ARQ
    ARQ <--> PG
    ARQ --> ML
    ARQ --> Ctrl
    Ctrl -->|"Gated Only When Admin + Flag Armed"| Olo
    API -->|"Independent Enrichment"| Crust
    ARQ -->|"Independent Sync"| Crust
    ARQ -->|"HMAC-SHA256 Signed Outbox"| N8N
    UI -.->|"Scrubbed Errors & Opt-Out Analytics"| Obs
    API -.->|"Scrubbed Events (<500 Suppressed)"| Obs
```

---

## 3. End-to-End Rendered Workflows & Sequence Diagrams

### 3.1 Authentication, DB-Backed Onboarding & 4-Role Routing

```mermaid
flowchart TD
    Visitor(["Visitor"]) --> Entry{"Auth Flow"}
    Entry -->|"Email / Password or OTP"| SupaAuth["Supabase Auth"]
    Entry -->|"PKCE OAuth (Google / GitHub / LinkedIn OIDC)"| Callback["GET /auth/callback (Exchange Code or Defer Recovery)"]
    Entry -->|"Password Recovery"| Reset["/reset-password (Scanner-Safe token_hash + 6-Digit OTP)"]

    SupaAuth --> MW["Next.js SSR Middleware (16 Protected Route Prefixes)"]
    Callback --> MW
    Reset --> MW

    MW -->|"Unauthenticated"| Login["Redirect /login?next=... (Same-Origin Guard)"]
    MW -->|"Authenticated Session"| DBCheck["Query public.profiles(user_role, onboarding_completed)"]

    DBCheck -->|"user_role = admin"| AdminDesk["/admin/verifications & Env A Live Controls"]
    DBCheck -->|"user_role = university"| UnivPortal["/university/dashboard (Consented Cohorts)"]
    DBCheck -->|"user_role = company"| CompGate{"Organization Verification Status"}
    CompGate -->|"NOT_SUBMITTED / PENDING"| CompVerify["/company/verification (Upload Docs to Private Bucket)"]
    CompGate -->|"VERIFIED by Admin"| CompDash["/company/dashboard, /create, /candidates, /applicants"]
    DBCheck -->|"user_role = student & requested company"| CompVerify
    DBCheck -->|"user_role = student & onboarding = false"| Onboard["/onboarding (3-Step Profile + Language Setup)"]
    DBCheck -->|"user_role = student & onboarding = true"| StudentHome["/overview -> Opportunities, Passport, Resume, Agents"]
```

### 3.2 Opportunity Discovery, Ranking & 4-Layer Fail-Closed Olostep Control

```mermaid
flowchart LR
    subgraph DefaultOFF["Always-Available Catalog Path (Default Olostep: OFF)"]
        ReqStudent(["Student / User"]) -->|"/opportunities UI & Filters"| PGList["GET /api/v1/opportunities (Real Env A + Sandbox Env B)"]
        ReqStudent -->|"Semantic Match"| VecSearch["POST /api/v1/opportunities/discover (all-MiniLM-L6-v2 + HNSW)"]
        VecSearch --> Rank["Deterministic Eligibility Gate + 6-Weight Ranker"]
        CronMin10["ARQ Hourly :10 Cron (refresh_live_opportunities_and_monitors)"] -->|"OLOSTEP_CRON_ENABLED=false"| SkipCron["Immediate Exit: status=skipped, provider_calls=0"]
        WatchReq["POST /api/v1/watchtower/monitors"] -->|"OFF / Non-Admin"| LocalMon["Persist Local Monitor (providerSyncStatus=local_only_olostep_off)"]
        EnrichReq["POST /api/v1/companies/enrich"] -->|"24h Cache Miss"| CrustAPI["Crustdata REST (Unaffected by Olostep Gate)"]
    end

    subgraph AdminOneShot["Admin-Only One-Shot Live Web Intelligence (Explicit Activation)"]
        Admin(["Authenticated Admin Profile"]) -->|"1. Confirm Modal on /opportunities"| PostRun["POST /api/v1/research/olostep/run (HTTP 202 + Idempotency Key)"]
        PostRun --> Gate1{"Gate 1: DB profiles.user_role == admin?"}
        Gate1 -->|"No"| R403["HTTP 403 Forbidden"]
        Gate1 -->|"Yes"| Gate2{"Gate 2: OLOSTEP_ALLOWED=true & Redis Ping OK?"}
        Gate2 -->|"No"| R503["Fail Closed (HTTP 403 / 503)"]
        Gate2 -->|"Yes"| Gate3{"Gate 3: Single Active Lock + 60s Cooldown OK?"}
        Gate3 -->|"Busy / Cooldown"| R409["HTTP 409 Conflict / 429 Retry-After"]
        Gate3 -->|"Acquired"| Arm["Set is_enabled=TRUE + Create QUEUED Run + Enqueue ARQ Job"]
        Arm --> WorkerRun["ARQ run_olostep_research_job (Redis NX Lock + 120s Timeout)"]
        WorkerRun -->|"Before Each HTTP Call & Retry"| ClientGate{"OlostepClient._ensure_activated()"}
        ClientGate -->|"Cancelled / OFF / Error"| StopClean["Abort Immediately (0 Extra Provider Calls)"]
        ClientGate -->|"Active"| OloHTTP["Olostep /v1/searches or /scrapes (Max 2 Queries / 12 Results)"]
        OloHTTP --> Persist["Filter Noise -> Deduplicate -> Embed Pending -> PG Persist"]
        Persist --> Cleanup["finally: Reset is_enabled=FALSE + Clear active_run_id + Free Redis Lock"]
    end
```

### 3.3 LangGraph M01–M14 Agent Graph & M11 Human Approval Gate

```mermaid
flowchart TD
    Start(["POST /api/v1/agents/runs"]) --> M01["m01_supervisor_router (Initialize Thread + Goal + SSE)"]
    M01 --> M02["m02_passport_intake (Load Profile, Skills & Career Passport)"]
    M02 --> M03["m03_opportunity_research (DB First; Olostep Only If Admin + Active Flag)"]
    M03 --> M04D["m04_dedup_vector (384-dim pgvector Cosine Retrieval)"]
    M04D --> M04W["m04_company_watchtower (Crustdata Firmographics + Local Monitors)"]
    M04W --> M05["m05_eligibility_skillgap (Hard Eligibility + Skill Gap Extraction)"]

    M05 --> RouteElig{"Any Eligible Candidate Found?"}
    RouteElig -->|"No Candidates"| EndEarly(["End Workflow with Skill-Gap Action Plan"])
    RouteElig -->|"Candidate Selected"| M07C["m07_credential_attestation (Verify Passport Anchors)"]

    M07C --> M06["m06_resume_tailor_nli (Grounded Resume Tailoring + Evidence Check)"]
    M06 --> RouteRes{"NLI Contradiction Detected?"}
    RouteRes -->|"Block Unsafe Claims"| EndBlocked(["End with Verification Report"])
    RouteRes -->|"Verified Grounding"| M07P["m07_playwright_prepare (Check Env A vs Env B Sandbox Isolation)"]

    M07P --> EnvSplit{"Opportunity Environment"}
    EnvSplit -->|"Env A: External Portal"| ManualEnd(["Set requires_manual_completion + Return Official Apply Link"])
    EnvSplit -->|"Env B: Simulation Sandbox"| M08["m08_human_approval_gate -> langgraph.types.interrupt()"]

    M08 -->|"Paused in PostgreSQL PostgresSaver"| HumanDecision{"POST /agents/approvals/{id}/decision"}
    HumanDecision -->|"Rejected"| M09R["m09_post_approval_monitor (status = rejected)"]
    HumanDecision -->|"Approved: Command(resume=...)"| PWRun["Playwright Sandbox Form Fill + Captcha Guard + Pre/Post Screenshots"]
    PWRun --> SBXPost["POST /api/v1/sandbox/submissions (HMAC X-Sandbox-Approval-Token -> NX-SBX-*)"]
    SBXPost --> M09A["m09_post_approval_monitor (Persist Submission + Outbox Event)"]
    M09R --> Finish(["Complete Thread"])
    M09A --> Finish
```

### 3.4 Multilingual Voice AI Live Audio Pipeline (9 Languages + Hinglish)

```mermaid
sequenceDiagram
    autonumber
    participant User as Student Browser (VoiceDrawer / AudioWorklet)
    participant API as FastAPI Gateway (nexteras-api)
    participant Redis as Railway Redis
    participant Gemini as Gemini Live API (v1beta BidiGenerateContent)
    participant Tools as NexteRaS Server Career Tools (9 Tools)
    participant PG as Supabase PostgreSQL

    User->>API: POST /api/v1/voice/tickets (Bearer Supabase JWT)
    API->>Redis: Store 30s Single-Use Ticket Metadata
    API-->>User: { ticket, wsPath: "/api/v1/voice/stream?ticket=...", ttlSeconds: 30 }

    User->>API: WS Upgrade /api/v1/voice/stream?ticket=...
    API->>Redis: GETDEL ticket (Atomic Consume - Replay Blocked)
    API->>Gemini: Connect Server-Side With GEMINI_API_KEY (gemini-2.5-flash-native-audio-preview-12-2025, Kore)
    API-->>User: Session Ready (9 Regional Languages + Hinglish)

    User->>API: Binary/JSON 16kHz PCM16 Audio Chunks (<=64KB Frames)
    API->>Gemini: Stream Realtime Audio Input

    opt Model Requests Domain Action
        Gemini-->>API: Function Call (e.g. search_opportunities, tailor_resume, create_watchtower_monitor)
        API->>Tools: execute_career_tool(user_id, name, args)
        Tools->>PG: Query / Persist Domain Data (RBAC & Olostep Gate Enforced)
        PG-->>Tools: Structured Result
        Tools-->>API: JSON Tool Output
        API->>Gemini: Send Tool Response
    end

    Gemini-->>API: 24kHz PCM Audio + Transcripts
    API-->>User: Forward Audio Playback + Tool Update Events
    User->>API: POST /api/v1/voice/sessions (Persist Session Transcript & Duration)
    API->>PG: Insert public.voice_sessions
```

### 3.5 Transactional Outbox, Signed n8n Event Mesh & DPDP Compliance

```mermaid
flowchart LR
    Write["Domain Commit (Signup / Discovery / M11 / Resume / Interview)"] --> Outbox[("public.automation_outbox_events")]
    Outbox -->|"ARQ Cron :01,:16,:31,:46"| Dispatch["dispatch_outbox_events()"]
    Dispatch --> Consent{"evaluate_delivery_consent(): Opt-Out / Quiet Hours (22:00-07:00 IST) / Caps"}
    Consent -->|"Blocked by User Prefs"| Skip["Mark skipped_opt_out / deferred (Zero Send)"]
    Consent -->|"Consented"| Sign["Sign Payload: X-NexteRaS-Signature: sha256=HMAC(ts + body)"]

    Sign --> WF00a["WF-00a Shared HMAC Router (Verify Sig + 300s Replay Window)"]
    WF00a --> Route["Sub-Workflow Dispatch: WF-01 .. WF-10"]
    Route -->|"Notifications / Digests"| WF00b["WF-00b Dispatcher -> Resend Email API + RFC 8058 Unsubscribe Header"]
    Route -->|"M11 / Callbacks"| Firewall["POST /internal/webhooks/n8n-callback"]
    Firewall -->|"Attempts approve* / submit_application / change_role"| Block403["HTTP 403 urn:problem:m11_boundary_violation"]
    WF00b --> Receipt["POST /internal/webhooks/delivery-receipt -> automation_delivery_logs"]
    Unsub(["User Unsubscribe Click"]) --> PublicUnsub["GET/POST /api/v1/preferences/unsubscribe (Signed Token -> Update user_preferences)"]
```

### 3.6 PostgreSQL 17 & pgvector Entity-Relationship Architecture

```mermaid
erDiagram
    PROFILES ||--o| STUDENT_PROFILES : "1-to-1 profile"
    PROFILES ||--o{ EDUCATION : "academic records"
    PROFILES ||--o| CAREER_PASSPORTS : "canonical JSONB passport"
    PROFILES ||--o| USER_PREFERENCES : "locale & DPDP consent"
    PROFILES ||--o| STUDENT_EMBEDDINGS : "384d MiniLM vector"
    PROFILES ||--o{ RESUMES : "owns resumes"
    PROFILES ||--o{ APPLICATIONS : "submits applications"
    PROFILES ||--o{ AGENT_SESSIONS : "runs LangGraph threads"
    PROFILES ||--o{ VOICE_SESSIONS : "voice transcripts"
    PROFILES ||--o{ INTERVIEW_SESSIONS : "mock interviews"
    PROFILES ||--o{ OLOSTEP_RESEARCH_RUNS : "admin manual runs"

    RESUMES ||--o{ RESUME_VERSIONS : "immutable versions"
    RESUMES ||--o{ RESUME_CUSTOMIZATIONS : "tailored JDs + NLI checks"

    ORGANIZATIONS ||--o{ OPPORTUNITIES : "hosts roles"
    ORGANIZATIONS ||--o{ COMPANY_VERIFICATION_DOCUMENTS : "KYC evidence (5MB)"
    ORGANIZATIONS ||--o{ COMPANY_VERIFICATION_AUDIT_LOGS : "admin review audit"
    SIMULATION_COMPANIES ||--o{ OPPORTUNITIES : "Env B sandbox listings"

    OPPORTUNITIES ||--o| OPPORTUNITY_ELIGIBILITY : "deterministic criteria"
    OPPORTUNITIES ||--o| OPPORTUNITY_EMBEDDINGS : "384d HNSW vector"
    OPPORTUNITIES ||--o{ APPLICATIONS : "targets"

    APPLICATIONS ||--o{ APPROVAL_REQUESTS : "M11 approval gate"
    APPLICATIONS ||--o{ BROWSER_EXECUTION_LOGS : "Playwright screenshots"

    UNIVERSITY_INSTITUTIONS ||--o{ UNIVERSITY_ADMIN_MEMBERSHIPS : "campus admins"
    UNIVERSITY_INSTITUTIONS ||--o{ STUDENT_INSTITUTION_AFFILIATIONS : "verified cohort"

    PLATFORM_RUNTIME_SETTINGS ||--o| OLOSTEP_RESEARCH_RUNS : "active_run_id lock"
    OLOSTEP_RESEARCH_RUNS ||--o{ OLOSTEP_USAGE_LOGS : "credit & call attribution"

    AUTOMATION_OUTBOX_EVENTS ||--o{ AUTOMATION_DELIVERY_LOGS : "signed webhook receipts"
```

---

## 4. Monorepo & Repository Structure

```text
opportunity-os/
├── .github/
│   ├── CODEOWNERS
│   └── workflows/
│       ├── ci.yml                      # Top-level CI coordinator
│       ├── frontend-checks.yml         # Node 22 / pnpm 12.4.2 / type-check, lint, test, build
│       ├── backend-checks.yml          # Python 3.13 API checks + Python 3.12 ML offline suite
│       └── security-checks.yml         # Gitleaks secret scanner (v2)
├── apps/
│   ├── web/                            # Next.js 15.5.29 + React 19.0.9 App Router frontend
│   │   ├── public/                     # AudioWorklet processor + Sandbox SVG logos
│   │   ├── src/
│   │   │   ├── app/                    # 36 page.tsx views + 1 auth/callback route + error boundaries
│   │   │   ├── components/             # 3D campus, Agent Control Center, Auth, Dashboard, VoiceDrawer
│   │   │   ├── lib/                    # i18n (9 langs), React Query hooks, Sentry/PostHog scrubbers
│   │   │   └── middleware.ts           # SSR session verification + DB onboarding/role routing
│   │   └── tests/                      # 6 node:test files (31 assertions)
│   └── api/                            # FastAPI + Uvicorn backend + ARQ worker + LangGraph + Playwright
│       ├── app/
│       │   ├── api/v1/                 # router, ml, automation, n8n_internal, portals, sandbox, voice
│       │   ├── agents/                 # LangGraph 11-node orchestrator & PostgresSaver contracts
│       │   ├── automation/             # Environment B isolated Playwright runner
│       │   ├── core/                   # config, RFC 7807 errors, JWT/JWKS auth, observability, rate limit
│       │   ├── integrations/           # Olostep v1, Crustdata 2025-11-01, Gemini Live/REST, Storage
│       │   ├── ml/                     # In-process CPU PyTorch adapter + embedding helper
│       │   ├── models/                 # 41 SQLAlchemy 2.0 ORM entities matching PostgreSQL 17
│       │   ├── repositories/           # Async data access (embeddings, opportunities, profiles, resumes, etc.)
│       │   ├── schemas/                # StrictCamelModel / CamelModel Pydantic v2 DTOs
│       │   ├── services/               # Domain business logic + OlostepControlService + n8n outbox
│       │   ├── tasks/                  # ARQ WorkerSettings (10 jobs, 6 crons) + embedding & domain tasks
│       │   └── voice/                  # 30s single-use Redis GETDEL WebSocket ticket store
│       └── tests/                      # 26 unit test files (149 tests) + 15 integration test files
├── packages/
│   ├── api-client/                     # Typed HTTP client with 401 token refresh lock (6 node:test specs)
│   ├── shared-types/                   # Shared TS contracts matching FastAPI CamelModel DTOs
│   ├── shared-config/                  # APP_CONFIG + 9 SUPPORTED_LANGUAGES
│   └── design-tokens/                  # Canonical typography, palette & ecosystem tokens
├── ml/                                 # Independent ML training, curriculum, datasets, ONNX & evaluation
│   ├── datasets/synthetic/             # Synthetic curriculum, extraction, eligibility, ranking & NLI corpora
│   ├── evaluation/                     # latest_evaluation_report.json & benchmarks.json
│   ├── experiments/runs/               # latest_minilm_training_report.json
│   ├── model_configs/                  # ml_registry.yaml & CPU fine-tune YAMLs
│   ├── notebooks/                      # 01_minilm_personal_training.ipynb
│   ├── scripts/                        # train_minilm.py, evaluate_minilm.py, run_full_ml_evaluation.py
│   ├── src/                            # eligibility, evaluation, extraction, infrastructure, integration, matching, multilingual, ranking, verification
│   └── tests/                          # 10 pytest modules (32 total tests)
├── supabase/
│   ├── config.toml                     # PG 17 local Supabase settings
│   ├── migrations/                     # 16 sequential idempotent SQL migrations
│   ├── seed/seed.sql                   # Idempotent seed skills, Env A/B demos
│   └── templates/                      # Scanner-safe confirmation.html & magic_link.html
├── infra/
│   ├── cloudrun/                       # api-service.yaml & worker-job.yaml
│   ├── docker/                         # Dockerfile.{web,api,worker,ml} & init-local-db.sql
│   └── n8n/workflows/                  # 15 n8n JSON blueprints (WF-00a through WF-10)
├── scripts/                            # bootstrap_local_db.py, setup-local.ps1, verify-all.ps1
├── docs/                               # Architecture specs, ADRs (001-006), n8n guides, QA reports
├── docker-compose*.yml                 # Full stack, local PG17+Redis & production compose files
└── Makefile                            # Unified workspace dev, lint, type-check & test targets
```

---

## 5. Complete Technology Stack & Package Inventory

| Layer | Technologies & Verified Versions | Source Manifest |
| :--- | :--- | :--- |
| **Frontend Framework** | `Next.js 15.5.29` (App Router), `React 19.0.9`, `TypeScript ^5.8.2`, `Tailwind CSS ^3.4.17` | [apps/web/package.json](apps/web/package.json) |
| **State & Data Fetching** | `TanStack Query ^5.108.4` (`27` query key groups), `Zustand ^5.0.3` (`useAgentControlStore`, `useMockStore`) | [apps/web/package.json](apps/web/package.json) |
| **3D Visualization** | `Three.js ^0.187.0`, `@react-three/fiber ^9.8.2`, `@react-three/drei ^10.7.9`, Spline lazy `iframe` | [EcosystemCampus.tsx](apps/web/src/components/landing/ecosystem/EcosystemCampus.tsx) |
| **Workspace Tooling** | `pnpm@12.4.2` (`Node >=20`, CI `Node 22`, `.nvmrc` `v24.18.0`), `ESLint ^9.21.0`, `Prettier ^3.5.3` | [package.json](package.json) |
| **Backend API** | `Python 3.13.6` (`>=3.12`), `FastAPI >=0.115.0`, `Uvicorn >=0.32.0`, `Pydantic v2 >=2.9.0`, `httpx >=0.27.0` | [apps/api/pyproject.toml](apps/api/pyproject.toml) |
| **ORM, DB & Vectors** | `SQLAlchemy Async >=2.0.35`, `asyncpg >=0.29.0`, `psycopg[binary,pool] >=3.2.0`, `pgvector >=0.3.0` (`PG 17`) | [apps/api/pyproject.toml](apps/api/pyproject.toml) |
| **Auth & Security** | `@supabase/ssr ^0.12.7`, `PyJWT[crypto] >=2.9.0` (`ES256`/`RS256` JWKS + `HS256`), `gitleaks/gitleaks-action@v2` | [security.py](apps/api/app/core/security.py) |
| **Agents, Voice & Queue** | `LangGraph >=0.2.35`, `langgraph-checkpoint-postgres >=2.0.0`, `google-genai >=0.1.1`, `ARQ >=0.26.0`, `Redis >=5.1.0` | [apps/api/pyproject.toml](apps/api/pyproject.toml) |
| **Docs & Browser** | `fpdf2 >=2.8.0` (`%PDF-1.3`), `python-docx >=1.1.2`, `PyMuPDF >=1.24.0`, `Playwright >=1.47.0` (`--only-shell`) | [Dockerfile.api](infra/docker/Dockerfile.api) |
| **ML & NLP Runtime** | `PyTorch >=2.2.0` (`CPU`), `sentence-transformers >=3.1.0` (`ml/` pins `torch==2.15.0+cpu`, `transformers==5.24.1`), `scikit-learn`, `onnxruntime` | [ml/requirements.txt](ml/requirements.txt) |
| **External Providers** | `Olostep REST v1` (fail-closed admin-only), `Crustdata 2025-11-01`, `Gemini 2.5 Native Audio / 3-Flash`, `Resend API` | [integrations/](apps/api/app/integrations) |
| **Automation & Observability** | `n8n` (`15` JSON workflows), `@sentry/nextjs ^11.21.0`, `sentry-sdk >=2.18.0`, `posthog-js ^1.456.2`, `posthog >=3.7.0` | [observability.py](apps/api/app/core/observability.py) |

---

## 6. Frontend Architecture (`apps/web` & `packages/*`)

- **Total App Router Inventory (`apps/web/src/app/`):** `36` `page.tsx` routes + `1` OAuth/OTP route handler (`auth/callback/route.ts`) + `icon.svg` + `not-found.tsx` + `error.tsx` + `global-error.tsx` (compiling to `38` built Next.js pages plus `/_not-found`).
- **SSR Route Protection (`apps/web/src/middleware.ts` & `route-guard.ts`):** Enforces authenticated session cookies across `16` protected route prefixes (`/overview`, `/onboarding`, `/role-selection`, `/career-passport`, `/opportunities`, `/resume`, `/applications`, `/interview`, `/analytics`, `/notifications`, `/settings`, `/agent-control-center`, `/voice-ai`, `/company`, `/university`, `/admin`) with open-redirect sanitization and DB-backed onboarding/role redirects.
- **9 Supported Languages (`packages/shared-config/src/index.ts` & `messages.ts`):** English (`en`), Hindi (`hi`), Telugu (`te`), Tamil (`ta`), Kannada (`kn`), Malayalam (`ml`), Bengali (`bn`), Marathi (`mr`), and Gujarati (`gu`).

<details>
<summary><strong>Complete Frontend App Router Route Catalog (36 Pages + 1 Route Handler across 6 Areas)</strong></summary>

| Workspace Role / Area | Routes (`apps/web/src/app/`) | Purpose |
| :--- | :--- | :--- |
| **Public & Auth (`11`)** | `/`, `/about`, `/features`, `/how-it-works`, `/ai-agents`, `/voice-ai`, `/login`, `/register`, `/forgot-password`, `/reset-password`, `/auth/callback` | 3D landing campus, product tour, PKCE OAuth (`google`, `github`, `linkedin_oidc`), 6-digit OTP & scanner-safe `token_hash` reset |
| **Student Workspace (`13`)** | `/overview`, `/onboarding`, `/role-selection`, `/career-passport`, `/opportunities`, `/opportunities/[id]`, `/resume`, `/applications`, `/interview`, `/analytics`, `/notifications`, `/settings`, `/agent-control-center` | Dashboard KPIs, 3-step onboarding, Career Passport editor, Env A/B catalog + pgvector search, ATS Resume Studio (PDF/DOCX), M11 application tracker, mock AI interviews, 3-pane agent telemetry, Watchtower & DPDP preferences |
| **Sandbox Env B (`3`)** | `/sandbox/companies`, `/sandbox/companies/[slug]`, `/sandbox/apply/[slug]` | Safe isolated portals for fictional partners (`Kaveri Cloud Labs`, `Nalanda AI & FinOps Labs`, `Deccan Robotics & Edge Systems`) |
| **Company Portal (`5`)** | `/company/dashboard`, `/company/verification`, `/company/create`, `/company/candidates`, `/company/applicants` | Corporate verification upload (`5 MB` PDF/PNG/JPEG/DOCX), verified role publishing, applicant pipeline advancement |
| **University Portal (`4`)** | `/university/dashboard`, `/university/students`, `/university/applications`, `/university/verification` | Campus cohort dashboard (`bvrit.ac.in`), consented student analytics, verification & application tracking (`Demo Governance View` banner on preview sections) |
| **Admin Portal (`1` + Shared Env A)** | `/admin/verifications`, plus `[ LIVE WEB INTELLIGENCE ]` panel inside `/opportunities` | Review company KYC documents & approve/reject organizations; initiate/monitor/cancel one-shot Olostep live research runs |

</details>

<details>
<summary><strong>Frontend Key Architecture Details: 3D Landing, Voice Worklet & Agent Control Center</strong></summary>

- **3D Scene (`HeroSection.tsx` → `EcosystemCampus.tsx` → `EcosystemScene.tsx`):** Dynamic client load (`ssr: false`) using `@react-three/fiber` + `@react-three/drei` rendering the `Central AI Core` (`#6366F1`/`#8B5CF6`), 4 orbital domain hubs (`Students #06B6D4`, `Companies #3B82F6`, `Universities #10B981`, `Opportunities #F59E0B`), and animated shuttles, automatically downgrading to `<CampusFallback />` when WebGL fails, context is lost, or `prefersReducedMotion` is active. `GenkubRobot.tsx` lazy-loads the Spline scene iframe.
- **Voice Drawer & Web Audio (`VoiceDrawer.tsx`, `audioStreamer.ts`, `public/pcm-worklet-processor.js`):** Captures 16 kHz mono PCM16 frames via `AudioWorkletNode` (`ScriptProcessorNode(4096, 1, 1)` fallback), authenticates `WS /api/v1/voice/stream` via 30s single-use ticket (`POST /api/v1/voice/tickets`), plays back 24 kHz PCM responses, supports barge-in `interrupt()`, and falls back to `POST /api/v1/ai/chat`.
- **Agent Control Center (`agent-control-center/page.tsx` & `useAgentControlStore.ts`):** Splits topology graph (`M01`–`M14`, 17 edges), live SSE stream (`AgentLiveBridge.tsx`), `AgentCommandBar` (`run <goal>`, `pause`, `resume`, filter tokens), and `BrowserScreenshotPreview` (Playwright PNG evidence).
- **Resilient API Client (`packages/api-client/src/index.ts`):** Typed `OpportunityApiClient` deduplicating concurrent `401` refreshes into a single session refresh promise without refreshing on `403` RBAC errors.

</details>

---

## 7. Backend API (`116` HTTP Paths + `1` WebSocket)

All endpoints live under `/api/v1` (verified against `app.main.app.openapi()`: `116` HTTP paths / `134` operations + `1` WebSocket), return RFC 7807 `application/problem+json` errors (`ProblemDetailError`), enforce sliding-window rate limits (Redis with in-memory fallback), and validate Supabase JWTs via JWKS (`ES256`/`RS256`) or `HS256`.

<details>
<summary><strong>Complete Verified Endpoint Inventory across All 8 API Routers</strong></summary>

| Domain / Router | Endpoints (Method & Path under `/api/v1`) | Access / Guard |
| :--- | :--- | :--- |
| **Health (`router.py`)** | `GET /health`, `GET /health/ready` | Public (liveness; DB + Redis readiness) |
| **Users & Prefs (`router.py`, `portals.py`, `n8n_internal.py`)** | `GET/PUT /users/me`, `POST/GET /users/me/role-request(s)`, `GET/PUT /users/me/student-profile`, `GET/POST/DELETE /users/me/education(/{education_id})`, `GET/PUT /users/me/university-consent`, `GET/PUT /users/me/preferences` | Authenticated JWT; `GET/POST /preferences/unsubscribe` uses HMAC token (`RL 30/m`) |
| **Career Passport (`router.py`)** | `GET/PATCH /career-passport/canonical`, `GET/POST/DELETE /career-passport(/items\|/items/{item_id})` | Authenticated JWT |
| **Opportunities & Eligibility (`router.py`, `n8n_internal.py`)** | `GET /opportunities`, `GET /opportunities/{id}`, `GET /opportunities/{id}/calendar.ics` | Public catalog + `.ics` |
| **Discovery & Tracking (`router.py`)** | `GET /opportunities/saved`, `POST /opportunities/discover` (`RL 60/m`), `POST /opportunities/{id}/save`, `POST /eligibility/evaluate`, `GET/POST /applications`, `GET/PATCH/DELETE /applications/{id}(/status)`, `GET/PATCH /notifications(/{id}/read)` | Authenticated JWT (semantic `pgvector` search only — no Olostep call) |
| **Resumes (`router.py`)** | `GET/POST /resumes`, `POST /resumes/{generate,upload}` (`RL 20/m`), `GET/PATCH/DELETE /resumes/{id}`, `GET /resumes/{id}/download-url`, `GET /resumes/{id}/versions`, `POST /resumes/{id}/{analyze,tailor}` (`RL 30/m`), `GET /resumes/{id}/{pdf,docx}` | Authenticated JWT; owner-scoped Supabase Storage `resumes` bucket |
| **Olostep Admin Controls (`router.py`)** | `GET /research/olostep/status`, `POST /research/olostep/run` (`202`, `RL 10/m`), `POST /research/olostep/cancel` (`RL 15/m`), `POST /research/discover` (`RL 15/m`), `POST /research/verify-freshness` (`RL 10/m`) | **Admin only** (`require_admin_profile` + `OLOSTEP_ALLOWED` + active runtime gate) |
| **Olostep Metrics & Webhook (`router.py`)** | `GET /research/olostep/metrics` (`auth`), `POST /research/olostep/webhook` (`X-Olostep-Secret`) | Auth read telemetry; constant-time webhook secret check |
| **Companies & Watchtower (`router.py`)** | `POST /companies/enrich` (`RL 20/m`), `GET /companies(/{org_id})`, `GET/POST /watchtower/monitors`, `PATCH/DELETE /watchtower/monitors/{id}` | Authenticated JWT; Watchtower saves `local_only_olostep_off` when Olostep OFF |
| **Voice & Chat (`router.py`, `voice.py`)** | `POST /ai/chat` (`RL 40/m`), `GET /conversations(/{id})`, `GET/POST /voice/sessions`, `POST /voice/tickets` (`RL 30/m`), `WS /voice/stream?ticket=...` | Auth JWT + 30s single-use Redis `GETDEL` WS ticket |
| **ML Inference (`ml.py`)** | `GET /ml/health`, `POST /ml/{extract-resume,multilingual/understand,semantic-match,eligibility/evaluate,rank-opportunities,verify-evidence,recommend-pipeline}` (`RL 60/m`) | Authenticated JWT (`503` fail-closed if model/runtime unavailable) |
| **Agents, M11 & Playwright (`automation.py`, `router.py`)** | `GET /agents/approvals/pending`, `GET /agents/approvals/{id}`, `POST /agents/approvals/{id}/decision`, `POST /applications/{id}/{prepare-automation,execute-approved}` (`RL 10/m`), `GET /browser-logs(/{id}/screenshot)`, `GET /agents/sessions(/{id}\|/{id}/events\|/{id}/stream)`, `POST /agents/runs` (`RL 15/m`), `POST /agents/sessions/{id}/command` (`RL 30/m`), `POST /jobs` (`202`, `RL 20/m`), `GET /jobs/{job_id}` | Auth JWT (`enableWebResearch` & `run_olostep_research_job` blocked unless `admin` + active flag) |
| **Interviews & Analytics (`portals.py`, `n8n_internal.py`)** | `POST/GET /interview/sessions` (`RL 20/m`), `POST /interview/sessions/{id}/respond` (`RL 30/m`), `GET /interview/sessions/{id}/calendar.ics`, `GET /analytics/overview`, `POST /analytics/events` | Authenticated JWT |
| **Role Portals (`portals.py`)** | Company: `POST /company/verification/register`, `GET/PUT /company/verification`, `POST /company/verification/documents` (`RL 15/m`), `GET /company/verification/documents/{id}/download-url`, `GET/POST /company/opportunities`, `GET /company/candidates`, `GET /company/applicants`, `PATCH /company/applications/{id}/advance`; University: `GET /university/{overview,students,applications,audit-logs}`, `POST /university/students/{id}/verify`; Admin: `GET /admin/company-verifications`, `POST /admin/company-verifications/{org_id}/review`, `GET /admin/institutions` | Role-enforced (`company` w/ `VERIFIED` gate on posting/candidates; `university`; `admin`) |
| **Sandbox Env B (`sandbox.py`)** | `GET /sandbox/companies(/{slug})`, `POST /sandbox/submissions` (`RL 20/m`) | Public read; submission via JWT or HMAC `X-Sandbox-Approval-Token`; `403` on Env A |
| **n8n Internal Automation (`n8n_internal.py`)** | `GET /internal/automation/{students/{id}/summary,incomplete-onboarding,passport-completeness/{id},due-deadlines-and-followups,weekly-career-digest,university-digests,ops-health-audit}`, `POST /internal/opportunities/ingest-batch`, `PATCH /internal/opportunities/{id}/expire`, `POST /internal/automation/{match-students,notifications/dispatch,outbox/{id}/retry,sentry-alert}`, `POST /internal/webhooks/{delivery-receipt,n8n-callback}` | `X-NexteRaS-Service-Key` / Bearer `N8N_SERVICE_TOKEN` + `X-NexteRaS-Signature` HMAC (`403` on M11 bypass actions) |

</details>

---

## 8. Background Worker, Crons & n8n Workflows

### ARQ Background Worker (`apps/api/app/tasks/worker.py`, `jobs.py`, `embeddings.py`)

- **`WorkerSettings.functions` (10 Registered Tasks):**
  1. `embed_opportunity` — Computes `all-MiniLM-L6-v2` 384-dim vector and writes `ready` / `failed` metadata.
  2. `backfill_missing_embeddings` — Claims stale/pending opportunities (`EMBEDDING_BACKFILL_BATCH_SIZE=20`, `max_retries=3`).
  3. `check_opportunity_deadlines` — Deactivates expired opportunities and queues deadline notifications.
  4. `process_uploaded_resume` — Extracts raw skills, embeds student profile vector, enqueues `resume.processed` outbox event.
  5. `run_olostep_research_job` — Admin-only bounded one-shot Olostep run guarded by `OLOSTEP_ALLOWED`, Redis `NX` lock, `admin` DB role verification, `asyncio.wait_for(..., 120s)`, zero `arq.Retry`, and guaranteed `finally` reset to `OFF`.
  6. `sync_crustdata_company` — Refreshes organization firmographics via Crustdata independently of Olostep.
  7. `aggregate_analytics_metrics` — Records platform funnel snapshots into `analytics_events`.
  8. `refresh_live_opportunities_and_monitors` — Scheduled sync handler guarded fail-closed (`OLOSTEP_CRON_ENABLED` + `OLOSTEP_ALLOWED` + DB flag).
  9. `dispatch_outbox_events` — Signs and delivers pending PostgreSQL outbox events to n8n with DPDP consent & quiet-hour checks.
  10. `purge_automation_logs` — Retains and purges dispatched/dead-lettered automation logs older than 90 days.

- **`WorkerSettings.cron_jobs` (6 Schedules):**
  - **`:00, :15, :30, :45`** → `backfill_missing_embeddings`
  - **`:01, :16, :31, :46`** → `dispatch_outbox_events`
  - **`:05` hourly** → `check_opportunity_deadlines`
  - **`:10` hourly** → `refresh_live_opportunities_and_monitors` *(exits immediately with `provider_calls: 0` while `OLOSTEP_CRON_ENABLED=false` or runtime flag OFF)*
  - **`:35` hourly** → `aggregate_analytics_metrics`
  - **`02:20` daily** → `purge_automation_logs`

<details>
<summary><strong>All 15 n8n Workflows (infra/n8n/workflows/ — Timezone: Asia/Kolkata)</strong></summary>

| Workflow ID | File | Trigger & Actual Cron Expression | Responsibility |
| :--- | :--- | :--- | :--- |
| **`WF-00a`** | `WF-00a_Shared_HMAC_Router.json` | Webhook `POST /webhook/nexteras-events` (`15` nodes) | Verifies HMAC-SHA256 + 300s replay, fans out by `event_type`, posts delivery receipt |
| **`WF-00b`** | `WF-00b_Resend_Notification_Dispatcher.json` | Sub-workflow (`6` nodes) | Enforces DPDP consent & RFC 8058 unsubscribe headers; dispatches via Resend + in-app API |
| **`WF-01`** | `WF-01_Smart_Registration_And_Welcome.json` | Webhook / Sub-workflow (`8` nodes) | Welcome emails & first-login onboarding nudges via `/internal/automation/students/{id}/summary` |
| **`WF-02`** | `WF-02_Career_Passport_Assistant.json` | Cron `0 10 * * *` (`7` nodes) | Scans incomplete Career Passports & nudges profile verification |
| **`WF-03a`** | `WF-03a_Opportunity_Discovery_Sync.json` | Cron `0 */12 * * *` (`6` nodes) | Normalizes feed payloads & ingests via `/internal/opportunities/ingest-batch` |
| **`WF-03b`** | `WF-03b_Dead_Link_And_Expiration_Sweep.json` | Cron `0 3 * * *` (`4` nodes) | Expires dead/past-deadline opportunities via `/internal/opportunities/{id}/expire` |
| **`WF-04`** | `WF-04_Personalized_Matching_And_Alerts.json` | Sub-workflow (`5` nodes) | Matches newly discovered items (`<=2/day` normal cap) via `/internal/automation/match-students` |
| **`WF-05`** | `WF-05_Resume_Processing_Coordinator.json` | Sub-workflow (`4` nodes) | Tracks resume processing completion & failure alerts |
| **`WF-06a`** | `WF-06a_Application_Approval_M11_Gate.json` | Sub-workflow (`4` nodes) | Read-only M11 approval alerts; strictly barred from submitting applications |
| **`WF-06b`** | `WF-06b_Post_Application_FollowUp_Tracker.json` | Cron `0 11 * * *` (`6` nodes) | Checks stale applications & sends student follow-up nudges |
| **`WF-07`** | `WF-07_Deadline_Watchtower_And_Reminders.json` | Cron `0 */6 * * *` (`5` nodes) | Surfaces `72h`/`24h`/`6h` deadline & approval reminders via `/due-deadlines-and-followups` |
| **`WF-08`** | `WF-08_Interview_Prep_And_Calendar.json` | Sub-workflow (`3` nodes) | Sends interview recaps & attaches RFC 5545 `.ics` invites |
| **`WF-09a`** | `WF-09a_Weekly_Career_Intelligence_Digest.json` | Cron `0 9 * * 1` (`5` nodes) | Weekly Monday career intelligence digest (`<=1/day` digest cap) |
| **`WF-09b`** | `WF-09b_University_And_Voice_Recap.json` | Cron `0 8 * * 5` (`6` nodes) | Weekly Friday university cohort & multilingual voice summary |
| **`WF-10`** | `WF-10_Platform_Ops_And_Recovery.json` | ErrorTrigger + Cron `0 */6 * * *` (`6` nodes) | Queries `/ops-health-audit`, retries failed outbox events, forwards sanitized Sentry alerts |

</details>

---

## 9. Database Schema & `16` Supabase Migrations

Verified live against Supabase PostgreSQL 17: **`46` `public` base tables** (`42` application tables across `16` idempotent migrations + `4` LangGraph checkpointer tables hardened by RLS) plus **`2` private 5 MB Storage buckets** (`resumes`, `company-documents`).

- **Vector Indexes:** Legacy `idx_embeddings_vector` (`ivfflat` `vector(768)`), canonical **`idx_embeddings_minilm_384_hnsw`** and **`idx_student_embeddings_minilm_384_hnsw`** (`HNSW` on `vector_cosine_ops` with `WHERE embedding_minilm_384 IS NOT NULL`).
- **Triggers & Locks:** `on_auth_user_created` (`SECURITY DEFINER`), `set_updated_at()` triggers on `12` core tables, single-active-run partial unique index `uq_olostep_research_runs_single_active` (`WHERE status IN ('QUEUED', 'RUNNING')`), and Environment A/B parity `CHECK` constraints preventing simulation/real leakage.

<details>
<summary><strong>All 16 Sequential SQL Migrations (supabase/migrations/20261123000001 to 20261206000001)</strong></summary>

| # | Migration File | Primary Tables & Structural Impact |
| --- | :--- | :--- |
| 1 | `20261123000001_initial_schema.sql` | Extensions (`vector`, `uuid-ossp`, `pg_trgm`); initial `profiles`, `student_profiles`, `education`, `skills`, `user_preferences`, `career_passports`, `opportunities`, `opportunity_sources`, `opportunity_eligibility`, `opportunity_embeddings`, `saved_opportunities`, `applications`, `resumes`, `resume_versions`, `resume_customizations`, `agent_sessions`, `agent_events`, `approval_requests`, `browser_execution_logs`, `conversations`, `conversation_messages`, `voice_sessions`, `notifications`, `opportunity_monitors`, `analytics_events`; RLS + triggers |
| 2 | `20261125000001_add_minilm_384_embeddings.sql` | Adds `embedding_minilm_384 VECTOR(384)` & `idx_embeddings_minilm_384_hnsw` HNSW index |
| 3 | `20261126000001_harden_rls_and_auth_trigger.sql` | Tightens RLS policies & hardens `handle_new_user()` profile provisioning trigger |
| 4 | `20261126000002_constraints_and_vector_alignment.sql` | Adds domain `CHECK` constraints & aligns vector schema invariants |
| 5 | `20261126000003_security_audit_remediation.sql` | Secures privilege boundaries & internal table visibility |
| 6 | `20261126000004_embedding_pipeline_metadata.sql` | Adds `content_hash`, `embedding_status` (`pending`/`ready`/`failed`), `error_message`, `retry_count` on `opportunity_embeddings` |
| 7 | `20261127000001_resume_storage_and_metadata.sql` | Creates private 5 MB `resumes` bucket + owner-scoped storage RLS + resume SHA-256 & version metadata |
| 8 | `20261127000002_eligibility_columns_and_student_embeddings.sql` | Creates `student_embeddings` + HNSW index + `eligible_batches` / `eligible_branches` / `allowed_locations` on `opportunity_eligibility` |
| 9 | `20261127000003_organizations_and_research_provenance.sql` | Creates `organizations` (Crustdata 24h cache) + adds research provenance columns (`verification_status`, `source_domain`, `city`/`state`/`country`) |
| 10 | `20261127000004_role_portals_interview_and_analytics.sql` | Creates `interview_sessions` & `university_verifications` + role portal indexes |
| 11 | `20261128000001_environments_sandbox_verification_governance.sql` | Creates `simulation_companies`, `olostep_usage_logs`, `role_upgrade_requests`; adds Env A/B parity locks |
| 12 | `20261128000002_canonical_passport_and_application_meta.sql` | Canonical passport fields + structured application metadata columns |
| 13 | `20261130000001_harden_langgraph_checkpoints_and_parity.sql` | Enables RLS & revokes public access across LangGraph `checkpoints`, `checkpoint_blobs`, `checkpoint_writes`, `checkpoint_migrations` |
| 14 | `20261201000001_n8n_automation_outbox_and_consent.sql` | Creates `automation_outbox_events` & `automation_delivery_logs`; adds DPDP consent, quiet hours, `welcome_sent_at`, `unsubscribed_all` |
| 15 | `20261204000001_onboarding_company_verification_and_university_governance.sql` | Creates `company_verification_documents`, `company_verification_audit_logs`, `university_institutions` (seeding `bvrit.ac.in`), `university_admin_memberships`, `student_institution_affiliations`, `university_access_audit_logs`; adds `company-documents` 5 MB bucket + `onboarding_completed` |
| 16 | `20261206000001_olostep_live_intelligence_control.sql` | Creates `olostep_research_runs` (w/ `uq_olostep_research_runs_single_active`) & `platform_runtime_settings` (`is_enabled=FALSE` default); adds nullable `run_id` & `credits_consumed` to `olostep_usage_logs` |

</details>

---

## 10. ML Engineering & Verified Evaluation Benchmarks

All ML components live in [ml/](ml) (`ml/src/{extraction,multilingual,matching,eligibility,ranking,verification,infrastructure,integration}`) and are served fail-closed in FastAPI through [apps/api/app/ml/adapter.py](apps/api/app/ml/adapter.py) under a strict single-loaded-model CPU memory guard (`ResourceManagedModelCache`, `ML_MAX_LOADED_MODELS=1`, `TORCH_NUM_THREADS=4`).

- **Semantic Matcher (`ml/artifacts/minilm-nexteras-v1`):** `sentence-transformers/all-MiniLM-L6-v2` (384-dim `BertModel`, 6 layers / 12 heads), fine-tuned on CPU over 5 epochs (`batch_size=8`, `lr=2.5e-05`, `MultipleNegativesRankingLoss`, `train_duration=780.88s`, synthetic `matching_curriculum_v2.json`: `48` train / `16` val / `24` test queries / `48` test corpus docs).
- **Deterministic Opportunity Ranker (`ml/src/ranking/baseline_ranker.py`):** Applies deduplication, expiry filtering, and hard eligibility gating first, then scores eligible candidates deterministically with calibrated weights summing to `1.00`:
  - `semantic_relevance` (`0.35`) + `skill_alignment` (`0.25`) + `preference_fit` (`0.15`) + `deadline_urgency` (`0.10`) + `source_verification` (`0.10`) + `compensation_clarity` (`0.05`). *(LightGBM supervised GBDT training stays gated behind `MIN_LABELED_SESSIONS_FOR_GBDT=500` real feedback sessions.)*
- **Evidence NLI Verifier:** `cross-encoder/nli-deberta-v3-small` (disabled in constrained API containers via `ENABLE_PRETRAINED_NLI=false`, cleanly using `lexical-number-and-overlap-fallback-v1` with zero false-supported claims).
- **DOCX & Payload Guards (`ml/src/infrastructure/security.py`):** `MAX_RESUME_BYTES = 5 MB`, `MAX_DOCX_UNCOMPRESSED_BYTES = 20 MB` zip-bomb check, magic-byte validation, and PII masking.

### Verified Benchmark Summary (Synthetic Suites — [latest_evaluation_report.json](ml/evaluation/latest_evaluation_report.json) & [latest_minilm_training_report.json](ml/experiments/runs/latest_minilm_training_report.json))

| Component / Task | Dataset & Model | Key Measured Metrics |
| :--- | :--- | :--- |
| **Semantic Retrieval (Baseline → Fine-Tuned)** | `matching_curriculum_v2` (`24` test queries / `48` docs; CPU) | `Recall@1`: **`0.7917 → 1.0`** (`+0.2083`) · `MRR@10`: **`0.8958 → 1.0`** · `NDCG@10`: **`0.9231 → 1.0`** · Pos-Neg Margin: **`0.0982 → 0.2357`** · Query Encode: `51.01 → 61.49 ms` (train run) / `205.78 → 242.54 ms` (full eval pass, peak RSS `617.9 MB`) |
| **Structured Resume Extraction** | `nexteras_resume_extraction_benchmark` (`4` cases) | `schema_validity_rate`: **`1.0`** · `scalar_exact_match_accuracy`: **`1.0`** · `skill_f1`: **`1.0`** · `unsupported_extraction_count`: **`0`** |
| **Deterministic Eligibility Engine** | `nexteras_eligibility_edge_cases` (`8` cases) | `exact_outcome_accuracy`: **`1.0`** · `false_eligible_rate`: **`0.0`** · `false_ineligible_rate`: **`0.0`** · `explanation_traceability_rate`: **`1.0`** |
| **Opportunity Ranker** | `nexteras_ranking_benchmark` (`6` candidates → `3` ranked) | `precision@1`: **`1.0`** · `ndcg@3`: **`1.0`** · `eligibility_violations`: **`0`** · Scores: `[92.36, 63.38, 25.53]` |
| **Claim Verification (Lexical Fallback)** | `nexteras_verification_claims_benchmark` (`9` cases) | `accuracy`: **`0.7778`** · `false_supported_rate`: **`0.0`** (`contradicted=1.0`, `insufficient_evidence=1.0`, `supported=0.3333`) |
| **Claim Verification (Pretrained NLI)** | `cross-encoder/nli-deberta-v3-small` (`9` cases) | `accuracy`: **`0.8889`** · `false_supported_rate`: **`0.0`** (`supported=1.0`, `contradicted=1.0`, `insufficient_evidence=0.6667`, peak RSS `1207.7 MB`) |
| **Multilingual Zero-Shot Retrieval** | `paraphrase-multilingual-MiniLM-L12-v2` (`24` queries across `8` scripts) | Overall `R@1`: `0.50` / `R@3`: `0.7083` / `R@5`: `1.0` / `MRR@10`: `0.666`; strong on **`en`** (`1.0`), **`hinglish`** (`1.0`), **`hi`** (`0.6667`), while **`bn`**, **`kn`**, **`ml`**, **`ta`**, **`te`** (plus `gu`/`mr`) route through normalization/translation fallback (`EMPIRICALLY_WEAK_DIRECT_LOCALES`) |

---

## 11. Security, Fail-Closed Credit Protection & Observability

- **Olostep Credit Protection (Runbook):**
  - **Default OFF:** `OLOSTEP_ALLOWED=false` and `OLOSTEP_CRON_ENABLED=false` fail closed; database setting `'olostep_live_intelligence'` initializes to `is_enabled = FALSE`. Missing/unreachable PostgreSQL or Redis automatically blocks execution (`Provider Calls: 0`).
  - **Admin One-Shot Only:** Only authenticated `profiles.user_role == 'admin'` accounts see `[ LIVE WEB INTELLIGENCE ]` on `/opportunities`. Clicking **Enable & Fetch Once** requires confirmation, acquires the global DB partial unique index + Redis lock, enforces a 60s cooldown + 2-query / 12-result / 120s timeout bound, checks `OlostepClient._ensure_activated()` before cache lookup and every retry attempt, scrubs secrets from any `failure_reason`, and auto-resets `is_enabled = FALSE` in `finally`.
  - **Emergency Kill Switch:** Setting `OLOSTEP_ALLOWED=false` on Railway (`nexteras-api` + `nexteras-worker`) immediately blocks every provider request across all routes and background jobs.
- **API & App Security Boundaries:**
  - `SecurityHeadersMiddleware` sets `nosniff`, `X-Frame-Options: DENY`, strict `Referrer-Policy`, restrictive `Permissions-Policy`, HSTS in non-dev, and `Cache-Control: no-store` on PII/agent routes.
  - `validate_public_http_url` blocks `file://`, `javascript:`, localhost, `.local`, `.internal`, cloud metadata IPs (`169.254.169.254`), and private RFC1918 ranges; `sanitize_scraped_text` strips `<script>`, `<style>`, `<noscript>`, and `on*` event attributes.
- **PII & Secret Scrubbing (Sentry & PostHog):**
  - Backend (`observability.py`) suppresses `<500` `ProblemDetailError`, strips `authorization`/`cookie`/`x-api-key`/`x-olostep-secret` headers, stack local `vars`, tokens, emails, transcripts, and `master_content`/`tailored_content`; preserves only `user.id`.
  - Frontend (`sentry-scrub.ts` & `posthog.ts`) sets `sendDefaultPii: false`, respects DNT and `nexteras_analytics_consent` opt-out, disables PostHog autocapture & session recording (`mask_all_text: true`), and strips PII query parameters (`code`, `token_hash`, `otp`).

---

## 12. Infrastructure, Docker Containers & CI/CD

### Cloud Production Topology & Docker Images

| Component / Target | Details & Manifests |
| :--- | :--- |
| **Web Production (`Vercel`)** | `apps/web/vercel.json` (`pnpm --filter @opportunity-os/web build`), domain `nexteras.terrafluxapp.xyz`; zero `OLOSTEP_*` keys exposed to frontend |
| **API & Worker (`Railway` / `Cloud Run`)** | Deployed as `nexteras-api` (`api.nexteras.terrafluxapp.xyz`, `Dockerfile.api`) and `nexteras-worker` (`Dockerfile.worker`, healthcheck `python -m app.tasks.worker --healthcheck`), plus Redis; GCP manifests in [infra/cloudrun/](infra/cloudrun) |
| **Dockerfiles (`infra/docker/`)** | `Dockerfile.web` (`node:22-alpine` standalone); `Dockerfile.api` (`python:3.13-slim`, Chromium `--only-shell`, non-root `nexteras`); `Dockerfile.worker` (`python:3.13-slim`, CPU Torch + Chromium); `Dockerfile.ml` (`python:3.11-slim`, offline ML suite) |
| **Local Compose Stacks** | `docker-compose.yml` (`redis`, `api`, `worker`, `web` -> `supabase_network_opportunity-os`); `docker-compose.local.yml` (isolated PG17 `pgvector` port `54332` + Redis `6379`); `docker-compose.prod.yml` (resource limits + Redis AOF) |
| **GitHub Actions CI (`.github/workflows/`)** | `ci.yml` orchestrates `frontend-checks.yml` (type-check, ESLint, `node --test`, `next build`), `backend-checks.yml` (`ruff check`, `ruff format --check`, `mypy app`, `pytest tests/unit`, offline Python 3.12 ML CI), and `security-checks.yml` (`gitleaks/gitleaks-action@v2`) |

<details>
<summary><strong>Reconciled Environment Variables Reference (Backend Settings, Frontend, Worker & ML)</strong></summary>

| Group | Variables & Safe Defaults (`config.py` / `.env.example` / `apps/web`) |
| :--- | :--- |
| **Runtime & CORS** | `ENVIRONMENT=development`, `DEBUG=true`, `LOG_LEVEL=INFO`, `CORS_ORIGINS=http://localhost:3000`, `NEXT_PUBLIC_APP_URL`, `NEXT_PUBLIC_API_BASE_URL` |
| **Supabase & PG** | `NEXT_PUBLIC_SUPABASE_URL`, `NEXT_PUBLIC_SUPABASE_ANON_KEY`, `NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY`, `SUPABASE_URL`, `SUPABASE_ANON_KEY`, `SUPABASE_SERVICE_ROLE_KEY`, `SUPABASE_JWT_SECRET`, `SUPABASE_JWT_AUDIENCE=authenticated`, `SUPABASE_JWT_ISSUER`, `SUPABASE_JWKS_URL`, `SUPABASE_STORAGE_BUCKET=resumes`, `DATABASE_URL`, `DIRECT_URL` |
| **Redis, ARQ & Voice** | `REDIS_URL=redis://localhost:6379/0`, `ARQ_MAX_CONCURRENT_TASKS=1`, `ARQ_JOB_TIMEOUT_SECONDS=300`, `ARQ_MAX_TRIES=3`, `EMBEDDING_BACKFILL_BATCH_SIZE=20`, `VOICE_TICKET_TTL_SECONDS=30`, `VOICE_MAX_MESSAGE_BYTES=65536` |
| **Gemini AI** | `GEMINI_API_KEY`, `GEMINI_FALLBACK_API_KEYS`, `GEMINI_MODEL=gemini-3-flash-preview`, `GEMINI_FALLBACK_MODELS`, `GEMINI_EMBEDDING_MODEL=gemini-embedding-001`, `GEMINI_LIVE_MODEL=gemini-2.5-flash-native-audio-preview-12-2025`, `GEMINI_LIVE_WEBSOCKET_URL` (`v1beta` `BidiGenerateContent`) |
| **Olostep & Crustdata** | `OLOSTEP_API_KEY`, `OLOSTEP_WEBHOOK_SECRET`, `OLOSTEP_API_BASE_URL=https://api.olostep.com/v1`, `OLOSTEP_ALLOWED=false`, `OLOSTEP_CRON_ENABLED=false`, `OLOSTEP_MAX_QUERIES_PER_RUN=2`, `OLOSTEP_MAX_RESULTS_PER_RUN=12`, `OLOSTEP_MAX_RUN_DURATION_SECONDS=120`, `OLOSTEP_COOLDOWN_SECONDS=60`, `CRUSTDATA_API_KEY`, `CRUSTDATA_API_BASE_URL=https://api.crustdata.com`, `CRUSTDATA_API_VERSION=2025-11-01` |
| **Playwright & ML** | `PLAYWRIGHT_HEADLESS=true`, `PLAYWRIGHT_TIMEOUT_MS=30000`, `PLAYWRIGHT_SANDBOX_ALLOWED_HOSTS=localhost,127.0.0.1`, `SANDBOX_PORTAL_BASE_URL`, `ML_MODEL_ID=sentence-transformers/all-MiniLM-L6-v2`, `ENABLE_PRETRAINED_NLI=false`, `ML_MAX_LOADED_MODELS=1`, `TORCH_NUM_THREADS=4`, `RATE_LIMIT_REQUESTS_PER_MINUTE=60` |
| **n8n, Email & Obs.** | `N8N_WEBHOOK_BASE_URL`, `N8N_WORKFLOW_WEBHOOK_PATHS`, `WEBHOOK_HMAC_SECRET`, `WEBHOOK_HMAC_PREVIOUS_SECRET`, `WEBHOOK_REPLAY_WINDOW_SECONDS=300`, `N8N_SERVICE_TOKEN`, `N8N_SERVICE_TOKEN_PREVIOUS`, `UNSUBSCRIBE_SIGNING_SECRET`, `OUTBOX_DISPATCH_BATCH_SIZE=25`, `RESEND_API_KEY`, `SENTRY_DSN`, `POSTHOG_API_KEY`, `POSTHOG_HOST`, `NEXT_PUBLIC_SENTRY_DSN`, `NEXT_PUBLIC_SENTRY_ENVIRONMENT`, `NEXT_PUBLIC_POSTHOG_KEY`, `NEXT_PUBLIC_POSTHOG_HOST` |

</details>

---

## 13. Local Development & Quickstart

### Prerequisites
- `Node.js >= 20` (`.nvmrc`: `v24.18.0`) & `pnpm >= 9` (`pnpm@12.4.2`)
- `Python >= 3.12` (`.python-version`: `3.13.6`) & [`uv`](https://docs.astral.sh/uv/)
- Docker Desktop (for local PostgreSQL 17 + `pgvector` and Redis)

### Setup & Local Run

```bash
# 1. Clone and configure local environment
git clone https://github.com/sanjuskb/opportunity-os.git
cd opportunity-os
cp .env.example .env

# 2. Install JS workspace packages and Python API dependencies
pnpm install
cd apps/api && uv sync --extra dev --extra observability --extra automation && cd ../..

# 3. Start isolated local PostgreSQL 17 (port 54332) + Redis (port 6379)
docker compose -f docker-compose.local.yml up -d
cd apps/api && uv run python ../../scripts/dev/bootstrap_local_db.py && cd ../..

# 4. Launch services in separate terminals
pnpm --filter @opportunity-os/web dev                                        # http://localhost:3000
cd apps/api && uv run uvicorn app.main:app --reload --host 0.0.0.0 --port 8000 # http://localhost:8000
cd apps/api && uv run python -m app.tasks.worker                             # ARQ Background Worker
```

---

## 14. Automated Test Suites & Verification Matrix

| Suite | Exact Verification Command | Verified Count & Framework |
| :--- | :--- | :--- |
| **Workspace Type-Check & Lint** | `pnpm -r run type-check && pnpm -r run lint` | All 5 TS workspace projects pass (`tsc --noEmit` + `next lint`) |
| **API Client SDK Tests** | `pnpm --filter @opportunity-os/api-client test` | **`6` tests** via `node --test tests/api-client.test.ts` |
| **Frontend Web Tests & Build** | `pnpm --filter @opportunity-os/web test && pnpm --filter @opportunity-os/web build` | **`31` tests** across `6` `node:test` suites + **`38` App Router static/dynamic pages** built |
| **Backend Lint & Strict Typing** | `cd apps/api && uv run ruff check . && uv run ruff format --check . && uv run mypy app` | `All checks passed`, `122 files` formatted, `76` strict-typed source files |
| **Backend Unit Suite** | `cd apps/api && uv run pytest tests/unit -q` | **`149` unit tests** across `26` test modules (`asyncio_mode = auto`), incl. `test_olostep_control_security.py` |
| **Backend Live Postgres Suite** | `cd apps/api && uv run pytest tests/integration -q` | `34` tests across `15` modules (requires live PostgreSQL / Redis test instance) |
| **ML Offline & Full Suites** | `cd ml && HF_HUB_OFFLINE=1 PYTHONPATH=. pytest tests/test_extraction.py tests/test_multilingual.py tests/test_eligibility.py tests/test_verification.py -q` | **`16` fast offline CI tests**; **`32` total ML tests** across `10` files (`29` with `-m "not slow"`) |

---

## 15. Documentation Index, Team Ownership & License

### Key Engineering References
- **Architecture & ADRs:** [System Architecture](docs/architecture/system-architecture.md) · [Database Schema](docs/database/database-schema.md) · [API Spec](docs/api/endpoint-specification.md) · [ADRs 001–006](docs/decisions)
- **Agents, Voice & n8n:** [LangGraph Workflows](docs/agents/langgraph-workflows.md) · [Browser Execution](docs/agents/browser-execution.md) · [Voice Architecture](docs/voice/voice-architecture.md) · [n8n Inventory](docs/n8n/WORKFLOW_INVENTORY.md) · [n8n Readme](infra/n8n/README.md)
- **ML & Backend Modules:** [ML Submodule README](ml/README.md) · [Complete ML Engineering Report](ml/reports/NEXTERAS_COMPLETE_ML_ENGINEERING_REPORT.md) · [API Submodule README](apps/api/README.md)
- **Governance & Repo Health:** [Team Responsibilities](docs/team/team-responsibilities.md) · [Contributing](CONTRIBUTING.md) · [Security Policy](SECURITY.md) · [Changelog](CHANGELOG.md)

### Engineering Team (Team SyNtRax)

| Member | Core Ownership | Primary Workspace Focus |
| :--- | :--- | :--- |
| **Sanju** | Frontend Architecture, Three.js 3D UI, Voice Client, Career Passport UI & Full ML Model Selection, Training & Evaluation | `apps/web`, `packages/*`, `ml/` |
| **Ramaraju** | FastAPI Gateway, Database & Migrations, LangGraph State Machines, Olostep/Crustdata Integrations & Playwright Sandbox | `apps/api`, `supabase/`, `infra/` |
| **Shared Team (`Sanjeeth S`, `Nikhil N`, Core)** | Cross-Team API Contracts, n8n Automation, Observability, Security Audits & Cloud Deployment | Monorepo-wide integration & QA |

### License
Licensed under the [Apache License, Version 2.0](LICENSE).
