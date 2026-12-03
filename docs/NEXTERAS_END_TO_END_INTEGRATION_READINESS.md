# NexteRaS — End-to-End Integration Readiness Audit

**Audit Date:** 2026-11-26  
**Audited Scope:** Full repository (`ml` working tree at `f14190d615e1db038384567fe27080a943b8eff2` plus read-only inspection of `origin/ramaraju`, `origin/develop`, `sanju`, and `main`)  
**Audit Mode:** Strictly read-only inspection and safe local verification (no code modifications, package installations, branch checkouts, commits, pushes, or database migrations executed)  
**Overall System Verdict:** **NOT VERIFIED END TO END — BLOCKED BY THREE UNMERGED SILO BRANCHES, DISCONNECTED FRONTEND MOCKS, MISSING CREDENTIALS/INFRASTRUCTURE, AND UNIMPLEMENTED EXTERNAL CONNECTORS / WORKER PIPELINES**

---

## 1. Executive Summary

NexteRaS has substantial, verified building blocks across three **diverged branches**, **none of which currently assemble into a working end-to-end system together**:

1. **Frontend UI (`sanju` / `origin/develop` / `ml`):** All 32 files under `apps/web/src/app` pass TypeScript (`tsc --noEmit`), Next.js ESLint (`0` warnings/errors), and `9/9` Node unit tests, **but 100% of interactive pages run strictly on local Zustand fixtures (`useMockStore` / `useAgentControlStore`) and `setTimeout` simulations**. Zero frontend components call FastAPI, Supabase Auth, `@opportunity-os/api-client`, or WebSockets.
2. **Backend Foundation (`origin/ramaraju` at `dafbb36`):** Contains async SQLAlchemy/Postgres repositories, Supabase JWT verification, RFC 7807 error handling, `/users/me*`, `/career-passport*`, `/opportunities*`, `/applications*`, `/agents/approvals*`, `/notifications*`, single-use voice WebSocket tickets, and hardened RLS/vector migrations (`20261126000001`–`000003`), **but** its `/eligibility/evaluate` endpoint is an explicit stub (`"Profile evaluation pending ML integration."`), its `WS /voice/stream` is an echo/control stub, `app/agents/`, `app/integrations/`, and `app/tasks/` are empty comments, and no `/resumes` routes exist.
3. **ML Subsystem & Bridge (`ml` at `f14190d`):** Contains real offline inference (`ml/src/` + fine-tuned `ml/artifacts/minilm-nexteras-v1`), FastAPI ML routes (`apps/api/app/api/v1/ml.py` + `app/ml/adapter.py`), a compiled LangGraph `StateGraph` (`ml/src/integration/langgraph_adapter.py`) with `M11` `interrupt()`/`Command(resume=...)` tests (`37/37` passed in `ml/.venv`), and `5/5` slim API tests (`apps/api/.venv`), **but** runs on top of the legacy 2-endpoint `apps/api/app/api/v1/router.py` stub (`GET /opportunities` returns `[]`), without `origin/ramaraju`'s PostgreSQL, auth, approvals, or applications layers.

Local infrastructure check also confirmed that **no `.env` file exists anywhere in the repo** (only `.env.example`), Docker Desktop daemon is not running, and PostgreSQL (`54322`), Supabase Gateway (`54321`), and Redis (`6379`) ports are offline.

---

## 2. Git State & Cross-Branch Topology Audit

| Branch / Ref | Full SHA | Status Relative to `origin` & `develop` | Key Contents |
|---|---|---|---|
| `ml` *(checked out)* | `f14190d615e1db038384567fe27080a943b8eff2` | Synced with `origin/ml`; branched off `origin/develop` (`bfea709`) | Complete `ml/` subsystem, trained `minilm-nexteras-v1` (disk artifact), `apps/api/app/api/v1/ml.py`, `20261125000001_add_minilm_384_embeddings.sql`, NexteRaS UI (`apps/web`). Missing `origin/ramaraju` `dafbb36` backend foundation. |
| `origin/ramaraju` | `dafbb366fa39a58ad81b8c3fd15c09bd2dba6937` | `1` commit ahead of local `ramaraju` (`2242d24`) | Async FastAPI DB/Auth/Voice/Approvals backend (`47` files changed, `+6037/-114` vs `2242d24`) + migrations `20261126000001`–`000003`. Missing NexteRaS UI rebrand (`13` commits) and missing entire `ml/` implementation. |
| `ramaraju` *(local)* | `2242d24d1a249abc85cde3d5986a2ad49bb066f7` | Behind `origin/ramaraju` (`dafbb36`) by 1 commit | Phase 5 architecture baseline only. |
| `origin/develop` | `bfea70995bdf2141a69a02b6dcedb173ffe34ff3` | `2` commits ahead of local `develop` (`52ffca3`); equal to `sanju` (`a8022a3` content) | NexteRaS rebranded UI (`#6`), 2-endpoint API stub (`GET /health`, `GET /opportunities -> []`), Phase 5 ML skeleton. |
| `develop` *(local)* | `52ffca3708411479b02d94bcb99d8ae7ed566767` | Behind `origin/develop` (`bfea709`) by 2 commits | Pre-rebranding frontend merge (`#4`). |
| `sanju` | `a8022a3771ab6045fd505b6c111ebeea34724a69` | Synced with `origin/sanju`; `git diff origin/develop..sanju` is empty | Frontend UI + NexteRaS branding. |
| `main` | `9cee065d9793cec25db919b2922a7294ff99f29c` | Synced with `origin/main` | Repo scaffold & branch protection template only (untouched production target). |

