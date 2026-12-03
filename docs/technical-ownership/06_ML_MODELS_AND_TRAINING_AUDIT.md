# 06 — Machine Learning Models & Training Audit

Honest engineering rule for NexteRaS: **never claim a model was trained when it wasn't, and never hide when a deterministic rule engine is doing the job instead of neural ML.** This audit documents every ML model and algorithm actually implemented across `ml/` and `apps/api/app/`.

---

## 1. Honest Inventory of All 6 Registered ML Components (`ml/model_configs/ml_registry.yaml`)

| Registry Key | Actual Implementation / Model Name | Model Family / Method | Training Status (Truth) | Where It Runs |
|---|---|---|---|---|
| `semantic_matcher` | `ml/artifacts/minilm-nexteras-v1` (from `sentence-transformers/all-MiniLM-L6-v2`) | Siamese BERT (`BertModel`: 6 layers, 12 heads, hidden 384, mean pooling, L2 normalize) | **FINE-TUNED ON CPU** on **synthetic** dataset (`matching_curriculum_v2`, 48 train triplets). `[VERIFIED IMPLEMENTED]` `[VERIFIED TESTED]` | ARQ worker (`Dockerfile.worker`) + `ml/` + API subprocess bridge in dev |
| `multilingual_encoder` | `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` | Multilingual Transformer Bi-Encoder (384-d) | **PRETRAINED INFERENCE-ONLY** (plus deterministic script detection & Hinglish transliteration normalization in `ml/src/multilingual/preprocessing.py`). `[VERIFIED IMPLEMENTED]` `[VERIFIED TESTED]` | `ml/` & `/api/v1/ml/multilingual/understand` (when `ml.src` loaded) |
| `evidence_nli_verifier` | Active Default: `LexicalConsistencyFallbackBackend` (`lexical-number-and-overlap-fallback-v1`). Optional: `cross-encoder/nli-deberta-v3-small` | Active: Heuristic numeric/negation/token-overlap checks. Optional: DeBERTa-v3 Cross-Encoder NLI | DeBERTa is **PRETRAINED INFERENCE-ONLY** (`ENABLE_PRETRAINED_NLI=False` by default). Production resume tailoring & agent `M09` call the **lexical heuristic fallback**. `[VERIFIED IMPLEMENTED]` / `[VERIFIED CONFIGURED]` | Lexical runs anywhere (even slim API); DeBERTa only in `ml/` or worker when flag enabled |
| `resume_structured_extractor` | `ResumeExtractionService` (`ml/src/extraction/extractor.py` & `apps/api/app/services/resume_parser.py`) | `pymupdf` / `python-docx` + regex + `CANONICAL_SKILLS` word-boundary taxonomy (+ optional `GeminiJSONBackend`) | **DETERMINISTIC RULE-BASED** (`resume_parser.py` sets `llm_backend=None`). No trained weights. `[VERIFIED IMPLEMENTED]` `[VERIFIED TESTED]` | Both slim FastAPI container (`apps/api`) and `ml/` |
| `deterministic_eligibility` | `DeterministicEligibilityEngine` (`ml/src/eligibility/engine.py`) & `EligibilityService` | Hard relational rules (batch, degree/branch aliases, CGPA, AICTE % conversion, backlogs, deadline, location, citizenship) | **100% RULE-BASED / ZERO ML** by design for auditability. `[VERIFIED IMPLEMENTED]` `[VERIFIED TESTED]` | FastAPI API, n8n internal matching, LangGraph `M06`, `ml/` |
| `opportunity_ranker` | Active: `DeterministicOpportunityRanker` (`ml/src/ranking/baseline_ranker.py`). Planned: `supervised_pipeline.py` (LightGBM/XGBoost GBDT) | Active: 6-factor linear weighted sum (`0.35` semantic, `0.25` skills, `0.15` prefs, `0.10` urgency, `0.10` source, `0.05` comp). Planned: GBDT ranker | Active ranker is **HEURISTIC LINEAR SCORING (NO ML TRAINING)**. GBDT LambdaRank/Pointwise pipeline is **[PLANNED / NOT IMPLEMENTED]** (`MIN_LABELED_SESSIONS = 500–1000` missing). | `ml/` & `/api/v1/ml/rank-opportunities` |

