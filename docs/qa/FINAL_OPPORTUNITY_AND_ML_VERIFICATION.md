# NexteRaS — Final Opportunity Discovery & ML Pipeline Verification

**Audited Release:** `a6b8b6aaaa3de32b8edabaff3e4982c4fdb463c0` (`a6b8b6a`)  
**Routes & Services:** `/opportunities`, `/opportunities/[id]`, `/notifications`, `/api/v1/ml/*`, `nexteras-worker` (`Dockerfile.worker`), `ml/` (`ml/.venv`)

---

## 1. Opportunity Discovery, Research & Catalog (`OPP-01`–`OPP-05`)

| Test ID | Verification Scope | Live Evidence & Findings | Final Status |
|---|---|---|---|
| `OPP-01` | Catalog, Filter A11y, Env Query Init & Cursor Pagination | Fixed missing `id`/`name`/`aria-label` on `#filter-*` selects & cursor dedup (`cff227e` -> `9bcdbb2`), plus URL `?environment=simulation` initialization (`8e057ec` -> `b43d278`). Retested live: `60 -> 120 -> 180` unique cards (`0` dupes), `Mumbai` filter (`6`), `Remote` (`54`), `FastAPI` (`6`), `/opportunities?environment=simulation` showed `Showing 3 matches` Sandbox cards immediately, `0` console/a11y errors. | **RETEST PASSED** |
| `OPP-02` | Semantic / Hybrid Discovery | Compared `POST /api/v1/opportunities/discover` for `"distributed backend FastAPI Python"` vs `"frontend React UI Tailwind"` (`25` hits each): returned distinct intent-ranked results (`200`). *(Note: `semanticScore: null` appears on slim API responses when `student_embeddings` row is absent until worker indexing runs.)* | **PASS** |
| `OPP-03` | Live Web Research (`Olostep` + `Crustdata`) & Freshness | Triggered live research `"AI Intern Hyderabad"` -> ingested `12` results, `9` new (`totalAccepted: 800 -> 804`), verified persisted real Env A listings; `POST /research/verify-freshness` checked `15` (`10` active, `0` expired). | **PASS** |
| `OPP-04` | Detail, Deterministic Eligibility, Save & `.ics` Calendar | Evaluated `19bdda09-9c04-4d5f-a406-a6ae02d4fe2f` (`32.5`, ineligible explanation for `2029` batch), toggled Save/Unsave across reload, fixed `Deadline TBD` hiding `.ics` (`cff227e` -> `9bcdbb2`), verified `GET /calendar.ics` -> `200 text/calendar`. | **RETEST PASSED** |
| `OPP-05` | Notifications Center & Watchtower Monitors | Bell showed `2`; SSRF `.local` URL blocked (`422`); created `[AUDIT-TEST]` monitor (`201`) -> reloaded -> paused (`200`) -> deleted (`204`) -> reloaded `[]`. | **PASS** |

---

## 2. ML Subsystem, Slim-API Degradation & Worker Verification (`OPP-06`)

### 2.1 Slim-API Graceful Degradation Defect & Fix (`309256f`/`7bc44c1` -> `5a8e981`)
- **Defect Discovered:** In `Dockerfile.api` (slim web image without `torch`), `/api/v1/ml/health` and ML routes previously crashed with unhandled `500 ModuleNotFoundError: No module named 'torch'` because `ml.src` existed on disk while `torch` was excluded to keep API image size/RAM small.
- **Root-Cause Fix:** Added `importlib.util.find_spec("torch")` detection in `apps/api/app/ml/adapter.py` and updated `apps/api/app/api/v1/ml.py` + `apps/api/tests/integration/test_ml_routes.py`.
- **Live & Local Retest Evidence:**
  - Authenticated Chrome `GET /api/v1/ml/health` on `5a8e981`: **`200`** (`status: "degraded_api_only"`, `mlAvailable: false`, clean CORS headers).
  - Authenticated `POST /api/v1/ml/extract-resume`: **`503`** RFC 7807 JSON with valid CORS headers (no traceback crash).
  - Unauthenticated probe (`13:43:57Z`): `GET /api/v1/ml/health` returns **`401`** (`urn:problem:unauthorized`).
  - Railway `nexteras-worker` (`Dockerfile.worker`, `torch` + `all-MiniLM-L6-v2`): deployment `19c83380-aeda-447c-8f76-c07591ada842` **`ACTIVE`** on `a6b8b6a` (baseline worker logs loaded `103/103` model weights).

### 2.2 Automated ML Suite Verification (`task-1463` vs Slim Env)
- **Full ML Environment (`ml/.venv/Scripts/python.exe -m pytest ...`, `task-1463`):** **`25 passed in 12.27s`** across `test_extraction.py` (`6`), `test_multilingual.py` (`3`), `test_eligibility.py` (`4`), `test_verification.py` (`3`), `test_ranking.py` (`2`), `test_dataset_and_metrics.py` (`4`), and `test_services_and_registry.py` (`3`).
- **Slim API Environment Observation (`apps/api/.venv`, `task-1455`):** `23 passed, 2 failed` strictly in `test_services_and_registry.py` due to intentional absence of `torch` inside `apps/api/.venv` (`configure_cpu_runtime` imports `torch`), matching production split architecture (`nexteras-api` vs `nexteras-worker`).
- **Deferred ML Items:** `DEF-02` Supervised GBDT Ranker (active ranker is `DeterministicOpportunityRanker`) and `DEF-05` Pretrained DeBERTa NLI in live API (lexical NLI fallback active on `/resume/tailor`).
