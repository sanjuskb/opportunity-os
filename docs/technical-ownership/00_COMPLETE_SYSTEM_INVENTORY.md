# 00 — Complete System Inventory (NexteRaS / Opportunity OS)

**Repository:** `https://github.com/sanjuskb/opportunity-os.git`
**Branches:** `main`, `develop`, `feat/nexteras-complete-architecture` (all at commit `15fbf88205c2eeac5d24057e3ca3a4e302a09d02`)
**Tracked Files:** `611` tracked files + untracked ML artifacts (`ml/artifacts/minilm-nexteras-v1`), datasets (`ml/datasets/*`), configs, and run reports.

This is the master index to the **16 technical ownership documents** produced from our forensic reverse-engineering audit of the actual current repository. Nothing here assumes boilerplate behavior or trusts stale documentation without checking source code.

---

## 1. Documentation Set Index (`docs/technical-ownership/`)

| # | Document File | Core Audit Scope |
|---|---|---|
| `00` | `00_COMPLETE_SYSTEM_INVENTORY.md` | Master module inventory, audit verification summary, test counts & gap summary |
| `01` | `01_VERIFIED_TECH_STACK.md` | Every verified technology, version, why chosen, alternatives & stale doc corrections |
| `02` | `02_FRONTEND_ARCHITECTURE.md` | Next.js 15 App Router (33 routes), Edge middleware, Zustand vs React Query, Voice AudioWorklet, 3D R3F, Control Center |
| `03` | `03_BACKEND_ARCHITECTURE.md` | FastAPI lifespan, asyncpg/PgBouncer, 7 routers, services/repositories, ARQ worker (10 jobs, 6 crons), Redis limits |
| `04` | `04_API_ENDPOINT_CATALOG.md` | Complete inventory of all **119** endpoints (`118` HTTP/SSE + `1` WS) with schemas, auth, services & DB tables |
| `05` | `05_DATABASE_AND_VECTOR_DATABASE.md` | All **38** `public` tables, RLS/column grants, private Storage, pgvector HNSW search & real end-to-end trace |
| `06` | `06_ML_MODELS_AND_TRAINING_AUDIT.md` | Honest breakdown of CPU MiniLM fine-tuning vs pretrained inference vs deterministic rules vs planned GBDT |
| `07` | `07_LLM_AND_AI_ARCHITECTURE.md` | Gemini REST key rotation & failover, 9 tool declarations, Gemini Live WS, offline fallback & AI concept distinctions |
| `08` | `08_LANGGRAPH_M01_M14_AGENT_ARCHITECTURE.md` | `M01`–`M14` agents, 11-node `StateGraph`, `PostgresSaver`, Windows `ProactorEventLoop` adapter, `M11` gate & Env A/B |
| `09` | `09_AUTHENTICATION_AND_SECURITY.md` | Supabase Auth, Email OTP 10-step lifecycle, OAuth PKCE, JWT JWKS/HS256, RBAC anti-escalation, IDOR, scrubbing |
| `10` | `10_N8N_AUTOMATION_ARCHITECTURE.md` | All 15 n8n workflows (`WF-00a`–`WF-10`), Transactional Outbox + `SKIP LOCKED`, HMAC, DPDP consent, quiet hours |
| `11` | `11_DEPLOYMENT_AND_INFRASTRUCTURE.md` | Vercel, Railway, Hosted Supabase, Resend, n8n Cloud, Sentry, PostHog, Gen.xyz DNS, Docker, CI & env var names |
| `12` | `12_FAILURES_AND_ENGINEERING_DECISIONS.md` | Real production failures fixed (`BUG-001`–`BUG-013`, `503` failover, FK receipt, `ProactorEventLoop`), tradeoffs & gaps |
| `13` | `13_FUTURE_INTEGRATIONS.md` | Explicitly planned/deferred items: DigiLocker/NAD, supervised GBDT ranker, WhatsApp WABA, GCal OAuth |
| `14` | `14_END_TO_END_SYSTEM_DATA_FLOW.md` | Traced end-to-end flows across Onboarding, Discovery, Agent M11 Execution, and Voice + Outbox notifications |
| `15` | `15_HACKATHON_TECHNICAL_PITCH_REFERENCE.md` | 30-second pitch, judge Q&A cheat sheet, and verified system statistics |