---

## 2. Deep-Dive on the Fine-Tuned Model (`minilm-nexteras-v1`)

Verified directly from `ml/scripts/train_minilm.py`, `ml/model_configs/minilm_cpu_finetune.yaml`, `ml/artifacts/minilm-nexteras-v1/README.md`, and `ml/experiments/runs/latest_minilm_training_report.json`:

1. **Base Model & Architecture:**
   - Started from Hugging Face `sentence-transformers/all-MiniLM-L6-v2` (a 6-layer, 12-head, 30,522-vocab BERT encoder distilled for sentence similarity, ~91 MB saved `.safetensors` weights).
   - Output: `384`-dim vector via mean pooling + L2 unit-norm normalization (`Similarity: cosine`, max sequence length `256` tokens).
2. **Actual Training Dataset (Honest Disclosure):**
   - `is_synthetic_data: true` — **NO real production student clicks were used to train this model.**
   - Curated `matching_curriculum_v2`: `48` training `(anchor, positive, negative)` triplets (student profiles paired with matching internships and domain-disjoint hard negatives across `backend_systems`, `data_analytics`, `ai_nlp_speech`, `hardware_vlsi`, `embedded_robotics`, `frontend_ui`), `16` validation pairs (`32` corpus docs), and `24` held-out test queries (`48` corpus docs).
3. **Training Hyperparameters & Runtime:**
   - **Hardware/Software:** CPU (`torch 2.15.0+cpu`, 6 CPU threads, no CUDA GPU).
   - **Loss Function:** `MultipleNegativesRankingLoss` (`scale=20.0`, `cos_sim`, treats in-batch other positives + explicit hard negatives as contrastive negatives).
   - **Optimizer & Schedule:** `adamw_torch_fused`, `learning_rate = 2.5e-5`, `epochs = 5`, `batch_size = 8`, linear LR decay, `warmup_ratio = 0.1`, `weight_decay = 0.01`, `seed = 42`.
   - **Training Cost:** `780.88 seconds` (~13.0 minutes); peak RSS RAM `842.0 MB` during training (`867.9 MB` eval).
   - **Training/Validation Loss Curve (Model Card `README.md`):**
     - Epoch 1 (`step 6`): Train `0.2168` / Val `0.1303`
     - Epoch 2 (`step 12`): Train `0.1474` / Val `0.0903`
     - Epoch 3 (`step 18`): Train `0.0351` / Val `0.0805`
     - Epoch 4 (`step 24`): Train `0.0118` / Val `0.0737`
     - Best validation checkpoint selected at **Epoch 5** (`selection_score = 1.0799`).
4. **Evaluated Impact (`latest_minilm_training_report.json` on untouched 24-query / 48-doc synthetic test split):**
   - `Recall@1`: `0.7917` (base pretrained) -> **`1.0000`** (fine-tuned, `+0.2083`)
   - `MRR@10`: `0.8958` -> **`1.0000`** (`+0.1042`)
   - `nDCG@10`: `0.9231` -> **`1.0000`** (`+0.0769`)
   - Positive-vs-Negative Cosine Margin: `+0.0982` -> **`+0.2357`** (`+0.1375`)
   - Starter-set regression check (`8` queries / `12` docs): `Recall@1` stayed `1.0000`, margin rose above `0.2009`.
5. **Known Limitations:**
   - Binary weights (`ml/artifacts/minilm-nexteras-v1/*.safetensors`) are gitignored; `Dockerfile.worker` relies on local build context copying or runtime download/fallback (`SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2")`) if artifact folder isn't present in CI/clean clones.
   - `max_seq_length=256` truncates very long job descriptions (why `opportunity_text.py` packs title/org/skills first).

---

## 3. Honest Evaluation Metrics for Other Subsystems (`ml/evaluation/latest_evaluation_report.json`)