### Branch Conflict & Merge Surface (`ml..origin/ramaraju`)
Both `ml` (`f14190d`) and `origin/ramaraju` (`dafbb36`) independently modified shared integration files:
- `.env.example`, `.gitignore`, `README.md`, `docker-compose.yml`
- `apps/api/pyproject.toml`, `apps/api/uv.lock`, `apps/api/app/core/config.py`, `apps/api/app/api/v1/router.py`, `apps/api/app/schemas/common.py`
- Both added 384-dim `pgvector` support cleanly: `supabase/migrations/20261125000001_add_minilm_384_embeddings.sql` (`ml`) and `supabase/migrations/20261126000002_constraints_and_vector_alignment.sql` (`origin/ramaraju`) use idempotent `ADD COLUMN IF NOT EXISTS embedding_minilm_384 vector(384)`.

---

## 3. Master Classification Matrix (All 10 Integration Areas)

| # | Evaluation Area | Classification | Truthful Runtime Assessment |
|---|---|---|---|
| **1** | **Frontend-to-backend API connectivity** | **NOT IMPLEMENTED** *(active UI)* / **PARTIALLY WORKING** *(`api-client` draft)* | Every page under `apps/web/src/app` reads/writes `useMockStore` (`mockStore.ts`) or `useAgentControlStore`. `packages/api-client/src/index.ts` is unused across `apps/web/src` and has 4 endpoint/method mismatches against backend specs. |
| **2** | **Backend-to-ML service integration** | **TESTED** *(on isolated `ml` branch)* / **NOT IMPLEMENTED** *(on `origin/ramaraju` & `origin/develop`)* | `ml` wires `apps/api/app/ml/adapter.py` -> `NexteRaSMLService` (`ml/.venv`). `origin/ramaraju` returns a hardcoded eligibility stub. Virtualenvs are split (`apps/api/.venv` lacks `ml`/`torch`/`pyjwt`/`pgvector`; `ml/.venv` lacks `sqlalchemy`/`asyncpg`/`pyjwt`/`pgvector`). |
| **3** | **FastAPI endpoint availability & actual responses** | **PARTIALLY WORKING** | `ml` exposes 10 routes (`/health`, `/opportunities` returning `[]`, 7 `/ml/*`, `/eligibility/evaluate` unauthenticated stateless). `origin/ramaraju` implements 19 DB/JWT/Voice routes + `/eligibility/evaluate` stub, unverified locally without Postgres/Supabase. Neither branch has both sets. |
| **4** | **LangGraph agent workflow execution** | **TESTED** *(unit/in-memory on `ml`)* / **NOT IMPLEMENTED** *(in FastAPI & DB persistence)* | `ml/src/integration/langgraph_adapter.py` compiles a real 7-stage `StateGraph` (`MemorySaver`), passing pytest. `apps/api/app/agents/` is empty on all branches; FastAPI routes do not invoke or persist LangGraph threads. |
| **5** | **Human-in-the-loop approval & resume behavior** | **PARTIALLY WORKING** *(disjoint silos)* | `ml` proves `interrupt()` + `Command(resume=...)` in `MemorySaver`. `origin/ramaraju` provides atomic SQL approval updates (`ApprovalService.decide_approval`), but nothing creates `approval_requests` from agent workflows and deciding never resumes LangGraph or triggers Playwright. Frontend (`applications/page.tsx`, `useAgentControlStore.ts`) mutates local JS state only. |
| **6** | **Supabase schema & ML embedding compatibility** | **IMPLEMENTED** *(static SQL alignment)* / **BLOCKED** *(live DB unapplied & unpopulated)* | `20261123000001` (`vector(768)`), `20261125000001` / `20261126000002` (`vector(384)` dual-column HNSW), and `20261126000001`/`000003` (RLS/triggers) align cleanly in SQL files. No live Supabase/Postgres is running (`54322`/`54321` closed), migrations are unapplied, and `search_similar_by_vector` has no FastAPI caller. |
| **7** | **Gemini, Olostep & Crustdata integration status** | **PARTIALLY WORKING** *(Gemini REST adapters on `ml`)* / **BLOCKED** *(no API keys)* / **NOT IMPLEMENTED** *(Olostep, Crustdata, Gemini Live WS)* | `GeminiStructuredLLMBackend` & `GeminiTranslationFallbackBackend` exist on `ml` (`GEMINI_API_KEY` unset -> falls back deterministically). Olostep HTTP client, Crustdata HTTP client, and Gemini Live audio proxy do not exist anywhere (`apps/api/app/integrations/__init__.py` is a comment). |
| **8** | **Redis & background job readiness** | **PARTIALLY WORKING** *(Voice tickets on `origin/ramaraju`)* / **NOT IMPLEMENTED** *(ARQ worker & queues)* / **BLOCKED** *(Redis offline)* | `origin/ramaraju` uses Redis (`VoiceTicketStore` with dev in-memory fallback). `app/tasks/` is empty (`Dockerfile.worker` runs non-existent `app.tasks.worker`), `arq` is absent from `pyproject.toml` on all branches, and local port `6379` is offline. |
| **9** | **Authentication, student profile & resume upload flows** | **PARTIALLY WORKING** *(JWT/profile backend on `origin/ramaraju`; PDF text extractor on `ml`)* / **NOT IMPLEMENTED** *(UI Auth, `/resumes` API, multipart file upload)* | Frontend `login`/`register`/`onboarding` use `setTimeout` + `useMockStore`; no `@supabase/supabase-js` or `<input type="file">` exists. `origin/ramaraju` implements JWT verification + profile/passport DB APIs + `ResumeRepository` ORM, **but** zero `/api/v1/resumes*` endpoints exist on any branch. |
| **10** | **Opportunity discovery, matching, ranking & application workflows** | **TESTED** *(offline ML core on `ml`)* / **PARTIALLY WORKING** *(DB CRUD on `origin/ramaraju`)* / **NOT IMPLEMENTED** *(ingestion scraper, resume tailoring API, Playwright form submission, supervised LTR)* | `ml` core pipeline (`minilm-nexteras-v1`, deterministic rules, ranker, NLI guard) passes `37/37` Python tests offline. Live external discovery, vector retrieval endpoint, tailored PDF generation, and isolated Playwright portal execution are unimplemented; `applyToOpportunity` on frontend updates mock array only. |

