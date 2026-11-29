# NexteRaS — Complete System Architecture Report

**Branch:** `feat/nexteras-complete-architecture`
**Lifecycle:** `DISCOVER -> UNDERSTAND -> MATCH -> PREPARE -> APPROVE -> APPLY -> VERIFY -> MONITOR -> IMPROVE`
**Verification Snapshot:** `2026-11-28T19:17:52Z` (`15/15` Chrome E2E stages + `10/10` negative/security/Hindi checks passing)

---

## 1. Executive Architectural Overview

NexteRaS (Opportunity OS) is a monorepo multi-agent, voice-first AI Career Operating System built across four primary runtime tiers:

1. **Frontend Client & SSR Gateway (`apps/web`)**: Next.js `15.2.1` App Router application (`34` compiled routes in production build) with Supabase SSR cookie verification in `apps/web/src/middleware.ts`, `PROTECTED_PREFIXES` (`15` protected route prefixes gated fail-closed when `NODE_ENV=production` or dev bypass disabled), TanStack Query hooks (`useOpportunityOs.ts`), and bidirectional Web Audio PCM streaming (`AudioStreamingService`).
2. **Backend API & LangGraph Orchestrator (`apps/api`)**: FastAPI (`0.1.0`) exposing `84` HTTP OpenAPI endpoints under `/api/v1/*` plus the WebSocket gateway `/api/v1/voice/stream`, async SQLAlchemy 2.0 ORM (`apps/api/app/models/entities.py`), Redis-backed fixed-window rate limiting and OWASP headers (`SecurityHeadersMiddleware`), LangGraph `StateGraph` (`AutonomousWorkflowState`), and an ephemeral Playwright sandbox runner (`apps/api/app/automation/playwright_runner.py`).
3. **ML Intelligence Subsystem (`ml/`)**: Standalone inference, verification, ranking, and multilingual processing package (`ml/src/`) backed by local `sentence-transformers/all-MiniLM-L6-v2` artifact (`ml/artifacts/minilm-nexteras-v1`, `384`-dimensional vectors) bridged into PostgreSQL `pgvector` HNSW indexes and NLI entailment verification (`EvidenceVerificationService`).
4. **Distributed Queue & Persistence Layer (`supabase/`, Docker PG17 + Redis)**:
   - **Local PostgreSQL 17 (`127.0.0.1:15432`)**: `36` `public` tables (`32` domain tables + `4` LangGraph checkpoint tables), `32` RLS-enabled tables, `65` `public` RLS policies, `4` `storage.objects` policies, extensions (`pgcrypto`, `plpgsql`, `uuid-ossp`, `vector`).
   - **Hosted Supabase PostgreSQL (`HOSTED_DATABASE_URL`)**: `32` `public` tables (`32` RLS-enabled, `65` `public` policies, `0` `storage.objects` policies requiring Dashboard SQL Editor execution as owner), private `resumes` storage bucket (`public: false`, HTTP `200`), extensions (`pg_stat_statements`, `pgcrypto`, `plpgsql`, `supabase_vault`, `uuid-ossp`, `vector`).
   - **Redis (`127.0.0.1:6379`) + ARQ Worker (`app.tasks.worker`)**: Asynchronous job processing (`process_uploaded_resume`, `run_olostep_research_job`, `sync_crustdata_company`, `aggregate_analytics_metrics`, `refresh_live_opportunities_and_monitors`, `check_opportunity_deadlines`) and atomic single-use voice WebSocket tickets.

---

## 2. Monorepo Module Topology