---

## 2. Complete Subsystem & Module Inventory

| Subsystem | Directory / Files | Responsibility | Audit Status |
|---|---|---|---|
| **Web Frontend App** | `apps/web/src/app/**`, `components/**`, `lib/**`, `middleware.ts`, `public/pcm-worklet-processor.js` | 33 App Router pages (Student/Company/University portals, Sandbox, Auth, Voice AI, 3D Hero, Agent Control Center) | `[VERIFIED IMPLEMENTED]` `[VERIFIED TESTED]` (minor gaps noted) |
| **Shared TS Packages** | `packages/{api-client,shared-types,shared-config,design-tokens}/src/index.ts` | 58-method HTTP SDK with 401 refresh deduplication, TypeScript contracts, 9-language config | `[VERIFIED IMPLEMENTED]` (`design-tokens` unused in runtime) |
| **FastAPI Core & Middleware** | `apps/api/app/{main.py,core/*,db/session.py}` | App factory, Settings safety validator, JWKS/HS256 verifier, security headers, Redis rate limit, RFC 7807, Sentry/PostHog scrubbers | `[VERIFIED IMPLEMENTED]` `[VERIFIED TESTED]` |
| **API Routers** | `apps/api/app/api/v1/{router,automation,portals,ml,voice,sandbox,n8n_internal}.py` | 118 HTTP/SSE routes + 1 Voice WebSocket across 7 router modules (`auth.py` holds sanitizer helper only) | `[VERIFIED IMPLEMENTED]` (subset of internal/secondary routes lack unit HTTP tests) |
| **Domain Services & Repos** | `apps/api/app/services/*`, `apps/api/app/repositories/*` | Profiles, Passports, Hybrid Discovery, Eligibility, PDF/DOCX Resumes, Applications, Approvals, Intelligence, Interview, Outbox | `[VERIFIED IMPLEMENTED]` `[VERIFIED TESTED]` |
| **LangGraph Orchestrator & Browser Automation** | `apps/api/app/agents/{orchestrator,contracts}.py`, `apps/api/app/automation/playwright_runner.py` | 11-node `StateGraph` (`M01`–`M14`), `PostgresSaver` + Windows `ProactorEventLoop` adapter, `interrupt()` M11 gate, Env B Playwright sandbox | `[VERIFIED IMPLEMENTED]` `[VERIFIED TESTED]` (`M07` DigiLocker deferred) |
| **Voice Tickets & Live Relay** | `apps/api/app/voice/tickets.py`, `apps/api/app/integrations/gemini.py` | Redis single-use `GETDEL` WS tickets (`503` fail closed in prod), Gemini Live bidirectional audio + REST multi-key failover + 9 tools | `[VERIFIED IMPLEMENTED]` (offline WS/REST tested; live Google WS upstream not auto-tested) |
| **External Providers** | `apps/api/app/integrations/{olostep,crustdata,supabase_storage}.py` | SSRF-guarded web research, cached firmographics, private `resumes` Storage signed URLs | `[VERIFIED IMPLEMENTED]` `[VERIFIED TESTED]` |
| **ARQ Background Worker** | `apps/api/app/tasks/{worker,jobs,embeddings}.py` | 10 background jobs & 6 cron schedules (embeddings, outbox webhooks, deadlines, Watchtower, analytics, retention purge) | `[VERIFIED IMPLEMENTED]` (embeddings, aggregate & outbox dispatch tested; 5 `jobs.py` helpers untested directly) |
| **ML Subsystem** | `ml/src/{matching,multilingual,extraction,eligibility,ranking,verification,integration}/*`, `ml/scripts/train_minilm.py`, `ml/artifacts/minilm-nexteras-v1` | CPU fine-tuned 384-d MiniLM bi-encoder (`matching_curriculum_v2`), pretrained multilingual MiniLM-L12, DeBERTa NLI / lexical fallback, rule eligibility, linear ranker | `[VERIFIED IMPLEMENTED]` `[VERIFIED TESTED]` (synthetic benchmarks; GBDT ranker `[PLANNED]`) |
| **Database & Storage Schema** | `supabase/{migrations/*,seed/seed.sql,templates/*,config.toml}` | 14 SQL migrations defining 34 domain tables + 4 checkpoint tables (`38` total), HNSW indexes, 100% RLS, private Storage, OTP templates | `[VERIFIED IMPLEMENTED]` `[VERIFIED CONFIGURED]` |
| **n8n Automation Blueprints** | `infra/n8n/workflows/WF-00a`..`WF-10_*.json` | 15 sanitized workflows (`active: false` in Git, `15/15` Published on n8n Cloud Trial) with HMAC, `If v2.2`, `passthrough`, M11 blocks | `[VERIFIED IMPLEMENTED]` `[VERIFIED CONFIGURED]` `[VERIFIED TESTED]` |
| **Containers, Deploy & CI** | `infra/docker/*`, `infra/cloudrun/*`, `docker-compose*.yml`, `apps/web/vercel.json`, `.github/workflows/*`, `.gitleaks.toml`, `.pre-commit-config.yaml` | Production running on Vercel + Railway + Supabase + Resend + n8n Cloud + Sentry + PostHog; Cloud Run manifests unused | `[VERIFIED CONFIGURED]` (CI green; `cloudrun/` unused) |