---

## 4. Detailed Findings Across the 10 Integration Areas

### 1. Frontend-to-Backend API Connectivity — **NOT IMPLEMENTED** (App) / **PARTIALLY WORKING** (`api-client`)
- **What Exists:**
  - Next.js 15 workspace (`apps/web/package.json`) renders 32 files under `apps/web/src/app/**` with clean Tailwind styling, Agent Control Center, 3D hero/campus (`Three.js`), and multi-role dashboards.
  - Typed wrapper `packages/api-client/src/index.ts` (`OpportunityApiClient`, 63 lines) uses `fetch(`${this.baseUrl}${endpoint}`)` defaulting `baseUrl = '/api/v1'`.
- **Verified Reality & Gaps:**
  - Zero files inside `apps/web/src/` import `@opportunity-os/api-client`, `@supabase/*`, or read `process.env.NEXT_PUBLIC_API_BASE_URL` / `NEXT_PUBLIC_SUPABASE_URL` / `NEXT_PUBLIC_SUPABASE_ANON_KEY`.
  - No `next.config.ts` rewrite proxies `/api/v1/*` to `localhost:8000` (defaults cleanly only if `NEXT_PUBLIC_API_BASE_URL` is passed explicitly, which nothing reads).
  - `@tanstack/react-query` documented in `docs/architecture/FRONTEND_API_INTEGRATION_SPEC.md` is not present in `apps/web/package.json`.
  - **Contract Drift in `packages/api-client/src/index.ts` vs `origin/ramaraju` & `ml`:**

| `OpportunityApiClient` Method (`packages/api-client`) | Calls Route | Actual Backend Route (`origin/ramaraju` / `ml`) | Mismatch Impact |
|---|---|---|---|
| `getProfile()` | `GET /users/me/profile` | `GET /api/v1/users/me` + `GET /users/me/student-profile` (`origin/ramaraju`) | `404 Not Found` |
| `discoverOpportunities(q)` | `GET /opportunities/discover?q=...` | `GET /api/v1/opportunities?q=...` or `POST /api/v1/opportunities/discover` | `405 Method Not Allowed` |
| `checkEligibility(opportunityId)` | `GET /eligibility/evaluate/{opportunityId}` | `POST /api/v1/eligibility/evaluate` (differs in body too: `{ opportunity_id }` on `origin/ramaraju` vs `{ student, opportunity }` on `ml`) | `405 Method Not Allowed` + schema mismatch |
| `approveAction(approvalId, approved)` | `POST /agents/approval/{id}` | `POST /api/v1/agents/approvals/{id}/decision` (`origin/ramaraju`) | `404 Not Found` |

### 2. Backend-to-ML Service Integration — **TESTED** (`ml` branch) / **NOT IMPLEMENTED** (`origin/ramaraju`, `origin/develop`)
- **What Works (`ml` branch):**
  - `apps/api/app/ml/adapter.py` safely isolates `ml.src.integration.fastapi_adapter.NexteRaSMLService` via `is_ml_subsystem_available()` so slim API containers degrade cleanly to HTTP `503` instead of crashing on missing `torch` / `sentence_transformers` / `langgraph`.
  - `NexteRaSMLService.from_env()` loads `ml/artifacts/minilm-nexteras-v1` when present on disk (`90.86 MB` `model.safetensors` verified present locally).