| Subsystem | Benchmark & Sample Size (`is_synthetic: true`) | Measured Results | Honest Caveats |
|---|---|---|---|
| **Multilingual Encoder** (`paraphrase-multilingual-MiniLM-L12-v2`) | `24` queries across 7 languages + Hinglish (`6` corpus docs, 3 queries/lang) | Overall `Recall@1 = 0.50`, `Recall@5 = 1.00`, `MRR@10 = 0.666`, `nDCG@10 = 0.748`. Per-lang `Recall@1`: `en=1.0`, `hinglish=1.0`, `hi=0.6667`, `ta=0.6667`, `bn=0.3333`, `kn=0.3333`, `te=0.0`, `ml=0.0`. | Peak RSS **`1,227.9 MB`** (`+699.6 MB` delta). Because `bn`, `kn`, `ml`, `ta`, `te` have weak zero-shot @1 precision (`weak_or_fallback_recommended_languages`), NexteRaS uses script detection + translation normalization / Gemini before dense retrieval. |
| **Pretrained NLI Cross-Encoder** (`cross-encoder/nli-deberta-v3-small`) | `9` synthetic claims (`3` supported, `3` contradicted, `3` insufficient_evidence) | Accuracy **`0.8889`** (`8/9`), `false_supported_rate = 0.0`, `6.11s` total latency, peak RSS **`1,207.7 MB`**. | 1 insufficient-evidence claim was predicted as `contradicted`. Disabled by default in slim API (`ENABLE_PRETRAINED_NLI=False`). |
| **Lexical NLI Fallback** (`LexicalConsistencyFallbackBackend`) | Same `9` synthetic claims | Accuracy **`0.7778`** (`7/9`), `false_supported_rate = 0.0`, `10.72 ms` total latency, peak RSS `532.7 MB` (zero heavy model load). | `contradicted` = `100%`, `insufficient_evidence` = `100%`, `supported` = `33.3%` (`2/3` paraphrased supported claims conservatively marked `insufficient_evidence` because lexical word overlap was `< 0.72`). Safe against hallucinations, strict on paraphrasing! |
| **Resume Extractor** (`ResumeExtractionService`) | `4` synthetic resumes | `schema_validity = 1.0`, `skill_precision/recall/F1 = 1.0`, `0` unsupported extractions, `90.88 ms`. | **Discrepancy resolved:** `ml/reports/NEXTERAS_COMPLETE_ML_ENGINEERING_REPORT.md` incorrectly states `.docx` is not implemented, whereas both `ml/src/extraction/extractor.py` and `apps/api/app/services/resume_parser.py` implement `.docx` extraction via `python-docx`. |
| **Deterministic Eligibility Engine** | `8` synthetic edge-case tests | Accuracy **`1.0`** (`8/8`), `0%` false-eligible, `1.33 ms`. | Assumes student/posting fields follow normalized taxonomy aliases; flags ambiguous subjective phrases as `unable_to_verify` instead of guessing. |
| **Deterministic Ranker** | `6` synthetic candidates -> `3` ranked + `3` excluded | `Precision@1 = 1.0`, `nDCG@3 = 1.0`, `0` eligibility violations, `0.97 ms`. | Hand-tuned weights, not learned from click/apply conversions. |

---

## 4. Why NexteRaS Separates ML & Rule Engines Instead of Using One LLM for Everything

- **Latency & Cost:** Encoding a student profile with CPU MiniLM takes ~60–240 ms and searches thousands of opportunities via PostgreSQL HNSW in milliseconds with **zero per-token API bill**.
- **Correctness Guarantees:** LLMs hallucinate eligibility math (e.g., rounding `CGPA 6.8` to `7.0` or missing active backlog bans). NexteRaS's `DeterministicEligibilityEngine` guarantees `0%` false-eligible recommendations.
- **Anti-Hallucination Resume Grounding (`M09`):** Even when generative AI suggests tailored resume bullets, `verify_claim_against_premise()` checks numeric & lexical entailment against the student's real Career Passport before saving `tailored_content` (blocking invented percentages or fake metrics).
- **Resource Protection (`ResourceManagedModelCache`):** On constrained containers (e.g., 2–4 GB RAM), keeping `ML_MAX_LOADED_MODELS=1` prevents PyTorch (`~600 MB`) + Multilingual (`~1.2 GB`) + DeBERTa (`~1.2 GB`) from OOM-crashing the server simultaneously.
