# NexteRaS — Final Target Architecture

> Status: Implemented Architecture Reference (Branch: `feat/nexteras-complete-architecture` off `origin/develop`)  
> Governance Note: n8n Cloud Pro runtime integration and DigiLocker/NAD government integrations are explicitly **deferred** and excluded from current runtime code paths. Production deployment to domain `x.xyz` is planned in [NEXTERAS_PRODUCTION_DEPLOYMENT_PLAN_X_XYZ.md](./NEXTERAS_PRODUCTION_DEPLOYMENT_PLAN_X_XYZ.md) and **not executed**.

## 1. End-to-End Platform Architecture

NexteRaS ("Opportunity OS") is a multilingual, voice-first AI Career Operating System for Indian students structured around the complete student journey:

`DISCOVER -> UNDERSTAND -> MATCH -> PREPARE -> APPROVE -> APPLY (SANDBOX / MANUAL REAL) -> VERIFY -> MONITOR -> IMPROVE`

```mermaid
flowchart LR
    U["Next.js 15 App Router UI (9 Languages + VoiceDrawer)"] -->|"JWT + REST / SSE / WS"| API["FastAPI Gateway (/api/v1)"]
    U -->|"Auth (OTP / PKCE OAuth) & Signed Resume Uploads"| SB["Hosted Supabase Auth + Storage"]
    API -->|"SQLAlchemy + asyncpg"| PG["PostgreSQL + pgvector (384-d MiniLM)"]
    API -->|"Queues & Rate Limits"| RD["Redis + ARQ Background Worker"]
    API -->|"Environment A Discovery"| OL["Olostep Search / Scrape / Map / Crawl / Batch / Monitor"]
    API -->|"Firmographics & Active Jobs"| CR["Crustdata /company/enrich & /job/search"]
    API -->|"AI Copilot & Bidi Audio"| GM["Google Gemini REST + Live WebSocket"]
    API -->|"Environment B Automation Only"| PW["LangGraph M01-M11 + Headless Chromium Sandbox"]
    RD -->|"Embeddings & Cron"| ML["all-MiniLM-L6-v2 / minilm-nexteras-v1"]
```

## 2. Strict Environment Isolation: Environment A vs. Environment B

| Dimension | Environment A — Real-World Intelligence | Environment B — Controlled Sandbox |
| --- | --- | --- |
| Purpose | Discover genuine external internships, jobs, fellowships & hackathons across India | Safe practice & demonstration of autonomous form filling, screenshots & approval gates |
| DB Invariant (`public.opportunities`) | `opportunity_environment = 'real'`, `is_simulated = FALSE`, `application_execution_mode = 'external_manual'` | `opportunity_environment = 'simulation'`, `is_simulated = TRUE`, `application_execution_mode = 'sandbox_autonomous'` |
| Primary Sources | Olostep (`/searches`, `/scrapes`, `/maps`, `/crawls`, `/batches`, `/answers`, `/monitors`) + Crustdata (`/job/search`, `/company/enrich`) + Direct Portal postings | Seeded fictional Sandbox Partners in `public.simulation_companies` (`Kaveri Cloud Labs`, `Nalanda AI & FinOps Labs`, `Deccan Robotics & Edge Systems`) |
| Application Mode | Human external apply via verified `source_url` (`Apply Externally` / official portal link) + tailored ATS resume PDF & manual tracking | Interactive Next.js `/sandbox/companies`, `/sandbox/companies/[slug]`, `/sandbox/apply/[slug]` portals + headless Playwright Chromium execution (`M10 -> M11 -> submit`) |
| Autonomous Browser Guard | **Hard Rejected (`HTTP 403`)** in `assert_sandbox_opportunity_allowed` | Strictly allowlisted to `PLAYWRIGHT_SANDBOX_ALLOWED_HOSTS` |

## 3. Subsystems & Service Modules

- **Frontend Monorepo (`apps/web`, `packages/api-client`, `packages/shared-types`):**
  - Role portals: Student (`/overview`, `/opportunities`, `/sandbox/companies`, `/career-passport`, `/resume`, `/applications`, `/interview`, `/analytics`, `/notifications`, `/voice-ai`), Company (`/company/*`), University (`/university/*`).
  - Bidirectional WebAudio (`pcm-capture-worklet.js` `AudioWorkletNode` with `ScriptProcessorNode` fallback) + `AudioStreamingService` + `VoiceDrawer`.
- **Backend FastAPI Service (`apps/api/app/`):**
  - Core domains: `profiles.py` (with verified RBAC `role_upgrade_requests`), `opportunities.py`, `eligibility.py`, `resumes.py` (with NLI claim grounding & ReportLab/FPDF2 PDF export), `intelligence.py`, `applications.py`, `approvals.py`, `voice.py`.
  - LangGraph M01-M11 orchestrator (`app/agents/orchestrator.py`) backed by `AsyncPostgresSaver` checkpointing.
- **ML & Vector Engine (`ml/src/` + `apps/api/app/ml/`):**
  - 384-dimensional `sentence-transformers/all-MiniLM-L6-v2` / local fine-tuned `minilm-nexteras-v1` bi-encoder (`embedding_minilm_384`), HNSW vector indexes on `opportunity_embeddings` and `student_embeddings`, deterministic rule eligibility gate, and guarded GBDT readiness threshold (`MIN_LABELED_SESSIONS_FOR_GBDT = 500`).