- **What Is Missing / Disconnected:**
  - `origin/ramaraju` (`dafbb36`) does **not** contain `apps/api/app/ml/adapter.py`, `apps/api/app/api/v1/ml.py`, `apps/api/app/schemas/ml.py`, or `ml/src/`; its `/api/v1/eligibility/evaluate` route returns static `is_eligible=False, score=0.0, reasons=["Profile evaluation pending ML integration."]`.
  - **Virtualenv Dependency Split & Static Typing Footgun:**
    - `apps/api/.venv` (Python `3.13.6`) has `fastapi`, `sqlalchemy`, `asyncpg`, `redis`, **no** `pyjwt`, `pgvector`, `langgraph`, `torch`, `sentence_transformers`, `pymupdf`, `playwright`, `arq`.
    - `ml/.venv` (Python `3.11.16`) has `torch`, `sentence_transformers`, `langgraph`, `google`, `pymupdf`, `fastapi`, **no** `sqlalchemy`, `asyncpg`, `pyjwt`, `pgvector`, `playwright`, `arq`.
    - Running `mypy` from `apps/api` (`cd apps/api && .venv\Scripts\mypy.exe app`) passes (`0` errors in `21` files), **but** running `mypy` from repo root traces lazy imports into `ml/src/` and fails with **10 strict typing errors** across `ml/src/infrastructure/runtime.py:69`, `ml/src/extraction/extractor.py:159`, and `ml/src/verification/verifier.py:36,37,55,64,83,84`.

### 3. FastAPI Endpoint Availability & Actual Responses — **PARTIALLY WORKING**
- **Probed Locally on Current Working Tree (`ml` branch via FastAPI `TestClient`):**
  - Active routes (`10` total): `/api/v1/health`, `/api/v1/opportunities`, `/api/v1/ml/health`, `/api/v1/ml/extract-resume`, `/api/v1/ml/multilingual/understand`, `/api/v1/ml/semantic-match`, `/api/v1/ml/rank-opportunities`, `/api/v1/ml/verify-evidence`, `/api/v1/ml/recommend-pipeline`, `/api/v1/eligibility/evaluate`.
  - In `ml/.venv`: `GET /api/v1/health` -> `200`, `GET /api/v1/opportunities` -> `200 []` (**stub**), `GET /api/v1/ml/health` -> `200` (`ml_available: true`, `using_finetuned_semantic_checkpoint: true`). `POST /api/v1/ml/recommend-pipeline` & `/api/v1/eligibility/evaluate` pass real inference tests (`test_langgraph_and_api_e2e.py`, `test_ml_routes.py`).
  - In slim `apps/api/.venv` (no `ml` installed): `GET /api/v1/ml/health` -> `200` (`status: "degraded_api_only", ml_available: false`); `POST /api/v1/ml/extract-resume` -> `503` (`type: "urn:problem:ml_subsystem_unavailable"`).
- **Inspected on `origin/ramaraju` (`dafbb36`):**
  - Exposes `19` routes (`health`, `users/me*` `GET`/`PUT`, `users/me/student-profile` `GET`/`PUT`, `career-passport*` `GET`/`POST`/`DELETE`, `opportunities*` `GET`/`POST`, `applications*` `GET`/`POST`/`PATCH`/`DELETE`, `agents/approvals*` `GET`/`POST`, `notifications*` `GET`/`PATCH`, `voice/tickets` `POST`, `voice/stream` `WS`, `eligibility/evaluate` stub).
  - `/api/v1/resumes*`, `/api/v1/eligibility/gap-analysis/{id}`, company recruiter endpoints, and university verification endpoints do **not** exist on either branch.

### 4. LangGraph Agent Workflow Execution — **TESTED** (In-Memory on `ml`) / **NOT IMPLEMENTED** (Backend & DB)
- `ml/src/integration/langgraph_adapter.py` builds a compiled 7-node LangGraph `StateGraph` (`PERCEIVE -> REASON -> PLAN -> DELEGATE_VERIFY -> M11_APPROVAL_GATE -> ACT -> EVALUATE_ADAPT`) executing `NexteRaSMLService` nodes.
- Verified in `ml/tests/test_langgraph_and_api_e2e.py` using LangGraph's in-memory `MemorySaver`.
- **Gaps:** `apps/api/app/agents/__init__.py` contains only a comment (`# LangGraph agents`) on both `ml` and `origin/ramaraju`. `POST /api/v1/ml/recommend-pipeline` runs imperative Python calls rather than starting/checkpointing a persistent LangGraph thread (`PostgresSaver` or `RedisSaver` is not implemented). Frontend `AgentControlCenter` (`useAgentControlStore.ts` + `agentData.ts`) animates static 14-node UI mocks with `setTimeout`.

### 5. Human-in-the-Loop Approval & Resume Behavior — **PARTIALLY WORKING** (Siloed Across 3 Layers)
- **`ml` Layer (`langgraph_adapter.py`):** Calls `langgraph.types.interrupt(...)` at `m11_approval_gate_node` and halts cleanly before `ACT`; `Command(resume={"approved": True})` produces a dry-run receipt `DRY_RUN_APPROVED_FOR_<id>`, and `approved: False` enters `ACT_BLOCKED`. Never writes to DB or launches a browser.
- **`origin/ramaraju` Layer (`apps/api/app/services/approvals.py`):** Atomic SQL `ApprovalService.decide_approval` transitions pending `approval_requests`, updates `applications` status to `approved` or `drafting`, and inserts a `notifications` row. However:
  1. No endpoint or worker currently inserts rows into `public.approval_requests`.
  2. Approving via `POST /api/v1/agents/approvals/{id}/decision` explicitly comments *"Never executes external actions"* — it does **not** resume any LangGraph graph or enqueue Playwright execution.
