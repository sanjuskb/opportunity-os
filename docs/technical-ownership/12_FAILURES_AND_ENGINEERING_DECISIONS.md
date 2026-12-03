# 12 — Production Failures, Bugs Fixed & Architectural Decisions

Real engineering systems don't work smoothly on the first try. Being able to explain **what broke, how we caught it, and why we fixed it that way** is what separates true system owners from students reciting buzzwords. Every failure and tradeoff below is verified in commit history, `docs/qa/BUG_AND_DEFECT_REGISTER.md`, `docs/qa/FINAL_AUTONOMOUS_BLOCKER_REGISTER.md`, and code.

---

## 1. Critical Bugs & Security Failures Discovered & Fixed

| Bug / Blocker ID | What Broke / Risk Found | Root Cause in Original Code | How We Rectified It & Proof |
|---|---|---|---|
| **BUG-001 (`P0` RBAC Escalation)** | Any student could auto-approve themselves into `company` or `university` roles simply by typing an arbitrary `work_email` suffix matching a corporate/academic domain without proving ownership. | `ProfileService.request_role_upgrade()` (`services/profiles.py`) didn't verify JWT email equality or invite codes before approving. | Required exact `PORTAL_INVITE_CODE` match or `current_user.email.lower() == work_email.lower()`; unmatched requests remain `'pending'`. Verified by `test_spoofed_work_email_cannot_auto_approve_role_upgrade`. |
| **BUG-002 & BUG-003 (`P0` Portal Cross-Tenant Leaks)** | Company officers with null org IDs or legacy postings could see/advance cross-company applicants, and university officers could query outside their institution. | Portal handlers in `api/v1/portals.py` lacked `_require_verified_company_org` (`Opportunity.organization_id == org_id`) and `_require_verified_university` (`_college_matches_university`). | Added strict tenant scoping helpers returning `403` on cross-org/cross-institution access (`test_portals_tenant_isolation_company_and_university`). |
| **`foreignKeyViolationError -> 503` on n8n Delivery Receipt (`3808b56`)** | Live `WF-00a -> WF-01 -> WF-00b` execution against Hosted PostgreSQL 17.12 failed with HTTP `503 Database temporarily unavailable` during delivery receipt logging. | `POST /api/v1/internal/webhooks/delivery-receipt` (`n8n_internal.py`) inserted synthetic/test `outbox_event_id` or `user_id` values missing from PostgreSQL parent tables, tripping FK constraints. | Added PostgreSQL existence checks before insert to cleanly nullify absent optional `outbox_event_id` / `user_id` FK references (`test_delivery_receipt_nullifies_missing_outbox_fk_on_postgresql`). |
| **`check` constraint mismatch on `ingest-batch` (`BUG-012` area)** | Inserting/expiring opportunities from automation returned PostgreSQL CHECK violation (`503`). | Automation payload used non-enum strings instead of PostgreSQL `chk_opportunities_verification_status` values. | Normalized strictly to `'accessible_verified'`, `'newly_discovered'`, and `'expired_or_removed'` (`test_n8n_outbox_postgres_live.py`). |
| **`gemini-3.1-flash-lite-preview` HTTP `503` Exhausting All API Keys (`6b547e9` / `BLOCKER-006`)** | During upstream Google Cloud preview outages (`503`), `GeminiClient` rotated through *every* API key on the broken preview model (`attempts=8`), burning budget before ever trying healthy fallback models. | Loop continued across keys on `503` instead of failing over models immediately. | Changed `generate_content_with_meta()` (`integrations/gemini.py`) to immediately `break` into fallback model list (`gemini-flash-lite-latest`, `gemini-flash-latest`, `gemini-3.5-flash*`, max 7 models / 10 attempts) on `404`/`500`/`503`/timeout. |
| **React2Shell Web CVE (`ac7b990`, `1d2d031`)** | Critical Next.js / React vulnerability advisory impacted earlier Next `15.2.x`. | Older package pins in `apps/web/package.json`. | Upgraded to **`Next.js 15.5.29`** and **`React 19.0.9`**, rebuilt, and redeployed Vercel Production. |
| **Sentry Unredacted Inline Email (`BLOCKER-007` / `f9b8769`)** | Live Sentry test (`NEXTERAS-BACKEND-F`) revealed literal `email=leak@example.com` inside an exception message string even though structured JSON `user.email` keys were scrubbed. | Regex scrubbers only matched API tokens (`Bearer`, `AIza`, `re_`, `phc_`, `sntry*`) and dictionary keys, not inline email substrings. | Added email regex scrubbing (`\b[A-Za-z0-9._%+\-]+@...`) to both `apps/api/app/core/observability.py` and `apps/web/src/lib/observability/sentry-scrub.ts` + unit tests. |
| **Windows `ProactorEventLoop` breaking `AsyncPostgresSaver`** | Running Playwright subprocesses + LangGraph `AsyncPostgresSaver` together crashed on Windows with a `psycopg` async `ProactorEventLoop` error. | `psycopg` async requires `SelectorEventLoop`, whereas Windows Chromium automation requires `ProactorEventLoop`. | Built `_SyncPostgresAsyncAdapter` (`orchestrator.py:127-245`) wrapping sync `PostgresSaver` via `asyncio.to_thread` + `asyncio.Lock` seamlessly when `ProactorEventLoop` is detected. |
| **n8n Cloud `If v1` & `executeWorkflowTrigger v1.1` Stalls (`BUG-013`, `670a981`)** | Imported `If v1` condition nodes stalled `Signature Valid?` inside n8n Cloud v3.4.1, `$env` threw blocked reference errors, and `executeWorkflowTrigger v1.1` threw validation errors without `inputSource`. | Exported workflow schemas targeted older node versions and `$env`. | Switched to `$vars` + pure-JS SHA-256 HMAC fallback (`4a12e67`), set `"inputSource": "passthrough"` across 9 sub-workflows, and upgraded `5` conditional workflows to native `If v2.2` schema (`670a981`). |
| **Supabase PgBouncer Prepared Statement Crash (`db/session.py`)** | Connecting `asyncpg` through Supabase's pooled port `6543` raises `DuplicatePreparedStatementError` under transaction pooling. | `asyncpg` caches prepared statements by default. | `build_asyncpg_connect_args()` detects PgBouncer / port `6543` and sets `statement_cache_size=0`, while stripping `sslmode`/`pgbouncer`/`channel_binding` URL params cleanly. |
| **Next.js 15 Loopback Prefetch & Console Errors** | Public landing pages logged unauthenticated RSC errors during dev hover/mount. | Next.js 15 `<Link>` prefetches protected `/overview` / `/opportunities` routes, hitting middleware redirect; plus `127.0.0.1` vs `localhost` normalization. | Added `prefetch={false}` on public `<Link>` CTAs targeting protected routes and preserved `x-forwarded-host` via `buildSameOriginRedirectUrl`. |
| **Docker Worker Image Bloat (`fd28150`)** | Initial ML + Playwright Docker worker image reached `8.68 GB`. | Default PyTorch pulled full CUDA GPU libraries + redundant Chromium full browser layers. | Switched `Dockerfile.worker` to PyTorch CPU wheel index (`--index-url .../whl/cpu`) + Playwright Chromium `--only-shell` -> shrank image by **58%** to **`3.6 GB`**. |

