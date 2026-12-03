# NexteRaS — ML & Vector Pipeline Completion Plan

## 1. Current Operational State & Root Cause Resolved (`G7`)

Previously:
- `apps/api/.venv` ran Python 3.13 without `torch`/`sentence-transformers`, while `ml/.venv` ran CPU `torch==2.15.0+cpu` + `sentence-transformers==6.3.0` on Python 3.11 with NexteRaS's fine-tuned `minilm-nexteras-v1` checkpoint (`384`-d, loading cleanly offline in ~15s cold / <50ms warm).
- `app.state.embedding_adapter` was never initialized in `apps/api/app/main.py`, so `POST /api/v1/opportunities/discover` could not encode free-text search queries unless a user had an existing `student_embeddings` row.
- `process_uploaded_resume()` in [jobs.py](file:///d:/ai%20career%20intelligence%20autonomous%20system/apps/api/app/tasks/jobs.py) called nonexistent `adapter.encode_texts()`, silently leaving `student_embeddings` at `0` rows.

## 2. Implemented Resolution

1. **`CanonicalEmbeddingAdapter` Local Bridge & Strict Fallback Guard ([embeddings.py](file:///d:/ai%20career%20intelligence%20autonomous%20system/apps/api/app/ml/embeddings.py)):**
   - Keeps in-process `SemanticMatcher` and `SentenceTransformer` priority order intact for Docker worker (`Dockerfile.worker`) and CI offline unit tests (`allow_subprocess_bridge=False` default).
   - Enables `allow_subprocess_bridge=True` in local non-production `app.state.embedding_adapter` and ARQ worker startup when `ml/.venv` is installed locally, generating authentic 384-d L2-normalized float32 embeddings using NexteRaS's checkpoint cleanly across Python 3.13 <-> 3.11 boundaries.
2. **Automatic Student Vector Sync ([profiles.py](file:///d:/ai%20career%20intelligence%20autonomous%20system/apps/api/app/services/profiles.py), [resumes.py](file:///d:/ai%20career%20intelligence%20autonomous%20system/apps/api/app/services/resumes.py), [jobs.py](file:///d:/ai%20career%20intelligence%20autonomous%20system/apps/api/app/tasks/jobs.py)):**
   - Fixed `jobs.py` to call `adapter.embed_one(raw_text)[0]`.
   - Wired `try_upsert_student_embedding()` cleanly after `StudentProfileService.upsert_student_profile()` and `ResumeService.upload_resume()` inside isolated nested savepoints so semantic matching always reflects latest skills & resume text without blocking profile saves if ML weights are unavailable.
3. **Opportunity Backfill (`backfill_missing_embeddings`):**
   - Idempotent keyset-paginated ARQ cron every 15 minutes (`minute={0, 15, 30, 45}`) checks content hash & model version alignment and backfills missing `opportunity_embeddings.embedding_minilm_384`.
4. **Honest Supervised GBDT Gate (`MIN_LABELED_SESSIONS_FOR_GBDT = 500`):**
   - `deterministic-weighted-ranker-v1` remains active with explainable eligibility & vector similarity weights; zero synthetic click/apply data or fabricated GBDT accuracy metrics are invented before `>= 500` real anonymized interaction sessions accumulate.