- **Frontend Layer (`applications/page.tsx`, `useAgentControlStore.ts`):** *"Approve & Dispatch"* updates local `applications` status directly to `'submitted'` or simulates a 3-second timeout to mock `AgentControl` events without calling any API.

### 6. Supabase Schema & ML Embedding Compatibility — **IMPLEMENTED** (Static SQL) / **BLOCKED** (Runtime)
- Initial schema `supabase/migrations/20261123000001_initial_schema.sql` created 25 tables with `opportunity_embeddings.embedding vector(768)` (for Gemini `text-embedding-004`).
- Both `ml` (`20261125000001_add_minilm_384_embeddings.sql`) and `origin/ramaraju` (`20261126000002_constraints_and_vector_alignment.sql`) independently converged on identical, idempotent dual-vector DDL: `ADD COLUMN IF NOT EXISTS embedding_minilm_384 vector(384)` + `embedding_model_id` + `embedding_model_version` + partial HNSW cosine index `idx_embeddings_minilm_384_hnsw`.
- `origin/ramaraju` also added `20261126000001_harden_rls_and_auth_trigger.sql` and `20261126000003_security_audit_remediation.sql` (closing RLS gaps, securing `handle_new_user()`, adding unique constraints on `applications(user_id, opportunity_id)` and `opportunity_eligibility(opportunity_id)`).
- **Gaps & Blockers:**
  - `origin/ramaraju`'s `OpportunityRepository.search_similar_by_vector()` exists in repository code (`repositories/opportunities.py`), **but** is never invoked by any FastAPI service/endpoint, and no worker or script generates `embedding_minilm_384` or `embedding` rows for seeded/ingested opportunities.
  - `supabase` CLI is not installed on the local machine; Docker Desktop daemon is offline; local Postgres `54322` is unreachable (`TcpTestSucceeded: False`), so **zero migrations have been executed against a live database**.
  - On `ml`, root `docker-compose.yml` still points Postgres `./supabase/migrations` at raw `pgvector/pgvector:pg16` (lacks `auth.users`), whereas `origin/ramaraju` updated `docker-compose.yml` to expect `supabase start` via `host.docker.internal:54322`.

### 7. Gemini, Olostep & Crustdata Integration Status — **PARTIALLY WORKING** / **BLOCKED** / **NOT IMPLEMENTED**
- **Google Gemini:**
  - *LLM JSON Resume Extraction & Translation Fallback:* **PARTIALLY WORKING** / **BLOCKED** — Implemented via direct `httpx` REST calls in `ml/src/integration/gemini_backends.py` (`GeminiStructuredLLMBackend`, `GeminiTranslationFallbackBackend`), unit-tested against fake/mocked backends. Blocked from live execution because `GEMINI_API_KEY` is unset (no `.env` file). Deterministic extraction remains active when key is missing.
  - *Gemini Live Bidirectional Audio (`Voice` Gateway):* **NOT IMPLEMENTED** — `origin/ramaraju` `WS /api/v1/voice/stream` only validates tickets and acknowledges binary/JSON frames locally; it does not connect to `GEMINI_LIVE_WEBSOCKET_URL`, run ASR/TTS, or invoke backend career tools. Frontend `VoiceDrawer.tsx` plays scripted timeouts in 7 languages.
- **Olostep & Crustdata:** **NOT IMPLEMENTED** & **BLOCKED**
  - Zero client adapters exist in `apps/api/app/integrations/` (`__init__.py` is an empty comment across all branches).
  - Neither `OLOSTEP_API_KEY` nor `CRUSTDATA_API_KEY` is configured.
  - Only static `seed.sql` / `MOCK_OPPORTUNITIES` reference `'olostep'` and `'crustdata'` as provider metadata strings.

### 8. Redis & Background Job Readiness — **PARTIALLY WORKING** / **NOT IMPLEMENTED** / **BLOCKED**
- `origin/ramaraju` uses `redis.asyncio.Redis` for atomic `VoiceTicketStore` 30-second WebSocket tickets (with non-production memory fallback in development, and fail-closed production check).
- **Gaps:**
  - `apps/api/app/tasks/` contains only `# Background tasks (ARQ / Celery)` on all branches.
  - `infra/docker/Dockerfile.worker` invokes `uv run python -m app.tasks.worker`, which **will crash immediately with `ModuleNotFoundError`** because `app/tasks/worker.py` does not exist.
  - `arq` is missing from `apps/api/pyproject.toml` on every branch (`ml`, `origin/ramaraju`, `origin/develop`).
  - `ml` routes (`/ml/*`) do not connect to Redis or offload heavy model batch jobs.
  - Local Redis port `6379` is closed (`TcpTestSucceeded: False`).