---

## 2. Key Architectural Decisions & Alternatives Considered

1. **PostgreSQL + `pgvector` (Single Database) vs Pinecone / Qdrant + PostgreSQL:**
   - **Why Chosen:** Keeps relational eligibility rules (`CGPA`, `graduation_year`, `is_active`) and vector cosine similarity (`embedding_minilm_384 <=> vec`) inside a **single ACID SQL query**, eliminating dual-write drift and extra paid hosting.
   - **Tradeoff:** Above ~1M–10M vectors on a single Supabase Free/Pro instance, dedicated vector DBs scale memory horizontally better.
2. **Fine-Tuned `all-MiniLM-L6-v2` (384-d) vs Gemini Cloud Embeddings (`text-embedding-004` / `gemini-embedding-001` 768-d):**
   - **Why Chosen:** Eliminates external embedding API latency/rate limits during batch backfills, uses half the vector RAM/index size (`384` vs `768`), and lets NexteRaS specialize representations to Indian B.Tech profiles via contrastive fine-tuning (`minilm-nexteras-v1`).
   - **Tradeoff:** Requires packaging CPU PyTorch (~3.6 GB worker image) inside `nexteras-worker`.
3. **Deterministic Eligibility Rules + Lexical/DeBERTa NLI vs Prompting an LLM to Decide Eligibility:**
   - **Why Chosen:** Zero hallucination tolerance for legal/academic rules (`0%` false-eligible guarantee vs probabilistic LLM math).