| Workspace Package / Directory | Purpose & Key Modules | Verification Evidence |
| :--- | :--- | :--- |
| `apps/web` | Next.js 15 App Router UI, SSR middleware, Supabase OAuth/password auth, Career Passport, Resume Studio, Sandbox Partner Portals (`/sandbox/apply/[slug]`), Agent Control Center, Voice Copilot Drawer, Interview Lab, Analytics | `pnpm -r type-check`, `pnpm -r lint` (`0` warnings/errors), `pnpm -r test` (`15 pass`), `pnpm --filter @opportunity-os/web build` (`34` routes) |
| `apps/api` | FastAPI gateway (`app/main.py`, `app/api/v1/{router,portals,sandbox,voice,ml,automation}.py`), domain services (`app/services/`), repositories (`app/repositories/`), LangGraph orchestrator (`app/agents/orchestrator.py`), Playwright sandbox (`app/automation/playwright_runner.py`), ARQ worker (`app/tasks/`) | `ruff` clean, `mypy` clean (`71` source files), `pytest tests\unit` (`104 passed`), `pytest tests\integration` (`31 passed, 1 skipped`) |
| `ml` | Inference, deterministic & parsed eligibility (`ml/src/eligibility/`), extraction (`ml/src/extraction/`), semantic matching (`ml/src/matching/`), ranking (`ml/src/ranking/`), NLI entailment verification (`ml/src/verification/`), multilingual (`ml/src/multilingual/`), integration adapters (`ml/src/integration/`) | `ml\.venv\Scripts\pytest.exe ml\tests -q` (`32 passed`) |
| `packages/shared-config` | Shared `APP_CONFIG` (brand `NexteRaS`, 9 supported languages, 5 MB resume upload ceiling) | Verified via workspace build & UI consumption |
| `packages/shared-types` | Shared TypeScript contracts (including `OAuthProviderId` & API DTO types) | Verified via `pnpm -r type-check` |
| `packages/api-client` | Shared typed frontend HTTP client | `pnpm -r test` (`6 pass, 0 fail`) |
| `supabase/migrations` | Canonical DDL ownership (`12` SQL migrations from `20261123000001_initial_schema.sql` to `20261128000002_canonical_passport_and_application_meta.sql`) | Verified across Local PG17 (`36` tables) and Hosted Supabase (`32` domain tables) |

---

## 3. Core Architectural Flows

```mermaid
flowchart LR
    U["Student / Company / University User"] -->|HTTPS + Supabase SSR Cookie| WEB["Next.js 15 App Router (apps/web)"]
    WEB -->|Bearer JWT / REST + SSE| API["FastAPI Gateway (apps/api)"]
    WEB -->|WebSocket + Single-Use Ticket| WS["Voice Gateway (/api/v1/voice/stream)"]
    API -->|SQLAlchemy 2.0 Async| PG["PostgreSQL 17 + pgvector (36 tables)"]
    API -->|Rate Limits / Enqueue / Tickets| REDIS["Redis (:6379)"]
    REDIS --> ARQ["ARQ Background Worker"]
    API -->|StateGraph + PostgresSaver| LG["LangGraph M01-M14 Pipeline"]
    LG -->|Pause at M11| HITL["Human Approval Gate"]
    HITL -->|Approved in Env B| PW["Playwright Ephemeral Chromium"]
    WS <-->|Bidi Audio / Tool Calls| GLIVE["Gemini Live & REST Fallback"]
    API -->|Env A Live Search| OLO["Olostep Search/Scrape + Crustdata"]
```

---

## 4. Non-Negotiable Environment Separation

NexteRaS strictly isolates real external opportunity intelligence from autonomous browser execution via schema-enforced invariants (`chk_opportunities_environment`, `chk_opportunities_env_sim_parity`, `chk_opportunities_execution_mode`):

- **Environment A (`opportunity_environment='real'`, `is_simulated=false`, `application_execution_mode='external_manual'`)**: Real-world external opportunities discovered via Olostep web intelligence and Crustdata company enrichment (`112` records in Local PG17; `0` real records in Hosted DB). Autonomous Playwright preparation is hard-blocked (`403 Forbidden` verified in `N06`).
- **Environment B (`opportunity_environment='simulation'`, `is_simulated=true`, `application_execution_mode='sandbox_autonomous'`)**: Three fictional partner companies (`simulation_companies`) and three sandbox internships hosted on `http://localhost:3000/sandbox/apply/[slug]`, strictly bounded by `PLAYWRIGHT_SANDBOX_ALLOWED_HOSTS=localhost,127.0.0.1`.

---

## 5. Deferred & Unconfigured Boundaries (Transparent Record)

- **n8n Runtime Workflows**: Intentionally deferred per scope (`docs/architecture/n8n/` retains planning specifications only; no live n8n workflows deployed).
- **External DigiLocker / NAD Bridge**: Intentionally deferred per scope (`university_verifications` PostgreSQL attestation fulfills credential verification without synthetic DigiLocker credentials).
- **External Email Delivery (`RESEND_API_KEY`) & GitHub OAuth Dashboard**: `.env` carries an invalid `RESEND_API_KEY` (Resend API returns HTTP `400 API key is invalid`), causing Hosted Supabase SMTP signup to fail with an honest UI error (zero dev OTP/token exposure). GitHub OAuth client ID misconfiguration resides in the external Supabase Dashboard; Google and LinkedIn (`linkedin_oidc`) are enabled.
- **External SaaS Telemetry Keys (`SENTRY_DSN`, `POSTHOG_API_KEY`)**: Both are unset in `.env` (`apps/api/app/core/config.py` defaults to `""`); product telemetry persists cleanly to `public.analytics_events`.