### 9. Authentication, Student Profile & Resume Upload Flows — **PARTIALLY WORKING** / **BLOCKED**
- **Authentication:**
  - *Backend (`origin/ramaraju`):* **TESTED** — `SupabaseJWTVerifier` supports `HS256` (`SUPABASE_JWT_SECRET`) and JWKS (`ES256`/`RS256` via `SUPABASE_URL`), derives identity strictly from verified JWT `sub`, and enforces `"authenticated"` Supabase role across protected routes (`test_auth_jwt.py`, `test_protected_routes_and_voice.py`).
  - *Frontend (`apps/web`):* **NOT IMPLEMENTED** — `/login`, `/register`, `/forgot-password`, and `/role-selection` do not integrate Supabase Auth; they accept any text, set client Zustand state (`userRole`), and route after a 600ms `setTimeout`.
- **Student Profile & Career Passport:**
  - *Backend (`origin/ramaraju`):* Real SQLAlchemy/Postgres endpoints (`GET/PUT /users/me`, `GET/PUT /users/me/student-profile`, `GET/POST/DELETE /career-passport*`), awaiting live DB execution (`test_task2_profile_passport_opportunities.py` skips without live Postgres). Note `university/verification` and `company/*` roles have **no** dedicated RBAC claims or API endpoints yet.
- **Resume Upload & Tailoring Flow:**
  - *ML Library (`ml`):* `ResumeExtractionService.extract_from_file()` parses `.txt`, `.md`, `.json`, and `.pdf` (via `pymupdf`) with file size/extension validation.
  - *HTTP API & Frontend:* **NOT IMPLEMENTED** — Neither `ml` nor `origin/ramaraju` exposes `POST /api/v1/resumes/upload` (`UploadFile`), `GET /api/v1/resumes`, `POST /api/v1/resumes/{id}/tailor`, or `GET /api/v1/resumes/{id}/pdf` (even though `public.resumes` / `resume_versions` / `resume_customizations` SQL tables and `ResumeRepository` exist on `origin/ramaraju`). Frontend `/resume` and `Phase5IntegrationSurface` have no `<input type="file">`.

### 10. Opportunity Discovery, Matching, Ranking & Application Workflows — **TESTED** (Offline ML) / **PARTIALLY WORKING** (API/DB) / **BLOCKED** (E2E)
- **ML Discovery/Matching/Ranking/NLI Core (`ml`):** Verified locally with real inference in `ml/.venv` (`37/37` passed in `95.67s`): deterministic eligibility rules (`engine.py` + `parser.py`), CPU fine-tuned `minilm-nexteras-v1` semantic matcher, `paraphrase-multilingual-MiniLM-L12-v2` 8-locale routing, weighted ranker (`baseline_ranker.py`), and `nli-deberta-v3-small` advisory evidence verifier (`verifier.py`). Supervised LTR ranker (`supervised_pipeline.py`) explicitly remains blocked at `pending_user_interaction_data` until `>= 500` real interaction logs are collected.
- **Backend Opportunity & Application Flow (`origin/ramaraju`):** Cursor-paginated SQL queries and application state-machine (`discovered -> saved -> evaluating -> eligible -> drafting -> ready_for_review` vs privileged `approved -> submitted`) are coded + covered by live-skipping DB integration tests, **but**:
  - `POST /api/v1/opportunities/discover` executes plain PostgreSQL `ILIKE` filtering — **no** Olostep/Crustdata ingestion, **no** vector embedding similarity search, and **no** deterministic eligibility evaluation.
  - Automated Playwright form fill (`M12`) and Supabase Storage screenshot logging into `browser_execution_logs` are completely **NOT IMPLEMENTED** across all branches (`playwright` is absent from installed venvs).

---

## 5. Safe Local Test & Probe Results Observed in This Audit

Every check below ran strictly read-only against the current workspace (`ml` branch at `f14190d` + read-only `git show` of `origin/ramaraju` `dafbb36`):

| Check Command | Environment | Result | Exact Scope & Caveats |
|---|---|---|---|
| `pnpm --filter @opportunity-os/web type-check` | Node `v24.18.0` | **PASSED (`0` errors)** | Static TypeScript verification over `apps/web` (`mockStore` types cleanly). |
| `pnpm --filter @opportunity-os/web lint` | Next.js `15.2.1` ESLint | **PASSED (`0` warnings/errors)** | Static lint across frontend routes and components. |
| `pnpm --filter @opportunity-os/web test` | Node `--test` | **PASSED (`9/9` passed)** | Verifies UI tokens, branding, and mock fixture shapes (`students.ts`, `opportunities.ts`). Does not test real backend integration. |
| `apps/api/.venv/Scripts/python.exe -m pytest apps/api/tests -v` | Python `3.13.6` (slim API venv) | **PASSED (`5/5` passed, `2.08s`)** | Uses `TestClient` + monkeypatched/stub ML service in `test_ml_routes.py`; proves 503 degradation cleanly. |
| `ml/.venv/Scripts/python.exe -m pytest apps/api/tests ml/tests -v --tb=short` | Python `3.11.16` (ML venv) | **PASSED (`37/37` passed, `95.67s`)** | Runs all unit/integration tests + `@pytest.mark.slow` real MiniLM/multilingual/NLI inference + LangGraph `MemorySaver` interrupt/resume. **Offline & synthetic datasets only**; skips live Supabase/Gemini/Postgres/Redis. |
| `apps/api/.venv/Scripts/ruff.exe check apps/api` | `apps/api/.venv` | **PASSED** | Lint clean on `ml` `apps/api`. |
| `cd apps/api && .venv\Scripts\mypy.exe app` | `apps/api/.venv` | **PASSED (`21` files)** | Note: when `mypy` runs from repo root (`apps/api/app`), lazy imports follow into `ml/src/` and fail with **10 strict errors in 3 `ml/src/` files**. |
| `TestClient` live probe on `ml` (`apps/api/.venv` & `ml/.venv`) | Local in-process HTTP | **Verified `200`/`503`** | Observed `/api/v1/opportunities -> []` stub on `ml`, `/ml/health -> 200`, and `/ml/extract-resume -> 503` when `ml.src` absent. |
| `origin/ramaraju` live integration tests *(inspected via `git show`)* | Static inspection only | **CANNOT RUN LIVE LOCALLY** | `test_repositories_live.py`, `test_task2...`, and `test_task3...` guard with `_ensure_live_db()` and `pytest.skip(...)` when Postgres (`54322`) is unavailable; `test_protected_routes_and_voice.py` overrides `get_jwt_verifier` & uses `_FakeAsyncRedis`. |
| Local Services Probe (`Test-NetConnection` / `docker ps`) | Windows host | **ALL OFFLINE** | Ports `54322` (Postgres), `54321` (Supabase), `6379` (Redis) closed; Docker Desktop pipe unavailable; zero `.env` / `.env.local` files exist. |

