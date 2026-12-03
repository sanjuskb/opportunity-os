# NexteRaS — Phase 4: Environment A Catalog & ML Embedding Readiness

**Executed:** 2026-11-30  
**Targets Verified:** Hosted Supabase (`HOSTED_DIRECT_URL`) and Local PostgreSQL 17 (`127.0.0.1:54332`)

---

## 1. Live Ingestion & Embedding Backfill Execution

1. **Database Driver Fix Found & Applied (`apps/api/app/db/session.py`):**
   - Discovered `normalize_async_database_url()` preserved libpq-specific `?sslmode=require` and `?pgbouncer=true` flags, which caused `asyncpg.connect()` to raise `TypeError: connect() got an unexpected keyword argument 'sslmode'`.
   - Fixed `normalize_async_database_url()` to map `sslmode` -> `ssl` and strip incompatible libpq/PgBouncer flags, and added `build_asyncpg_connect_args()` (`statement_cache_size=0` for port `6543` / `pgbouncer=true`).
   - Verified with `pytest tests\unit\test_db_session.py -v` (**`4 passed in 12.67s`**).
2. **Circular Import Fix (`apps/api/app/automation/playwright_runner.py`):**
   - Importing `app.automation.playwright_runner` before `app.agents` previously raised `ImportError` due to top-level `from app.agents.contracts import record_agent_event` re-entering `app.agents.__init__`. Replaced with lazy `_emit_agent_event()` helper so both import orders succeed cleanly.
3. **Controlled Live Hosted Environment A Ingestion (`IntelligenceService.research_opportunities`):**
   - Query: `"Python FastAPI Software Engineering Intern"`, `country="India"`, `city="Bengaluru"`, `category="internship"`, `limit=5`, `enrich_companies=True`.
   - Observed result: **`9` newly discovered opportunities** + `1` deduplicated (`0` noise filtered), `10` sources recorded (`builtin.com`, `in.linkedin.com`, `www.linkedin.com`, `myinternships.in`, `roleburst.com`, `akshoraailabs.com`, `www.vestval.com`, `careers.isocodelabs.com`, `0110.design`, `careers.valura.ai`), `usage_stats`: `requests=2, errors=0, credits_consumed=30, total_latency_ms=15232`, plus live Crustdata enrichment (`organizations`: `63 -> 69`, `opportunity_sources`: `68 -> 74`).
4. **Canonical `384`-d MiniLM ML Backfill (`ml/.venv` Offline Checkpoint):**
   - Model resolved via `SemanticMatcher(device="cpu")`: `ml/artifacts/minilm-nexteras-v1` (`using_finetuned_checkpoint=true`, `model_id="sentence-transformers/all-MiniLM-L6-v2"`, `model_version="1.0.0-nexteras-v1"`, dimension `384`).
   - Encoded `46` unique normalized texts in one offline batch (`HF_HUB_OFFLINE=1`) and persisted **`45` opportunities + `1` owner student embedding (`5d4087ee...`)** on Hosted Supabase and **`33` opportunities + `1` owner student embedding** on Local PG17.

---

## 2. Final Verification Results

| Check | Hosted Supabase Result | Local PG17 Result | Status |
| :--- | :---: | :---: | :--- |
| Active Environment A (`real`) `embedding_status='ready'` | **`139 / 139` (`100%`)** | **`130 / 130` (`100%`)** | **Verified** |
| Active Environment B (`simulation`) `embedding_status='ready'` | **`3 / 3` (`100%`)** | **`3 / 3` (`100%`)** | **Verified** |
| Failed / Missing active embeddings | **`0`** | **`0`** | **Verified** |
| Organizations / Opportunity Sources (`Hosted`) | **`69` / `74`** | **`63` / `68`** | **Verified** |
| City & Category Filter (`Bengaluru` + `internship` + `real`) | **`50` items returned** (top sample: `Backend Engineering Intern (Python & FastAPI) \| 0110 Design`) | Parity verified | **Verified** |
| Vector Cosine Similarity Search (`384`-d `embedding_minilm_384`) | Top-5 `real` matches (`0.7063`..`0.6683`, top result matches Hyderabad/Remote + Software Intern) | — | **Verified** |
| Eligibility Engine (`5d4087ee...` vs `6b055f44...`) | `status="eligible"`, `score=66.96`, matched `Python` + `batch_matched` + `degree_matched` + `location_matched` | — | **Verified** |
| Environment A Autonomous Submission Safety Guard | `assert_sandbox_opportunity_allowed()` -> HTTP **`403`** (`urn:problem:real_external_submission_forbidden`, `exec_mode="external_manual"`) | Verified in unit/integration | **Verified** |
