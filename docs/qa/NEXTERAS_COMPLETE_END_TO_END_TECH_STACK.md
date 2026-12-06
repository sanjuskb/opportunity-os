# NexteRaS (Opportunity OS) — Complete End-to-End Tech Stack, AI/ML, Agentic & Automation Master Reference

**System:** NexteRaS (*"The Upcoming Era."* — Internal Monorepo Slug: `opportunity-os`)  
**Authors / Team:** `SyNtRax` (`Sanju`, `Sanjeeth S`, `Ramaraju R`, `Nikhil N`) • **License:** `Apache-2.0`  
**Live Production Frontend:** `https://nexteras.terrafluxapp.xyz` (Vercel Project `nexteras`)  
**Live Production Backend API:** `https://api.nexteras.terrafluxapp.xyz` (Railway Project `victorious-warmth` / `production`)  
**Consolidated Reference Basis:** Synthesized across all 45 technical QA, audit, security, infrastructure, ML, and operational handover documents in [`docs/qa/`](file:///d:/ai%20career%20intelligence%20autonomous%20system/docs/qa) alongside verified monorepo manifests, workflow exports, Dockerfiles, migrations, and live deployment checks through commit `04f4013` (following Phase 21 baseline `a6b8b6a` / `19234b8`).

---

## 1. High-Level End-to-End System Topology

NexteRaS is a multi-tenant, multilingual **AI Career Operating System** split into a Next.js 15 web application on **Vercel**, a slim Python 3.13 FastAPI API + LangGraph + headless Playwright runtime on **Railway** (`nexteras-api`), a heavy-ML + cron ARQ background worker on **Railway** (`nexteras-worker`), a managed **Redis** queue/ticket store, **Hosted Supabase** (PostgreSQL 17.12, `pgvector`, Row-Level Security, Auth, Private Object Storage), external intelligence providers (**Google Gemini**, **Olostep**, **Crustdata**), external webhook automation (**n8n Cloud** + **Resend** SMTP/email), and PII-scrubbed observability (**Sentry EU** + **PostHog US**).

```text
[ Student / Company / University / Admin Browser ]
        │ HTTPS / WSS (16 kHz / 24 kHz PCM Voice + App UI)
        ▼
[ Vercel Edge & Next.js 15.5.29 SSR Middleware (apps/web) ]
        │  ├─ Supabase Auth SDK (@supabase/ssr, PKCE OAuth, 6-digit OTP)
        │  ├─ Sentry (@sentry/nextjs) & PostHog (posthog-js) [PII/IP Scrubbed]
        │  └─ Typed SDK (@opportunity-os/api-client + TanStack Query + Zustand)
        ▼
[ Railway nexteras-api (FastAPI + Uvicorn + Playwright Chromium + LangGraph) ]
        ├──► Hosted Supabase PostgreSQL 17.12 (pgvector 384-d HNSW, RLS, LangGraph PostgresSaver checkpoints)
        ├──► Hosted Supabase Private Storage (buckets: `resumes`, `company-documents`)
        ├──► Railway Redis (30s single-use Voice WS tickets via GETDEL + ARQ job queue)
        ├──► Google Gemini API (Chat, 9-tool Function Calling, Mock Interviews, Native Audio Live WS)
        ├──► Olostep API v1 (Search, Scrape, Freshness, Watchtower) & Crustdata API (Firmographics)
        └──► Transactional Outbox (`automation_outbox_events`)
                  │
                  ▼
[ Railway nexteras-worker (ARQ + CPU PyTorch + Sentence-Transformers + Playwright) ]
        ├──► Vector Backfill (`all-MiniLM-L6-v2` / `minilm-nexteras-v1`, 384-d embeddings)
        ├──► Scheduled Olostep / Crustdata / Deadline / Analytics Crons
        └──► Outbox Dispatcher (HMAC-SHA256 `X-NexteRaS-Signature`, 300s replay guard)
                  │
                  ▼
[ n8n Cloud (15 Workflows: WF-00a Router .. WF-10 Error Monitor) ]
        ├──► Resend REST & SMTP (`mail.nexteras.terrafluxapp.xyz`, RFC 8058 Unsubscribe, DPDP Quiet Hours)
        └──► Internal Read-Only / Notification Callbacks (`X-NexteRaS-Service-Token`, M11 strictly 403-blocked)
```

---

## 2. Monorepo & Workspace Architecture

Managed with **`pnpm@12.4.2`** (`engines`: `node >=20.0.0`, `pnpm >=9.0.0`; GitHub CI runs `Node 22`) and **`uv`** (`Python >=3.12` for API/Worker, `Python 3.11` / `3.12` for ML training/eval):

| Workspace / Package | Package / Project Name | Purpose & Tech Stack | Manifest |
| :--- | :--- | :--- | :--- |
| **`apps/web`** | `@opportunity-os/web` | Next.js 15 App Router frontend across Student, Company, University, and Admin portals (`38` built routes) | [`apps/web/package.json`](file:///d:/ai%20career%20intelligence%20autonomous%20system/apps/web/package.json) |
| **`packages/api-client`** | `@opportunity-os/api-client` | Strict typed HTTP/Fetch client, automatic single-flight `401` token refresh, RFC 7807 `ProblemDetails` error handling, camelCase contract parity | [`packages/api-client/package.json`](file:///d:/ai%20career%20intelligence%20autonomous%20system/packages/api-client/package.json) |
| **`packages/shared-types`** | `@opportunity-os/shared-types` | Canonical TypeScript interfaces matching FastAPI Pydantic DTOs across auth, onboarding, career passports, opportunities, portals, agents, ML, and verification | [`packages/shared-types/package.json`](file:///d:/ai%20career%20intelligence%20autonomous%20system/packages/shared-types/package.json) |
| **`packages/shared-config`** | `@opportunity-os/shared-config` | Official product identity (`APP_CONFIG`: `'NexteRaS'`, `'The Upcoming Era.'`) & 9 Indian language metadata | [`packages/shared-config/package.json`](file:///d:/ai%20career%20intelligence%20autonomous%20system/packages/shared-config/package.json) |
| **`packages/design-tokens`** | `@opportunity-os/design-tokens` | Concept 4 Dark Telemetry & Concept 1 Cosmic Slate color/material design tokens (`#090D16` obsidian slate canvas, Cyan, Indigo/Sapphire, Emerald, Violet, Amber accents) | [`packages/design-tokens/package.json`](file:///d:/ai%20career%20intelligence%20autonomous%20system/packages/design-tokens/package.json) |
| **`apps/api`** | `opportunity-os-api` | FastAPI backend, SQLAlchemy Async ORM, LangGraph orchestrator, ARQ background worker & cron scheduler, Playwright automation runner | [`apps/api/pyproject.toml`](file:///d:/ai%20career%20intelligence%20autonomous%20system/apps/api/pyproject.toml) |
| **`ml`** | `opportunity-os-ml` | Offline CPU training, benchmark harnesses, model registry (`ml_registry.yaml`), deterministic eligibility engine, NLI verifier, hybrid resume extractor | [`ml/pyproject.toml`](file:///d:/ai%20career%20intelligence%20autonomous%20system/ml/pyproject.toml) |
| **`infra/n8n/workflows`** | Cloud Workflow Blueprints | 15 sanitized JSON exports (`WF-00a` through `WF-10`) for n8n Cloud | [`infra/n8n/workflows`](file:///d:/ai%20career%20intelligence%20autonomous%20system/infra/n8n/workflows) |
| **`supabase/migrations`** | PostgreSQL Migrations | 15 versioned SQL migrations (`20261123000001` through `20261204000001`) + idempotent seed | [`supabase/migrations`](file:///d:/ai%20career%20intelligence%20autonomous%20system/supabase/migrations) |

---

## 3. Frontend Web Stack (`apps/web` — Vercel)

### 3.1 Exact Libraries & Versions (`apps/web/package.json` & root `package.json`)
| Layer | Exact Package & Version | Role in NexteRaS |
| :--- | :--- | :--- |
| **Framework & Runtime** | `next` `15.5.29`, `react` `19.0.9`, `react-dom` `19.0.9` | App Router SSR/CSR, Edge middleware (`154 kB`), custom 404 (`not-found.tsx`), standalone Docker support (`output: 'standalone'`) |
| **Language & Tooling** | `typescript` `^5.8.2`, `eslint` `^9.21.0`, `eslint-config-next` `15.5.29`, `prettier` `^3.5.3`, `@types/node` `^22.13.9`, `@types/react` `19.0.10`, `@types/react-dom` `19.0.4`, `@types/three` `^0.187.0` | Strict TS type checking, Next lint, Node native test runner (`node --test`), formatting |
| **Styling & Icons** | `tailwindcss` `^3.4.17`, `postcss` `^8.5.3`, `autoprefixer` `^10.4.20`, `clsx` `^2.1.1`, `tailwind-merge` `^3.0.2`, `lucide-react` `^1.16.0` | Responsive dark-first WCAG 2.1 AA UI across `360px`/`390px`, `768px`, `1280px`, `1440px` viewports |
| **Server & Client State** | `@tanstack/react-query` `^5.108.4`, `zustand` `^5.0.3` | Query caching & optimistic invalidation (`useOpportunityOs.ts`), voice/language UI state (`mockStore.ts` — backend state always hydrated from PostgreSQL) |
| **3D & Spatial WebGL** | `three` `^0.187.0`, `@react-three/fiber` `^9.8.2`, `@react-three/drei` `^10.7.9`, Spline (`iframe` `loading="lazy"`) | Interactive `EcosystemCampus` 3D architectural maquette (`Companies`, `Students`, `Universities`, `Opportunities`, `Reset Overview`, `webglcontextlost` handling) and 3D hero/Voice Orb |
| **Authentication (Client/SSR)** | `@supabase/ssr` `^0.12.7`, `@supabase/supabase-js` `^2.119.2` | Cookie-backed SSR middleware session checks, Email OTP, Password, Password Recovery (`token_hash`), PKCE Google / GitHub / LinkedIn OAuth |
| **Client Telemetry** | `@sentry/nextjs` `^11.21.0`, `posthog-js` `^1.456.2` | Exception capture with URL/token/email/IP scrubbers (`sentry-scrub.ts`), pseudonymous event capture without IP/autocapture/session-replay |
| **Browser Audio & Realtime** | Web Audio API (`AudioContext`, `navigator.mediaDevices.getUserMedia`) + Browser `WebSocket` + EventSource SSE | 16 kHz PCM mic capture / 24 kHz PCM playback in `VoiceDrawer.tsx`, real-time agent event telemetry streams |

### 3.2 Complete Application Route Map (`38` Built Routes)
- **Public, Marketing & Auth (`12` routes):** `/` (7 narrative chapters + 3D Campus + 9-language selector), `/about`, `/features`, `/how-it-works`, `/ai-agents`, `/icon.svg`, `/_not-found` (`404`), `/login`, `/register`, `/forgot-password`, `/reset-password`, `/auth/callback`.
- **Student Career OS (`14` routes):** `/overview`, `/onboarding` (5-step wizard persisted server-side via `profiles.onboarding_completed` + per-user draft recovery), `/career-passport`, `/resume`, `/opportunities`, `/opportunities/[id]`, `/applications`, `/interview`, `/analytics`, `/notifications`, `/settings` (preferences, quiet hours, password update, University Placement Cell Consent), `/role-selection`, `/voice-ai`, `/agent-control-center`.
- **Environment B Fictional Sandbox (`3` routes):** `/sandbox/companies`, `/sandbox/companies/[slug]`, `/sandbox/apply/[slug]` (**Deccan Robotics & Edge Systems**, **Nalanda AI & FinOps Labs**, **Kaveri Cloud Labs**).
- **Company Recruiter Verification Portal (`5` routes):** `/company/verification`, `/company/dashboard`, `/company/create` (gated by `Organization.verification_status == 'VERIFIED'`), `/company/candidates`, `/company/applicants`.
- **University Portal — BVRIT Tenant-Isolated (`4` routes):** `/university/dashboard`, `/university/students`, `/university/applications`, `/university/verification`.
- **Authorized Admin Review Desk (`1` route):** `/admin/verifications`.
*(Total: 39 entries counting `/_not-found` and `/icon.svg`; `next build` reports `38` app routes + `/_not-found` = `39` total output rows.)*

---

## 4. Backend API, Runtime & Automation Stack (`apps/api` — Railway)

### 4.1 Core Python Dependencies (`apps/api/pyproject.toml`)
| Category | Package & Constraint | Purpose |
| :--- | :--- | :--- |
| **Web Framework & ASGI** | `fastapi>=0.115.0`, `uvicorn[standard]>=0.32.0`, `pydantic>=2.9.0`, `pydantic-settings>=2.6.0` | Strict camelCase DTOs (`CamelModel` / `StrictCamelModel`), OpenAPI (`113` paths), RFC 7807 `ProblemDetailError` responses |
| **PostgreSQL & Vectors** | `sqlalchemy[asyncio]>=2.0.35`, `asyncpg>=0.29.0`, `pgvector>=0.3.0`, `psycopg[binary,pool]>=3.2.0` | Async ORM queries, `vector(384)` HNSW cosine search, synchronous/async LangGraph `PostgresSaver` checkpoints |
| **Queue, Cache & Realtime** | `redis>=5.1.0`, `arq>=0.26.0`, `websockets>=13.1` | ARQ async task worker & cron scheduler, single-use `30s` `POST /voice/tickets` (`GETDEL`), bidirectional Gemini Live WS relay & SSE streaming |
| **Auth, Security & HTTP** | `pyjwt[crypto]>=2.9.0`, `httpx>=0.27.0` | Supabase JWT verification (`HS256` + `JWKS` RS256/ES256), Gemini/Olostep/Crustdata/Resend HTTP clients, SSRF guard (`validate_public_http_url`), `hmac.compare_digest` |
| **Document Parsing & Exports** | `pymupdf>=1.24.0`, `python-docx>=1.1.2`, `fpdf2>=2.8.0`, `python-multipart>=0.0.12` | PDF & DOCX resume text parsing, private uploads (`resumes` & `company-documents`), native `%PDF-1.3` & `.docx` binary synthesis, `.ics` RFC 5545 generation |
| **Agentic Orchestration** | `langgraph>=0.2.35`, `langgraph-checkpoint-postgres>=2.0.0` (`ml/requirements.txt` pins `langgraph==1.2.24`, `langchain-core==1.8.4`, `langgraph-checkpoint==4.3.2`) | Cyclic multi-agent graph with checkpointed `langgraph.types.interrupt()` (`M11` gate) |
| **Browser Automation** (`[automation]`) | `playwright>=1.47.0` + Chromium headless shell (`--only-shell --with-deps`, `libatomic1`) | Pre-submit DOM fill + PNG capture (`M10`), approved Env B submission + PNG receipt (`M12`) |
| **Observability** (`[observability]`) | `sentry-sdk>=2.18.0`, `posthog>=3.7.0` (`posthog-python 8.3.0` observed) | FastAPI/ARQ error tracking (`observability.py` PII/email scrubber), privacy-safe funnel events |
| **Dev & Static Verification** (`[dev]`) | `pytest>=8.3.0`, `pytest-asyncio>=0.24.0`, `ruff>=0.7.0`, `mypy>=1.12.0` | `ruff check`, `ruff format`, `mypy --strict` (`75` source files), `141` unit/contract/migration tests + live PG17 integration tests |

### 4.2 Slim-API vs Heavy-ML Worker Split
- **`nexteras-api` (`infra/docker/Dockerfile.api`):** Python `3.13-slim` + `uv` (`--no-dev --extra automation --extra observability`) + headless Chromium (`PLAYWRIGHT_BROWSERS_PATH=/ms-playwright`), non-root user `nexteras`. **Intentionally excludes `torch` and `sentence-transformers`** to stay within Railway RAM budgets; checks `importlib.util.find_spec("torch")` in `apps/api/app/ml/adapter.py` so `/api/v1/ml/health` degrades cleanly (`200 degraded_api_only`) and `/ml/extract-resume` returns clean CORS `503`.
- **`nexteras-worker` (`infra/docker/Dockerfile.worker`):** Python `3.13-slim` + `uv` + `--extra automation --extra observability` + CPU-only **`torch>=2.2.0,<3`** + **`sentence-transformers>=3.1.0`** + **`numpy>=1.26.0`** + headless Chromium (`3.6 GB` optimized from `8.68 GB`). Runs `python -m app.tasks.worker` with heartbeat liveness monitor (`--healthcheck`).

---

## 5. Database, Schema Governance, Storage & Identity (`Hosted Supabase`)

- **Platform:** Supabase (`bmaousfsdtqudvmbbhmb`, Region `ap-northeast-1`, **PostgreSQL `17.12`** with `pgvector` extension).
- **Schema Scope:** Core catalog/career/agent/portal tables + LangGraph checkpoint tables + n8n outbox/delivery tables + corporate verification & university governance tables (**15 migrations synced**):
  1. `20261123000001_initial_schema.sql` — Core tables (`profiles`, `student_profiles`, `education`, `career_passports`, `skills`, `opportunities`, `opportunity_eligibility`, `opportunity_embeddings`, `resumes`, `applications`, `agent_sessions`, `agent_events`, `approval_requests`, `notifications`, `user_preferences`, `analytics_events`, `opportunity_monitors`, `browser_execution_logs`, etc.)
  2. `20261125000001_add_minilm_384_embeddings.sql` — `embedding_minilm_384 vector(384)` alongside initial `vector(768)`
  3. `20261126000001_harden_rls_and_auth_trigger.sql` — Row-Level Security policies & `auth.users` signup trigger
  4. `20261126000002_constraints_and_vector_alignment.sql` — `uq_applications_user_opportunity`, HNSW vector index (`idx_embeddings_minilm_384_hnsw`)
  5. `20261126000003_security_audit_remediation.sql` — `SECURITY DEFINER` restricted `search_path` `handle_new_user()`, column-level `REVOKE UPDATE` on `profiles`, `applications`, `notifications`
  6. `20261126000004_embedding_pipeline_metadata.sql` — `content_hash`, `embedding_status` (`pending`/`ready`/`failed`), `error_message`, `retry_count`, `embedding_model_id`
  7. `20261127000001_resume_storage_and_metadata.sql` — Private `resumes` bucket (`5 MB` MIME allowlist + 4 RLS policies), SHA-256 & extraction confidence columns
  8. `20261127000002_eligibility_columns_and_student_embeddings.sql` — Structured eligibility constraints & `student_embeddings` table
  9. `20261127000003_organizations_and_research_provenance.sql` — `public.organizations` (firmographics, Crustdata payload) & `opportunity_sources` / `olostep_logs`
  10. `20261127000004_role_portals_interview_and_analytics.sql` — `university_verifications`, `interview_sessions`, `role_upgrade_requests`
  11. `20261128000001_environments_sandbox_verification_governance.sql` — `simulation_companies`, `opportunity_environment` (`real` vs `simulation`) DB `CHECK` locks, `verified_organization_id` / `verified_university_name`
  12. `20261128000002_canonical_passport_and_application_meta.sql` — Canonical Career Passport fields & `sandbox_portal` confirmation receipts
  13. `20261130000001_harden_langgraph_checkpoints_and_parity.sql` — `checkpoints`, `checkpoint_blobs`, `checkpoint_writes` RLS hardening
  14. `20261201000001_n8n_automation_outbox_and_consent.sql` — `automation_outbox_events`, `automation_delivery_logs`, `welcome_sent_at`, DPDP channel consent/quiet hours, `purge_expired_automation_records()`
  15. `20261204000001_onboarding_company_verification_and_university_governance.sql` — `profiles.onboarding_completed` / `admin` role support; `organizations` verification workflow (`NOT_SUBMITTED` / `PENDING_REVIEW` / `UNDER_REVIEW` / `VERIFIED` / `REJECTED` / `NEEDS_MORE_INFORMATION`, CIN/GSTIN/Udyam/domain/rep) + restricted `SELECT` grants; private `company-documents` bucket (`5 MB`); `company_verification_documents` & `company_verification_audit_logs`; `university_institutions` (seeded with `B V Raju Institute of Technology (BVRIT)` / `bvrit.ac.in`), `university_admin_memberships`, `student_institution_affiliations`, and `university_access_audit_logs`.
- **Supabase Auth:** `Email` (6-digit OTP + Password), `Google` (PKCE S256), `GitHub` (PKCE), `LinkedIn (OIDC)` (PKCE), `Allow manual linking` ON, Custom SMTP over Resend, scanner-safe `/reset-password?token_hash={{ .TokenHash }}&type=recovery` + 6-digit `{{ .Token }}` template.

---

## 6. Generative AI, Voice AI & Multilingual Stack (`Google Gemini`)

Configured in [`apps/api/app/core/config.py`](file:///d:/ai%20career%20intelligence%20autonomous%20system/apps/api/app/core/config.py) and [`apps/api/app/integrations/gemini.py`](file:///d:/ai%20career%20intelligence%20autonomous%20system/apps/api/app/integrations/gemini.py):

| Capability | Primary Model | Fallback / Secondary Models | Protocol & Implementation Details |
| :--- | :--- | :--- | :--- |
| **AI Copilot Chat, Tool Calling & Mock Interview Grading (`M13`, `M14`, `M01`)** | `gemini-3-flash-preview` | `gemini-3.1-flash-lite`, `gemini-3.1-flash-lite-preview`, `gemini-2.5-flash` (plus immediate `500`/`503`/timeout failover across candidate list & multiple API keys in `gemini.py`) | Async `httpx` REST client; multi-turn chat (`last 8` messages persisted in DB); instant localized deterministic fallback if quotas exhaust |
| **Bidirectional Native Audio Live Voice (`M13`)** | `gemini-2.5-flash-native-audio-preview-12-2025` | Automatic seamless fallback to REST text chat if live WS disconnects | `websockets` relay to `wss://generativelanguage.googleapis.com/ws/google.ai.generativelanguage.v1beta.GenerativeService.BidiGenerateContent`; `16 kHz` PCM upload -> `24 kHz` PCM audio + transcripts + `Interrupt AI Playback`; Redis single-use `30s` `GETDEL` WebSocket tickets (`POST /api/v1/voice/tickets`) so JWTs never stay in URLs |
| **Cloud Embeddings Adapter** | `gemini-embedding-001` | Local CPU MiniLM encoder (primary production path) | Configurable Gemini embedding endpoint when local encoder is disabled |
| **9 Indian Languages + Hinglish** | **Native Languages:** `en` (English), `hi` (Hindi), `te` (Telugu), `ta` (Tamil), `kn` (Kannada), `ml` (Malayalam), `bn` (Bengali), `mr` (Marathi), `gu` (Gujarati) | Prompt-level & Hinglish normalization for low-resource scripts | Synced across `localStorage`, `<html lang>`, UI locale toggle, `VoiceDrawer`, Gemini system instructions, and Resend email templates |

### All `9` Copilot Function-Calling Tools (`CAREER_TOOL_DECLARATIONS` in `gemini.py`)
1. `search_opportunities` — Query active internships, hackathons, fellowships, scholarships, and jobs
2. `check_eligibility` — Run `DeterministicEligibilityEngine` for an exact `opportunity_id`
3. `get_career_passport` — Fetch Canonical Career Passport (`college`, `CGPA`, `skills`, `goals`, `education`, `work_experience`, `projects`, `resumes`)
4. `list_applications` — Inspect tracked applications and pending `M11` human approval requests
5. `generate_resume_from_passport` — Synthesize & save an ATS Master Resume from Career Passport
6. `tailor_resume` — Generate NLI-verified, opportunity-tailored resume version
7. `prepare_application` — Launch LangGraph workflow paused strictly at `M11` human approval gate
8. `start_mock_interview` — Initialize role-tailored multilingual mock interview session
9. `create_watchtower_monitor` — Create SSRF-guarded Olostep company monitor

---

## 7. Pretrained & Fine-Tuned Machine Learning Models (`ml/` & `nexteras-worker`)

Full ML stack (`ml/pyproject.toml` & pinned CPU `ml/requirements.txt`): **`torch==2.15.0+cpu`**, **`transformers==5.24.1`**, **`sentence-transformers==6.3.0`**, **`huggingface_hub==2.4.0`**, **`datasets==5.2.0`**, **`accelerate==1.16.0`**, **`scikit-learn==1.9.1`**, **`scipy==1.17.1`**, **`pandas==3.1.1`**, **`numpy==2.4.6`**, **`onnx>=1.15.0`**, **`onnxruntime==1.32.0`**, **`pymupdf==2.1`** (`pymupdf4llm`), **`python-docx>=1.1.2`**, **`matplotlib==3.11.2`**. Offline suite passes **`25/25` pytest checks** in `ml/.venv`.

### Complete Registered ML & Deterministic Engine Inventory (`ml/model_configs/ml_registry.yaml` & `ml/evaluation/benchmarks.json`)

| Registry Key | Model / Engine Name | Exact Model ID & Local Checkpoint | Type & Architecture | Training / Fallback & Footprint | Measured Synthetic Benchmarks |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **`semantic_matcher`** | NexteRaS Semantic Opportunity Matcher | Pretrained: **`sentence-transformers/all-MiniLM-L6-v2`** (Apache-2.0)<br>Fine-Tuned: **`ml/artifacts/minilm-nexteras-v1`** | Bi-Encoder SentenceTransformer (`384-d` cosine normalized embeddings, `max_seq_len=256`, mean pooling + Normalize) | Fine-tuned on CPU (`MultipleNegativesRankingLoss` w/ hard negatives, `epochs=5`, `batch_size=8`, `lr=2.5e-5`, `seed=42`) on `matching_curriculum_v2.json` (`48` train / `16` val / `24` test synthetic triplets, ~`13 min`). Auto-falls back to pretrained `all-MiniLM-L6-v2` (`~340 MB` RAM, `~90 MB` disk) if local artifact is absent. | **Pretrained baseline:** `Recall@1 = 0.7917`, `MRR@10 = 0.8958`, `NDCG@10 = 0.9231`, margin `0.0982` (`51.01 ms/query`)<br>**Fine-tuned (`minilm-nexteras-v1`):** **`Recall@1 = 1.0`**, **`MRR@10 = 1.0`**, **`NDCG@10 = 1.0`**, **`margin = 0.2357`** (`61.49 ms/query`, `starter_margin: 0.2009 -> 0.4618`) |
| **`multilingual_encoder`** | NexteRaS Multilingual Understanding Encoder | **`sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2`** (Apache-2.0) | Multilingual Bi-Encoder SentenceTransformer (`384-d`) | Pretrained inference-only (~`750 MB` RAM, ~`470 MB` disk). Paired with script detection, Hinglish normalization & Gemini translation fallback (`ml/src/multilingual/`). | Overall `Recall@1 = 0.50`, `Recall@3 = 0.7083`, `MRR@10 = 0.666`, `NDCG@10 = 0.748` across 24 queries (`en=1.0`, `hinglish=1.0`, `hi=0.6667`, `ta=0.6667`, `bn=0.3333`, `kn=0.3333`, `te=0.0`, `ml=0.0` — translation fallback active for `bn/kn/ml/ta/te`) |
| **`evidence_nli_verifier`** | Auxiliary NLI Evidence Consistency Verifier | Pretrained Offline: **`cross-encoder/nli-deberta-v3-small`** (MIT)<br>Live API Runtime: **`lexical-number-and-overlap-fallback-v1`** (`LexicalConsistencyFallbackBackend`) | Cross-Encoder NLI (`supported` \| `contradicted` \| `insufficient_evidence`) | DeBERTa (~`850 MB` RAM, ~`570 MB` disk) disabled in slim live Railway API (`ENABLE_PRETRAINED_NLI=False`); lexical numerical/negation/overlap verifier executes live in ~`10.7 ms`. | **DeBERTa NLI (`9` cases):** Accuracy `0.8889`, `false_supported_rate = 0.0`, `supported = 1.0`, `contradicted = 1.0`, `insufficient = 0.6667`<br>**Live Lexical Fallback:** Accuracy `0.7778`, `false_supported_rate = 0.0`, `supported = 0.3333`, `contradicted = 1.0`, `insufficient = 1.0` |
| **`resume_structured_extractor`** | Hybrid Resume Profile & Skill Extractor | **`deterministic-rule-parser-v1`** (`deterministic-rules-plus-optional-gemini-json`) | Hybrid Document Parser (`PyMuPDF` + `python-docx` + regex + `CANONICAL_SKILLS` taxonomy + optional Gemini JSON adapter) | Deterministic offline path requires zero LLM tokens (~`45 MB` RAM, ~`1 MB` disk) | `schema_validity_rate = 1.0`, `scalar_exact_match = 1.0`, `skill_precision = 1.0`, `skill_recall = 1.0`, `skill_f1 = 1.0`, `0` unsupported extractions |
| **`deterministic_eligibility`** | Deterministic Eligibility & Requirement Engine (`M06`) | **`deterministic-rule-engine-v1`** (`DeterministicEligibilityEngine`) | 100% Auditable Rule Engine (AICTE CGPA/% conversion, batch, backlogs, degree/branch aliases, deadline, location) | Zero hallucination guarantee — returns `needs_more_info` / `unable_to_verify` if data missing (~`15 MB` RAM) | `exact_outcome_accuracy = 1.0`, `false_eligible_rate = 0.0`, `false_ineligible_rate = 0.0`, `explanation_traceability = 1.0` |
| **`opportunity_ranker`** | Constrained Opportunity Ranker | Active: **`deterministic-weighted-ranker-v1`** (`DeterministicOpportunityRanker`)<br>Future: **`lightgbm-ranker-pending-data`** (`supervised_pipeline.py`) | 6-Factor Constrained Linear Ranker (`0.35` semantic + `0.25` skills + `0.15` prefs + `0.10` urgency + `0.10` source + `0.05` compensation) | Gated behind eligibility filter; supervised GBDT (`LightGBM`/`XGBoost`) strictly awaits `>= 500–1,000` real student interaction sessions (no synthetic click fabrication) | `precision_at_1 = 1.0`, `ndcg_at_3 = 1.0`, `eligibility_violations_in_ranked = 0` |

---

## 8. Multi-Agent LangGraph Orchestration (`M01`–`M14`)

Implemented in [`apps/api/app/agents/orchestrator.py`](file:///d:/ai%20career%20intelligence%20autonomous%20system/apps/api/app/agents/orchestrator.py), [`contracts.py`](file:///d:/ai%20career%20intelligence%20autonomous%20system/apps/api/app/agents/contracts.py), and visualized live in `/agent-control-center` ([`agentData.ts`](file:///d:/ai%20career%20intelligence%20autonomous%20system/apps/web/src/components/agent-control/agentData.ts)):

### 8.1 Compiled LangGraph State Machine (`build_autonomous_career_graph` — 11 Nodes + PostgreSQL `PostgresSaver`)
State checkpoints persist to PostgreSQL (`checkpoints`, `checkpoint_blobs`, `checkpoint_writes`, namespace `nexteras_agents`) and stream over `GET /api/v1/agents/sessions/{id}/stream` (SSE), supporting operator `pause`, `resume`, and Gemini-backed `query` commands:

```text
START
  └─► m01_supervisor_router       (M01 — Supervisor Intent & Workflow Routing)
        └─► m02_passport_intake   (M02 — Workflow State & Canonical Career Passport Hydration)
              └─► m03_opportunity_research  (M03 — Olostep/Index Search; unpinned full_pipeline locked to Env B)
                    └─► m04_dedup_vector    (M04 — 384-d MiniLM Embeddings & Deduplication)
                          └─► m04_company_watchtower (M05 — DOM Delta / Career Site Watchtower & Crustdata)
                                └─► m05_eligibility_skillgap (M06 — Deterministic Eligibility & Skill Gap)
                                      └─► m07_credential_attestation (M07 — Internal University Verification Check)
                                            ├──[discovery only]──► END
                                            └─► m06_resume_tailor_nli (M08 + M09 — Grounded Resume Tailor & NLI Gate)
                                                  ├──[tailor only]──► END
                                                  └─► m07_playwright_prepare (M10 — Form DOM Mapping & Env A vs Env B Check)
                                                        ├──[Env A external_manual]──► halt (`requires_manual_completion`, 0 auto-submit)
                                                        └─► m08_human_approval_gate (M11 — `langgraph.types.interrupt()` FREEZE -> approval_requests)
                                                              └──[Human Click `POST /agents/approvals/{id}/decision`]──► m09_post_approval_monitor (M12 Playwright Env B Submit + Receipt PNG + M14 Interview Seed) ──► END
```

### 8.2 Complete `14`-Agent Catalog (`M01`–`M14`)
| Code | Agent Name | Category | Core Responsibility & Tools |
| :--- | :--- | :--- | :--- |
| **`M01`** | Supervisor Intent Agent | Orchestration | Parses multimodal queries, routes cyclic workflows (`parse_intent`, `dispatch_workflow`, `manage_session_state`) |
| **`M02`** | Workflow State Coordinator | Orchestration | Supervises LangGraph transitions & PostgreSQL checkpoint commits (`save_checkpoint`, `rollback_state`, `emit_node_telemetry`) |
| **`M03`** | Opportunity Discovery Agent | Discovery | Scrapes verified hiring feeds via Olostep + Crustdata (`olostep_search`, `olostep_scrape`, `crustdata_company_enrich`) |
| **`M04`** | Deduplication & Vector Indexer | Discovery | Computes 384-d MiniLM embeddings & deduplicates hashes (`compute_minilm_embeddings`, `pgvector_upsert`, `deduplicate_hashes`) |
| **`M05`** | Portal Monitoring Shuttle | Discovery | Polls Watchtower career pages for DOM diffs & deadlines (`check_dom_delta`, `compute_content_hash`, `dispatch_alert`) |
| **`M06`** | Deterministic Eligibility Agent | Verification | Zero-hallucination hard checks (batch, CGPA, AICTE %, degree/branch) + skill overlap (`fetch_passport`, `verify_hard_rules`, `compute_skill_overlap`) |
| **`M07`** | University Credential Verification | Verification | Checks internal institutional attestation `university_verifications` (`verify_student_credential`, `mint_passport_badge`; DigiLocker/NAD bridge planned future) |
| **`M08`** | ATS Resume Intelligence Agent | Resume | Extracts JD keywords & synthesizes ATS PDF/DOCX (`extract_job_keywords`, `filter_passport_records`, `format_ats_pdf_docx`) |
| **`M09`** | Hallucination NLI Gate | Resume | Entailment check stripping ungrounded bullet points (`verify_entailment_gate`, `flag_unsupported_facts`) |
| **`M10`** | Application Form Mapper | Execution | Inspects portal DOM fields & captures pre-submit Playwright PNG (`inspect_portal_dom`, `map_schema_fields`) |
| **`M11`** | Human-in-the-Loop Safety Gate | Execution | Strict interrupt freeze requiring authenticated human decision (`create_approval_request`, `await_user_signature`, `verify_decision`); external n8n gets `403` |
| **`M12`** | Playwright Sandbox Executor | Execution | Launches ephemeral Chromium on **Environment B allowlisted `/sandbox/apply/[slug]` portals only**, submits form, captures post-submit receipt (`launch_ephemeral_context`, `fill_and_submit_form`, `capture_receipt`), halts on CAPTCHA/anti-bot |
| **`M13`** | Multilingual Voice Copilot | Voice (Out-of-Graph) | `9`-language `16 kHz / 24 kHz` Gemini Live acoustic & 9-tool text assistant (`stream_audio_chunk`, `synthesize_indic_speech`, `handle_interruption`) |
| **`M14`** | Mock Interview Intelligence Agent | Interview | Role-tailored Q&A rubric scoring (`Score`, `Summary`, `Strengths`, `Next Improvements`) & feedback persistence (`generate_interview_prompt`, `evaluate_answer_cadence`, `synthesize_scorecard`) |

---

## 9. Background Automation: ARQ Worker Crons, External APIs, n8n Cloud Workflows & Resend

### 9.1 Railway `nexteras-worker` (ARQ + Redis — `app/tasks/worker.py`, `jobs.py`, `embeddings.py`)
- **Registered On-Demand & Cron Task Functions (`10` total):**
  1. `embed_opportunity` — Computes `all-MiniLM-L6-v2` / `minilm-nexteras-v1` `384-d` vector for an active opportunity with SHA-256 `content_hash` deduplication and exponential backoff (`5s`..`60s`).
  2. `backfill_missing_embeddings` — Batch scans `pending` / `stale` / `failed` embeddings (`EMBEDDING_BACKFILL_BATCH_SIZE=50`).
  3. `check_opportunity_deadlines` — Checks approaching deadlines.
  4. `process_uploaded_resume` — Background parse + student vector computation (`student_embeddings`) + emits `wf05` outbox event (`resume.processed` / `resume.processing_failed`).
  5. `run_olostep_research_job` — Background Olostep external discovery + Crustdata enrichment + DB notification.
  6. `sync_crustdata_company` — Refreshes organization firmographics & hiring velocity via Crustdata API.
  7. `aggregate_analytics_metrics` — Writes `platform_metrics_snapshot` into `analytics_events`.
  8. `refresh_live_opportunities_and_monitors` — Watchtower + Olostep/Crustdata catalog sync.
  9. `dispatch_outbox_events` — Reads pending/retryable `automation_outbox_events`, signs payload with **HMAC-SHA256** (`X-NexteRaS-Signature` + timestamp), POSTs to n8n `WF-00a` webhook.
  10. `purge_automation_logs` — Retention cleanup (`90` days) via DB function `purge_expired_automation_records()`.

- **Active ARQ Cron Schedule (`6` cron jobs):**
  | Cron Schedule | Worker Function | Purpose |
  | :--- | :--- | :--- |
  | `:00, :15, :30, :45` (every 15 min) | `backfill_missing_embeddings` | Backfill missing/pending 384-d opportunity embeddings |
  | `:01, :16, :31, :46` (every 15 min) | `dispatch_outbox_events` | Dispatch queued domain events via HMAC-SHA256 webhooks to n8n `WF-00a` |
  | Hourly `:05` | `check_opportunity_deadlines` | Scan upcoming deadlines |
  | Hourly `:10` | `refresh_live_opportunities_and_monitors` | Run scheduled Olostep Watchtower & live catalog refresh |
  | Hourly `:35` | `aggregate_analytics_metrics` | Aggregate DB funnel snapshot |
  | Daily `02:20` | `purge_automation_logs` | Purge dispatched/dead-lettered outbox & delivery logs `> 90` days |

### 9.2 External Web Intelligence Providers
- **Olostep API (`https://api.olostep.com/v1`):** Live opportunity search (`/search`), page scraping (`/scrape`), expired-URL `HEAD` verification (`Verify Link Freshness`), SSRF-validated company Watchtower monitors, persisted telemetry metrics (`olostep_logs`).
- **Crustdata API (`https://api.crustdata.com`, API Version `2025-11-01`):** Firmographic enrichment, industry classification, headcount, funding stage, and `hiring_velocity_score` synced to `public.organizations`.

### 9.3 Complete n8n Cloud Automation Suite (`https://sanjusk.app.n8n.cloud`, v3.4.1 Trial — `15/15` Workflows Published)
Security Guarantees: Zero PostgreSQL credentials, zero Supabase `service_role` keys, and zero raw resume bytes in n8n; uses n8n Cloud `$vars`, `If v2.2` boolean combinators, pure-JS HMAC-SHA256 signature verification (`300s` replay guard), `X-NexteRaS-Service-Token` (`dual-secret rotation`), and strict `M11` isolation (`403 urn:problem:m11_boundary_violation` if any callback attempts approval).

| ID | Exact File (`infra/n8n/workflows/*.json`) | Cloud Purpose & Nodes | Trigger & Cadence | Downstream Actions & Boundaries |
| :--- | :--- | :--- | :--- | :--- |
| **`WF-00a`** | `WF-00a_Shared_HMAC_Router.json` | Single HMAC-SHA256 webhook ingress & event router (`15` nodes) | `POST /webhook/nexteras-events` (called by API/ARQ outbox every 15m) | Verifies signature & `300s` replay window -> Switch on `eventType` -> routes to `WF-01`–`WF-09b` -> logs receipt to `/internal/webhooks/delivery-receipt`; rejects tampered/expired with `401` |
| **`WF-00b`** | `WF-00b_Resend_Notification_Dispatcher.json` | Shared 9-language email & in-app dispatcher (`6` nodes) | `Execute Workflow Trigger` (sub-workflow called by `WF-01`–`WF-09b`) | Honors DPDP consent & quiet hours (`22:00–07:00 IST`) -> `httpBearerAuth` `POST https://api.resend.com/emails` (`Idempotency-Key` + RFC 8058 `List-Unsubscribe`) + `/internal/automation/notifications/dispatch` |
| **`WF-01`** | `WF-01_Smart_Registration_And_Welcome.json` | First-login / registration welcome onboarding (`8` nodes) | Sub-workflow (`user.first_login`, `user.registered`) | Queries `/internal/automation/students/{id}/summary` -> calls `WF-00b` once (`profiles.welcome_sent_at` idempotency guard) |
| **`WF-02`** | `WF-02_Career_Passport_Assistant.json` | Passport completeness nudges & 100% completion celebration (`7` nodes) | Daily Cron (`10:00 IST`) + `onboarding.completed` / `career_passport.completed` | Polls `/internal/automation/incomplete-onboarding` -> calls `WF-00b` |
| **`WF-03a`** | `WF-03a_Opportunity_Discovery_Sync.json` | Scheduled external feed discovery & prompt-injection sanitization (`4` nodes) | Cron (`0 */4 * * *` — every 4h) | Wraps JDs in `<untrusted_opportunity_description>` -> `POST /internal/opportunities/ingest-batch` (`StrictCamelModel`, SSRF-filtered) |
| **`WF-03b`** | `WF-03b_Dead_Link_And_Expiration_Sweep.json` | Nightly broken-link sweep (`6` nodes) | Nightly Cron (`03:00 UTC`) | Checks `/opportunities?limit=50` via `HEAD` -> `PATCH /internal/opportunities/{id}/expire` on `404`/`410` |
| **`WF-04`** | `WF-04_Personalized_Matching_And_Alerts.json` | Consented deterministic eligible match alerts (`5` nodes) | Sub-workflow (`opportunity.verified`, `opportunity.discovered`) | `POST /internal/automation/match-students` (`eligible` only, capped `<= 2/day` per student) -> `WF-00b` |
| **`WF-05`** | `WF-05_Resume_Processing_Coordinator.json` | Resume upload/parse/tailor notifications (`4` nodes) | Sub-workflow (`resume.uploaded`, `processed`, `processing_failed`, `tailored`) | Status alert only (no PDF bytes) -> `WF-00b` |
| **`WF-06a`** | `WF-06a_Application_Approval_M11_Gate.json` | Strictly read-only M11 human-approval escalation (`4` nodes) | Sub-workflow (`application.approval.requested`, `application.manual_required`) | Alerts student linking to `/applications` & `/agent-control-center` via `WF-00b` (**zero approve/submit access**) |
| **`WF-06b`** | `WF-06b_Post_Application_FollowUp_Tracker.json` | Submission receipt & 7-day follow-up check-in (`6` nodes) | Daily (`11:00 IST`) + `application.submitted` / `status.updated` | Calls `/internal/automation/due-deadlines-and-followups` or event summary -> `WF-00b` |
| **`WF-07`** | `WF-07_Deadline_Watchtower_And_Reminders.json` | `72h`/`24h`/`6h` deadline escalations with `.ics` links (`5` nodes) | Cron (`0 */2 * * *` — every 2h) | Polls `/internal/automation/due-deadlines-and-followups` -> attaches `/opportunities/{id}/calendar.ics` via `WF-00b` |
| **`WF-08`** | `WF-08_Interview_Prep_And_Calendar.json` | Mock interview dossier & `.ics` link notification (`3` nodes) | Sub-workflow (`interview.scheduled`, `interview.completed`) | Sends prep link / score alert (no raw transcript leaked); 2-way Google Calendar OAuth deferred (`DEF-04`) |
| **`WF-09a`** | `WF-09a_Weekly_Career_Intelligence_Digest.json` | Weekly personalized digest with RFC 8058 unsubscribe (`5` nodes) | Weekly Cron (Mon `09:00 UTC`) | Polls `/internal/automation/weekly-career-digest` -> `WF-00b` |
| **`WF-09b`** | `WF-09b_University_And_Voice_Recap.json` | Weekly aggregate university digest & voice recap (`6` nodes) | Weekly Cron (Fri `08:00 UTC`) + `voice_session.completed` | Polls `/internal/automation/university-digests` (aggregates only, zero PII leaks) -> `WF-00b` |
| **`WF-10`** | `WF-10_Platform_Ops_And_Recovery.json` | Global n8n error handler & outbox DLQ health audit (`6` nodes, `errorWorkflow: null`) | Global Error Trigger + Cron (`*/30 * * * *`) | Calls `/internal/automation/ops-health-audit` & `/internal/automation/sentry-alert` |

### 9.4 Email, Custom SMTP & DNS Stack (`Resend` + `Gen.xyz`)
- **Email Provider (`Resend`, Domain ID `df645cb9-affd-4886-8fd3-780dd6af54cb`):** Dedicated verified sending subdomain **`mail.nexteras.terrafluxapp.xyz`** (`notifications@mail.nexteras.terrafluxapp.xyz`), `ap-northeast-1`.
- **Supabase Custom SMTP:** `smtp.resend.com`, Port `465` (`TLS`), username `resend`, `notifications@mail.nexteras.terrafluxapp.xyz` sending all Signup Confirmation OTPs, Magic Link OTPs, and scanner-safe Reset Password emails.
- **DNS (`Gen.xyz` `terrafluxapp.xyz`, `domainid=126365`):** Isolated records (`nexteras` CNAME -> Vercel, `api.nexteras` + `_railway-verify.api.nexteras` -> Railway, `send.mail.nexteras` / `rsend.mail.nexteras` / `resend._domainkey.mail.nexteras` -> Resend), leaving all legacy `terrafluxapp.xyz` (`@`, `www`, `api`) records untouched.

---

## 10. Security, Governance, Observability, Containers & CI/CD Stack

| Domain | Stack & Controls |
| :--- | :--- |
| **RBAC & Governance Roles** | 4 roles (`student`, `company`, `university`, `admin`). Company accounts require verification (`NOT_SUBMITTED` -> `PENDING_REVIEW` -> `UNDER_REVIEW` -> `VERIFIED` / `REJECTED` / `NEEDS_MORE_INFORMATION`) inspected with Indian legal identifiers (`MCA21 CIN`, `GSTIN`, `MSME Udyam`, `website_url`/`official_domain`, `authorized_rep_*`) + private `company-documents` uploads + admin review desk (`/admin/verifications`). University portal (`BVRIT` / `bvrit.ac.in`) enforces institution membership isolation, explicit opt-in student consent (`none` / `academic_only` / `academic_and_applications`), least-privilege PII stripping, and immutable `university_access_audit_logs`. |
| **Application Security & Standards** | Row-Level Security (`RLS`), column-level SQL `REVOKE`/`GRANT`, `SecurityHeadersMiddleware` (`HSTS`, `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy`), CORS allowlist, Redis/local rate limiting (`429`), SSRF URL validation, `hmac.compare_digest` secret verification, file magic-byte inspection, **RFC 7807** `ProblemDetails`, **RFC 8058** one-click HMAC unsubscribe, **RFC 5545** `.ics` calendar feeds, **WCAG 2.1 Level AA** accessibility, zero CAPTCHA bypass policy. |
| **Observability** | **Sentry EU DE** (`nexteras-frontend` `4512526832435280`, `nexteras-backend` `4512526832631888`) with IP prevention **ON**, header/token/email regex redaction (`[REDACTED]` / `[Filtered]`), and `SENTRY_RELEASE` commit SHA tagging. **PostHog US** (`project/781302`, `5+` dashboards) with `Discard client IP data` **ON**, Session Recording **OFF**, and Autocapture **OFF**. |
| **Containerization** | [`Dockerfile.web`](file:///d:/ai%20career%20intelligence%20autonomous%20system/infra/docker/Dockerfile.web) (`node:22-alpine` standalone), [`Dockerfile.api`](file:///d:/ai%20career%20intelligence%20autonomous%20system/infra/docker/Dockerfile.api) (`python:3.13-slim` + Playwright Chromium), [`Dockerfile.worker`](file:///d:/ai%20career%20intelligence%20autonomous%20system/infra/docker/Dockerfile.worker) (`python:3.13-slim` + CPU `torch` + `sentence-transformers` + Chromium), [`Dockerfile.ml`](file:///d:/ai%20career%20intelligence%20autonomous%20system/infra/docker/Dockerfile.ml) (`python:3.11-slim`), [`init-local-db.sql`](file:///d:/ai%20career%20intelligence%20autonomous%20system/infra/docker/init-local-db.sql). |
| **CI/CD & Test Automation** | **GitHub Actions:** [`ci.yml`](file:///d:/ai%20career%20intelligence%20autonomous%20system/.github/workflows/ci.yml) orchestrating [`frontend-checks.yml`](file:///d:/ai%20career%20intelligence%20autonomous%20system/.github/workflows/frontend-checks.yml) (`pnpm --frozen-lockfile`, `tsc --noEmit`, `next lint`, `node --test`, `next build`), [`backend-checks.yml`](file:///d:/ai%20career%20intelligence%20autonomous%20system/.github/workflows/backend-checks.yml) (`uv sync --frozen`, `ruff check`, `ruff format --check`, `mypy app`, `pytest tests/unit` [`141` passed], offline `ml/tests` [`25` passed in `ml/.venv`]), and [`security-checks.yml`](file:///d:/ai%20career%20intelligence%20autonomous%20system/.github/workflows/security-checks.yml) (`gitleaks/gitleaks-action@v2`). |

---

## 11. Honest Scope Ledger: Deferred & Planned Future Integrations

NexteRaS separates live production systems from explicitly scoped future bridges so technical evaluations remain 100% transparent:

| Key / ID | Capability | Current Production Behavior | Planned Future Integration |
| :--- | :--- | :--- | :--- |
| **`DEF-01`** | **DigiLocker / NAD Student Academic Pull** | Internal academic attestation uses PostgreSQL `university_verifications` + consent-scoped institutional dashboard | Post-hackathon OAuth2 API Setu / DigiLocker / NAD bridge |
| **`DEF-02`** | **Supervised GBDT Ranker (`LightGBM` / `XGBoost`)** | `DeterministicOpportunityRanker` linear weights rank eligible candidates (`supervised_pipeline.py` refuses fake synthetic click data) | Train LambdaRank GBDT above `500–1,000` real labeled student sessions |
| **`DEF-03`** | **WhatsApp Business Cloud Urgent Alerts** | Schema + `/settings` toggles persist user opt-in flags; alerts dispatch via Resend Email & In-App notifications | Provision verified Meta WABA ID & approved message templates |
| **`DEF-04`** | **Two-Way Google Calendar OAuth Sync (`WF-08`)** | RFC 5545 **`.ics` downloadable calendar invites** active on opportunities & interviews | Enable `googleCalendarOAuth2Api` sync after Google Cloud OAuth verification |
| **`DEF-05`** | **Pretrained `nli-deberta-v3-small` in Live API** | `ENABLE_PRETRAINED_NLI=False` keeps `nexteras-api` lean using `LexicalConsistencyFallbackBackend`; DeBERTa passes offline `ml/tests` | Execute DeBERTa NLI asynchronously inside `nexteras-worker` at higher RAM tier |
| **Company External Registries** | **MCA21 CIN / GSTIN / Udyam / Rep KYC / Trust Score** | Format regex validation + private document uploads + admin review desk (`/admin/verifications`) | Live external registry integrations (`MCA21/API Setu`, `GSTN`, `MSME Udyam`, corporate DKIM/eKYC, automated trust scoring) labeled `PLANNED_FUTURE_INTEGRATION` |
| **Playwright Artifact Storage** | **Long-lived Playwright PNG Screenshots** | Saved locally under container `test-results/screenshots/*.png` with graceful `404` notice on pre-restart containers | Persist Playwright artifacts to private Supabase Storage (`signedUrl`) |

---

## 12. Complete `docs/qa/` Source Documents Consolidated

All **45 existing reports** in [`docs/qa/`](file:///d:/ai%20career%20intelligence%20autonomous%20system/docs/qa) were audited and consolidated into this single master technical specification:
- Core Overviews & Guides: `NEXTERAS_COMPLETE_SYSTEM_OPERATION_AND_DEMO_GUIDE.md`, `NEXTERAS_FINAL_HANDOVER.md`, `FINAL_BROWSER_AUDIT_HANDOVER.md`, `FINAL_INFRASTRUCTURE_INVENTORY.md`, `FINAL_FEATURE_INVENTORY.md`
- Audit, Execution & Deployment Reports: `FINAL_BROWSER_AUDIT_REPORT.md`, `FINAL_BROWSER_AUDIT_LIVE_PROGRESS.md`, `FINAL_BROWSER_AUDIT_BLOCKERS.md`, `FINAL_AUTONOMOUS_EXECUTION_REPORT.md`, `FINAL_AUTONOMOUS_EXECUTION_LOG.md`, `FINAL_AUTONOMOUS_BLOCKER_REGISTER.md`, `FINAL_BASELINE_REPORT.md`, `FINAL_DEPLOYMENT_REPORT.md`, `FINAL_PRODUCTION_READINESS_ASSESSMENT.md`, `PRODUCTION_READINESS_REPORT.md`, `FINAL_CLOUD_ACTIVATION_AND_EXECUTION_REPORT.md`, `FULL_SYSTEM_E2E_REPORT.md`
- Domain Verification Reports: `FINAL_AUTHENTICATION_VERIFICATION.md`, `FINAL_LANGGRAPH_N8N_VERIFICATION.md`, `FINAL_OPPORTUNITY_AND_ML_VERIFICATION.md`, `FINAL_RESUME_AND_CAREER_INTELLIGENCE_REPORT.md`, `FINAL_SANDBOX_AUTOMATION_VERIFICATION.md`, `FINAL_VOICE_AI_VERIFICATION.md`, `FINAL_EMAIL_AND_NOTIFICATION_VERIFICATION.md`, `FINAL_SENTRY_POSTHOG_VERIFICATION.md`, `FINAL_STUDENT_JOURNEY_REPORT.md`, `FINAL_PRODUCTION_SECURITY_REPORT.md`, `FINAL_SECURITY_REGRESSION_REPORT.md`, `SECURITY_REGRESSION_REPORT.md`, `FINAL_REGRESSION_RESULTS.md`, `FINAL_DEFECT_REGISTER.md`, `BUG_AND_DEFECT_REGISTER.md`, `FINAL_REPOSITORY_AUDIT.md`, `REPOSITORY_AUDIT.md`, `NEXTERAS_REBRANDING_AUDIT.md`, `FRONTEND_BRANCH_INTEGRATION_REPORT.md`
- Architecture Standards & Strategies: `FRONTEND_QUALITY_ACCEPTANCE.md`, `FRONTEND_TEST_ARCHITECTURE.md`, `TEST_STRATEGY.md`, `BROWSER_VERIFICATION_MATRIX.md`, `ACCESSIBILITY_AND_RESPONSIVE_REQUIREMENTS.md`, `PERFORMANCE_BUDGET.md`, `SECURITY_AND_PRIVACY_CHECKLIST.md`, `RELEASE_READINESS_CHECKLIST.md`, `PROGRESS.md`