---

## 6. Required Credentials, Environment Variables & Dependencies

### A. Required Environment Variables Missing Today (`.env` / `apps/web/.env.local`)
1. **Supabase & Database (Hard Blocker for Auth, Persistence, Storage & Vector Search):**
   - `NEXT_PUBLIC_SUPABASE_URL`, `NEXT_PUBLIC_SUPABASE_ANON_KEY`, `SUPABASE_SERVICE_ROLE_KEY`, `SUPABASE_JWT_SECRET`
   - `DATABASE_URL` (`postgresql+asyncpg://...`), `DIRECT_URL`
2. **External AI & Discovery Providers (Hard Blocker for Live Ingestion, Voice & Hybrid Extraction):**
   - `GEMINI_API_KEY`, `GEMINI_MODEL`, `GEMINI_EMBEDDING_MODEL`, `GEMINI_LIVE_WEBSOCKET_URL`
   - `OLOSTEP_API_KEY`, `CRUSTDATA_API_KEY`
3. **Runtime, Frontend & Worker Wiring:**
   - `REDIS_URL`, `NEXT_PUBLIC_API_BASE_URL` (e.g., `http://localhost:8000/api/v1`), `CORS_ORIGINS`
   - `ML_MATCHING_MODEL_PATH=ml/artifacts/minilm-nexteras-v1`, `HF_HOME`, `TORCH_NUM_THREADS`, `ML_MAX_LOADED_MODELS`
   - *Optional offline fallback flags cleanly active without keys:* deterministic resume parsing (`ENABLE_PRETRAINED_NLI=false`), MiniLM 384-dim embeddings offline.

### B. Missing Package & Runtime Consolidation
- Unify `apps/api/pyproject.toml` into one full-stack backend+ML environment (or deploy dedicated `ml` worker service alongside `apps/api`) combining: `sqlalchemy[asyncio]`, `asyncpg`, `pyjwt[crypto]`, `pgvector`, `redis`, `langgraph`, `google-genai`, `torch`, `sentence-transformers`, `pymupdf`, `arq`, and `playwright`.
- Add `@supabase/supabase-js`, `@supabase/ssr`, and `@tanstack/react-query` (or clean `fetch` client hooks) to `apps/web/package.json`.

---

## 7. Critical Blockers Preventing a Complete Working Demo

1. **P0 — Three-Way Branch Silo (`origin/develop` vs `origin/ramaraju` vs `ml`):** Frontend NexteRaS branding/UI lives on `origin/develop`, real Postgres/JWT/Approvals backend lives on `origin/ramaraju`, and real ML/LangGraph lives on `ml`. No single branch can run Frontend + Backend + ML + DB together today.
2. **P0 — Frontend Disconnected from Backend & Supabase Auth (`useMockStore` Only):** None of the 32 Next.js routes or `VoiceDrawer` / `AgentControlCenter` call FastAPI or Supabase; `/login` accepts fake credentials; `/applications` switches status locally without backend persistence.
3. **P0 — Live Database, Auth & Env Credentials Absent Locally:** Zero `.env` files exist; Docker Desktop & Supabase CLI Postgres/GoTrue/Redis are offline; none of the 5 SQL migrations (`20261123000001`, `20261125000001`, `20261126000001`–`000003`) are applied.
4. **P0 — Stubbed `/eligibility/evaluate`, Unwired `vector(384)` Queries, & Missing Resume Upload Route:** Even after merging `ml` + `origin/ramaraju`, `origin/ramaraju`'s `POST /api/v1/eligibility/evaluate` is a placeholder, `OpportunityRepository.search_similar_by_vector` has no caller or embedding backfill script, and FastAPI has no file upload (`POST /api/v1/resumes/upload`) or resume tailoring endpoint.
5. **P1 — Broken Human-in-the-Loop / Worker / External Execution Chain:** Approval decisions in DB (`ApprovalService`) never resume a LangGraph workflow (`PostgresSaver` checkpoint missing) and never trigger Playwright sandbox execution (`app/tasks/worker.py` & `app/integrations/playwright` do not exist).
6. **P1 — Unimplemented External Connectors & Voice Proxy:** Olostep search/scrape, Crustdata enrichment, and Gemini Live WebSocket relay inside `apps/api` do not exist (`apps/api/app/agents/`, `integrations/`, `tasks/` are empty placeholders).