---

## 3. Verified Quality & Test Execution Record

### 3.1 Read-Only Checks Executed Directly During This Audit
- `pnpm -r test`: **`@opportunity-os/api-client` `6/6` passed**; **`@opportunity-os/web` `26/26` passed** (`0` failed, `0` skipped). `[VERIFIED TESTED]`
- `pnpm -r lint`: **PASS** (`0` ESLint warnings or errors across monorepo). `[VERIFIED TESTED]`
- `pnpm -r type-check`: **PASS** (`5/5` TypeScript packages clean). `[VERIFIED TESTED]`
- `apps/api/.venv/Scripts/ruff.exe check app tests`: **PASS** (`All checks passed!`). `[VERIFIED TESTED]`
- `apps/api/.venv/Scripts/mypy.exe app`: **PASS** (`Success: no issues found in 73 source files`). `[VERIFIED TESTED]`
- `apps/api/.venv/Scripts/pytest.exe tests/unit`: **PASS** (`129/129` unit tests passed). `[VERIFIED TESTED]`
- `HF_HUB_OFFLINE=1 PYTHONPATH=. ml/.venv/Scripts/pytest.exe ml/tests/test_extraction.py ml/tests/test_eligibility.py ml/tests/test_verification.py ml/tests/test_ranking.py`: **PASS** (`15/15` passed in `5.36s`). `[VERIFIED TESTED]`

### 3.2 Additional Verification Recorded in Repo QA Reports (`docs/qa/FINAL_*`)
*(Recorded verbatim from repository QA reports up to `15fbf88`, not re-executed live against cloud endpoints during this read-only audit):*
- Full `ml/.venv/Scripts/pytest.exe -q ml/tests`: reported **`32` passed** in `87.80s` (`FINAL_AUTONOMOUS_EXECUTION_REPORT.md`).
- Live PostgreSQL 17 integration suite (`tests/integration`): pre-final stabilization recorded `31` passed + `1` skipped (`test_ws2d4_pipeline_live.py:220` due to `torch` residing in `ml/.venv`); final regression recorded `3/3` in `test_database_schema.py` + `test_n8n_outbox_postgres_live.py` (`FINAL_REGRESSION_RESULTS.md`).
- Production deployment, Browser Playwright (`84/84` responsive checks), Resend SMTP (`last_event=delivered`), n8n Cloud (`WF-00a`..`WF-10` live E2E), Sentry EU DE, and PostHog US verified cleanly in `FINAL_DEPLOYMENT_REPORT.md`, `FINAL_CLOUD_ACTIVATION_AND_EXECUTION_REPORT.md`, and `FINAL_PRODUCTION_SECURITY_REPORT.md`.