4. **Separate Slim API Container vs Heavy ML Worker Container (`Railway`):**
   - **Why Chosen:** `nexteras-api` stays fast and lightweight (`uvicorn`, `asyncio`, no `torch` RAM overhead) serving REST/WebSocket requests, while `nexteras-worker` runs CPU PyTorch embeddings + Playwright Chromium asynchronously via Redis/ARQ (`ARQ_MAX_CONCURRENT_TASKS=1` preventing OOM).
   - **Tradeoff:** `/api/v1/ml/*` endpoints return `503` on the slim API container unless ML packages are installed in that runtime (`[VERIFIED]`: intentional separation).
5. **n8n Cloud + Transactional Outbox vs Custom Python Cron Scripts Only:**
   - **Why Chosen:** Visual workflow auditability, native Resend/retry nodes, zero DB secret exposure (`N8N_SERVICE_TOKEN` + HMAC webhook only), and strict separation from M11 human approval routes.
6. **Subdomain Isolation on `terrafluxapp.xyz` (`BLOCKER-004`) vs Buying a New Domain:**
   - **Why Chosen:** Preserved existing `terrafluxapp.xyz` `@`/`www`/`api` records untouched while deploying production frontend (`nexteras.terrafluxapp.xyz`), API (`api.nexteras.terrafluxapp.xyz`), and Resend mail subdomain (`mail.nexteras.terrafluxapp.xyz`) with zero extra domain spend.

---

## 3. Remaining Honest Limitations & Unverified Edge Surfaces

1. **Synthetic ML Evaluation Datasets (`ml/`):** MiniLM fine-tuning (`48` triplets) and evaluation suites (`24` multilingual queries, `9` NLI claims, `8` eligibility cases) are **synthetic (`is_synthetic: true`)**; real student interaction logs have not yet been fed back into training.
2. **Cold-Started Supervised Ranker & Disabled Live DeBERTa in Slim API:** `LightGBM`/`XGBoost` ranker awaits `500–1,000` labeled sessions; `ENABLE_PRETRAINED_NLI=False` keeps production sync resume tailoring on `LexicalConsistencyFallbackBackend` (safe against false claims, conservative on paraphrasing `33.3%` recall).
3. **Minor Frontend Polish & Gaps Remaining:**
   - `/forgot-password` redirects after email confirmation to `/settings`, which currently lacks a "Set/Update New Password" form (`[PARTIALLY IMPLEMENTED]`).
   - Full UI localization translates `VoiceDrawer`, regional Noto fonts, and Gemini responses, while dashboard headings/nav remain English (`next-intl` not wired).
   - `AgentEventStream.tsx` retains 3 static telemetry sub-widgets (hardcoded `64ms` latency, static sparkline heights, hardcoded `100.0%` NLI badge), `agentData.ts` contains two stale tool description strings (`BGE Embeddings`, `format_ats_latex`), and some landing/agent components keep stale `"7 Native Languages"` copy.
   - `VoiceOrb.tsx`, `HeroActions.tsx`, `RoleSwitcher` component, `@opportunity-os/design-tokens`, `lib/mock-data/students.ts` & `opportunities.ts` (except tests), and `google-genai` package are unused at runtime.
4. **Supabase Free Plan Backups (`BLOCKER-003`):** Hosted Supabase `bmaousfsdtqudvmbbhmb` has no automated daily platform snapshots—requires manual `pg_dump` before schema migrations.
5. **Minor Code Hygiene Items:** `apps/api/app/api/v1/router.py` uses `!=` instead of `hmac.compare_digest` on `X-Olostep-Secret` webhook header; `5` `tasks/jobs.py` helpers and `10+` secondary/internal HTTP routes lack direct isolated unit tests in `apps/api/tests/`.