---

## 8. Shortest Practical Sequence to Make NexteRaS Demo-Ready

Follow this strict order to eliminate integration rework and unblock a real, honest live demo cleanly:

### Phase 1 — Branch Consolidation & Environment Unification (Immediate Prerequisite)
1. **Sync & Merge into `develop`:** Fast-forward local `develop` to `origin/develop` (`bfea709`), merge `origin/ramaraju` (`dafbb36`) into `develop`, and merge `ml` (`f14190d`) into `develop` (resolving `apps/api/app/api/v1/router.py`, `core/config.py`, `pyproject.toml`, and `docker-compose.yml` so both DB/JWT/Approvals AND `/ml/*` routers coexist cleanly).
2. **Consolidate Python Dependencies & Typing:** Keep `ml` extras cleanly resolvable in `apps/api/pyproject.toml` (adding `arq` and keeping `pyjwt`, `pgvector`, `sqlalchemy[asyncio]`), and fix the 10 `mypy --strict` errors in `ml/src/` (or scope `mypy` exclusions) so repo-wide CI passes.
3. **Provision `.env` & Supabase + Redis Runtime:** Start local `supabase start` (or configure hosted Supabase project URL/anon/service/JWT keys) + local Redis (`6379`) and run all 5 SQL migrations (`20261123000001` through `20261126000003`) once cleanly, then seed `seed.sql` + initial `384`-dim embeddings via `minilm-nexteras-v1`.

### Phase 2 — Wire Backend ML + DB + Resume Upload Endpoints
4. **Replace Stubs in `origin/ramaraju`'s Router:**
   - Wire `POST /api/v1/eligibility/evaluate` to fetch authenticated `student_profiles` + `career_passports` + `opportunities` from Postgres and score them using `NexteRaSMLService.evaluate_eligibility_for_api()`.
   - Wire `POST /api/v1/opportunities/discover` to embed the student query with `minilm-nexteras-v1`, query `OpportunityRepository.search_similar_by_vector(..., model_column="embedding_minilm_384")`, hard-filter eligibility, and return ranked scored items.
5. **Add Missing Resume Upload & Tailor API Routes:** Expose `POST /api/v1/resumes/upload` (`UploadFile` -> `ResumeExtractionService.extract_from_file()` -> persist to `public.resumes` + populate `career_passports`) and `POST /api/v1/resumes/{id}/tailor` (calling `EvidenceVerificationService` + optional Gemini).
6. **Connect LangGraph M11 Gate to DB `approval_requests`:** Add an API endpoint (e.g., `POST /api/v1/agents/workflows/prepare-application`) that runs `build_nexteras_career_workflow` up to the `M11` interrupt and inserts a real `pending` row in `public.approval_requests`, and have `ApprovalService.decide_approval` transition + record an execution audit entry.

### Phase 3 — Connect Frontend UI to Real Backend & Auth (Retire `mockStore` on Live Routes)
7. **Fix & Adopt `@opportunity-os/api-client`:** Reconcile `packages/api-client/src/index.ts` URLs/verbs (`/users/me`, `GET /opportunities`, `POST /eligibility/evaluate`, `POST /agents/approvals/{id}/decision`, `/resumes/upload`) and add `NEXT_PUBLIC_API_BASE_URL` + Supabase JWT injection.
8. **Wire Real Auth & Key Student Loop First:** Replace `setTimeout` handlers on `/login`, `/register`, `/onboarding`, `/resume` (real `<input type="file">`), `/opportunities` + `/opportunities/[id]`, and `/applications` (`Approve & Dispatch` hitting `/agents/approvals/{id}/decision`), keeping an explicit opt-in demo fixture toggle only where Company/University portals or Olostep/Crustdata remain offline.

### Phase 4 — Live External APIs, Voice Proxy & Async Worker (Full Feature Scope)
9. **Implement `app/integrations/` (`olostep.py`, `crustdata.py`) & `app/tasks/worker.py` (ARQ):** Backfill/schedule opportunity discovery with URL provenance, deduplication, and `384`-dim embedding generation cleanly when API keys are supplied.
10. **Upgrade `WS /api/v1/voice/stream`:** Relay PCM/text through `GeminiTranslationFallbackBackend` / Gemini Live when `GEMINI_API_KEY` is present, or run deterministic `ml` multilingual query matching (`analyze_multilingual`) when operating offline.
11. **Implement Sandboxed `M12` Playwright Dry-Run Runner + E2E Verification:** Trigger isolated Playwright form preview strictly **after** `ApprovalService.decide_approval(approved=True)` and log screenshots to `browser_execution_logs` (without CAPTCHA bypass), then run full Playwright + Pytest E2E against running Next.js + FastAPI + Postgres + Redis.
