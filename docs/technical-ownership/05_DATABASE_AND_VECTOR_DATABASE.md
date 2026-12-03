# 05 — Database, PostgreSQL Security & pgvector Architecture

NexteRaS uses **Hosted Supabase PostgreSQL 17.12** (`bmaousfsdtqudvmbbhmb`, `ap-northeast-1`) in production and **Docker `pgvector/pgvector:pg17`** (`127.0.0.1:54332`) in local development. Database DDL is owned strictly by **14 ordered SQL migrations** under `supabase/migrations/` (`20261123000001` through `20261201000001`), mirrored by SQLAlchemy 2.0 ORM models in `apps/api/app/models/entities.py`.

---

## 1. Complete Table Inventory (38 `public` Tables + `auth` & `storage`)

### 1.1 Identity, Profiles & Governance (6 Tables)
| Table (`public.*`) | Primary Key & Foreign Keys | Purpose & Key Columns | RLS Status |
|---|---|---|---|
| `profiles` | `id` (`UUID`, FK -> `auth.users.id`) | Base account record (`email`, `full_name`, `avatar_url`, `preferred_language`, `user_role`, `role_verification_status`, `verified_organization_id`, `verified_university_name`, `welcome_sent_at`). Trigger `on_auth_user_created` auto-creates rows on signup. | Enabled; owner `SELECT` + column-restricted `UPDATE (full_name, avatar_url, preferred_language)` |
| `student_profiles` | `id`, `user_id` (`UNIQUE` FK -> `profiles.id`) | Core academic profile (`college_name`, `degree`, `branch`, `graduation_year`, `cgpa`, `current_academic_year`, `active_backlogs`, `experience_months`, `citizenship`, `skills TEXT[]`, `preferred_locations TEXT[]`, `open_to_relocate`, links, goals, languages). | Enabled; owner `SELECT/INSERT/UPDATE/DELETE` |
| `education` | `id`, `student_id` (FK -> `student_profiles.id`) | Additional school/college entries (`institution`, `degree`, `field_of_study`, `start_year`, `end_year`, `score`). | Enabled; owner via `student_profiles.user_id` |
| `skills` | `id`, `name UNIQUE` | Seeded canonical skill catalog (`name`, `category`). | Enabled; public `SELECT` (`anon, authenticated`) |
| `user_preferences` | `id`, `user_id` (`UNIQUE` FK -> `profiles.id`) | Notification & job preferences (`preferred_roles`, `preferred_locations`, `remote_only`, `min_stipend`, `email_digest`, `email_urgent`, `whatsapp_urgent`, `whatsapp_verified`, `calendar_invites`, `timezone`, `quiet_hours_start=22`, `quiet_hours_end=7`, `unsubscribed_all`). | Enabled; owner `SELECT/INSERT/UPDATE/DELETE` |
| `role_upgrade_requests` | `id`, `user_id` (FK -> `profiles.id`), `reviewed_by` (FK -> `profiles.id`) | Requests for `company` or `university` role (`requested_role`, `organization_name`, `work_email`, `verification_evidence`, `status`). | Enabled; owner `SELECT/INSERT` only (approvals happen in backend service) |

### 1.2 Career Passport, Resumes & Verification (5 Tables)
| Table (`public.*`) | Primary Key & Foreign Keys | Purpose & Key Columns | RLS Status |
|---|---|---|---|
| `career_passports` | `id`, `student_id` (`UNIQUE` FK -> `student_profiles.id`) | Structured JSONB arrays (`verified_achievements`, `coursework`, `certifications`, `projects`, `work_experience`, `last_updated`). | Enabled; owner via `student_profiles` |
| `university_verifications` | `id`, `student_profile_id` (`UNIQUE` FK -> `student_profiles.id`), `verified_by_user_id` (FK -> `profiles.id`) | Institutional attestation written by verified university officers (`status`, `credential_type`, `notes`, `verified_at`). *(Replaces unbuilt DigiLocker/NAD gateway.)* | Enabled; authenticated `SELECT` only |
| `resumes` | `id`, `user_id` (FK -> `profiles.id`) | Master resumes & upload metadata (`title`, `master_content JSONB`, `storage_bucket`, `storage_path`, `original_filename`, `mime_type`, `file_size_bytes`, `file_sha256`, `raw_text`, `extraction_status`, `extraction_confidence`). | Enabled; owner CRUD |
| `resume_versions` | `id`, `resume_id` (FK -> `resumes.id`) | Immutable snapshots on every edit/generate/upload (`version_number`, `content JSONB`, `pdf_url`). | Enabled; owner `SELECT/INSERT` |
| `resume_customizations` | `id`, `resume_id` (FK -> `resumes.id`), `opportunity_id` (FK -> `opportunities.id`) | Job-tailored resume snapshots (`tailored_content JSONB`, `alignment_score`). | Enabled; owner `SELECT/INSERT` |

### 1.3 Opportunities, Environments A/B, Research & Vector Search (8 Tables)
| Table (`public.*`) | Primary Key & Foreign Keys | Purpose & Key Columns | RLS Status |
|---|---|---|---|
| `organizations` | `id`, `domain UNIQUE` | Enriched companies from Crustdata (`name`, `industry`, `headcount_range`, `funding_stage`, `description`, `hiring_velocity_score`, `is_verified`, `crustdata_payload JSONB`, `last_enriched_at`). | Enabled; public `SELECT` |
| `simulation_companies` | `id`, `slug UNIQUE` | Environment B fictional partners (`kaveri-cloud-labs-sandbox`, `nalanda-finops-sandbox`, `deccan-robotics-sandbox`). | Enabled; public `SELECT` |
| `opportunities` | `id`, `organization_id` (FK -> `organizations.id`), `simulation_company_id` (FK -> `simulation_companies.id`) | Real (Env A) + Sandbox (Env B) opportunities. `CHECK` constraints enforce `opportunity_environment IN ('real','simulation')`, parity with `is_simulated`, `application_execution_mode IN ('external_manual','sandbox_autonomous','internal_direct')`, and `verification_status IN ('accessible_verified','newly_discovered','expired_or_removed')`. | Enabled; public `SELECT` |
| `opportunity_eligibility` | `id`, `opportunity_id` (`UNIQUE` FK -> `opportunities.id`) | Structured criteria (`eligible_batches INT[]`, `eligible_degrees TEXT[]`, `eligible_branches TEXT[]`, `min_cgpa`, `required_skills`, `preferred_skills`, `allowed_locations`, `remote_allowed`, `max_active_backlogs`, `min_experience_months`, `required_citizenship`). | Enabled; public `SELECT` |
| `opportunity_embeddings` | `id`, `opportunity_id` (`UNIQUE` FK -> `opportunities.id`) | Canonical `embedding_minilm_384 vector(384)` + legacy `embedding vector(768)` + pipeline state (`embedding_model_id`, `embedding_model_version`, `content_hash`, `embedding_status IN ('pending','ready','failed')`, `error_message`, `retry_count >= 0`). | Enabled; **0 client policies** (backend `service_role` only) |
| `student_embeddings` | `id`, `user_id` (`UNIQUE` FK -> `profiles.id`) | Canonical `embedding_minilm_384 vector(384)` per student profile (`content_hash`, `embedding_model_id`). | Enabled; owner `SELECT` only |
| `opportunity_sources` | `id` | Domain crawl ledger (`provider`, `domain`, `last_scraped_at`, `status`, `last_response_code`, `requests_count`). | Enabled; **0 client policies** |
| `olostep_usage_logs` | `id`, `user_id` (FK -> `profiles.id`) | Telemetry for Olostep search/scrape/map/monitor API calls (`operation_type`, `results_found`, `results_filtered_noise`, `latency_ms`). | Enabled; owner `SELECT` |

### 1.4 Applications, Approvals, Agents, Voice, Notifications & Automation (11 Domain + 4 Checkpointer Tables)
| Table (`public.*`) | Key Foreign Keys & Purpose | RLS Status |
|---|---|---|
| `saved_opportunities` | `(user_id, opportunity_id)` UNIQUE -> Bookmarked opportunities + `notes`. | Enabled; owner CRUD |
| `applications` | `(user_id, opportunity_id)` UNIQUE -> Pipeline status (`discovered` -> `drafting` -> `ready_for_review` -> `approved` -> `submitted`), `confirmation_code`, `questionnaire_answers JSONB`. | Enabled; owner `SELECT`, draft `INSERT/DELETE` (`20261126000003` revoked client `UPDATE`!) |
| `approval_requests` | `session_id`, `user_id`, `opportunity_id` -> Mandatory M11 human gate (`action_type`, `payload_summary JSONB`, `status`, `user_decision_at`, `rejection_reason`). | Enabled; owner `SELECT` only (backend transitions) |
| `agent_sessions` | `user_id` -> LangGraph execution session (`agent_type`, `state JSONB`, `is_active`). | Enabled; owner `SELECT` only |
| `agent_events` | `session_id` (FK -> `agent_sessions.id`) -> Telemetry log entries (`node_name`, `event_type`, `payload JSONB`). | Enabled; owner `SELECT` only |
| `browser_execution_logs` | `approval_request_id`, `session_id` -> Playwright step history & `screenshot_url` paths. | Enabled; owner `SELECT` only |
| `conversations` & `conversation_messages` | `user_id`, `conversation_id` -> Persisted AI Copilot text chat history (`role`, `content`, `language`). | Enabled; owner CRUD / `SELECT+INSERT` |
| `voice_sessions` | `user_id` -> Gemini Live / voice interaction logs (`detected_language`, `audio_duration_seconds`, `transcript`, `status`). | Enabled; owner `SELECT+INSERT` |
| `interview_sessions` | `user_id` -> Mock interview `target_role`, `questions`, `responses`, `feedback`, `overall_score`. | Enabled; owner CRUD |
| `notifications` & `opportunity_monitors` | `user_id` -> In-app alerts (`is_read`) and Watchtower company monitors (`target_organization`, `criteria JSONB`). | Enabled; `notifications`: owner `SELECT` + `UPDATE (is_read)` only; `monitors`: owner CRUD |
| `analytics_events` | `user_id` -> Backend audit & funnel telemetry (`event_name`, `event_metadata JSONB`). | Enabled; owner `INSERT` |
| `automation_outbox_events` & `automation_delivery_logs` | Reliable n8n webhook outbox (`idempotency_key UNIQUE`, `status`, `retry_count`, `next_attempt_at`) & delivery receipts (`outbox_event_id` SET NULL, `provider_message_id`). | Enabled; `outbox`: **0 client policies** (`REVOKE ALL FROM anon, authenticated`); `delivery_logs`: owner `SELECT` |
| `checkpoints`, `checkpoint_blobs`, `checkpoint_writes`, `checkpoint_migrations` | Created by `langgraph-checkpoint-postgres` (`PostgresSaver.setup()`); stores LangGraph graph state between agent steps & M11 pauses. | Enabled (`20261130000001`); **`REVOKE ALL FROM anon, authenticated`** (`service_role` only) |

### 1.5 Supabase Auth & Storage Schema
- **`auth.users`:** Managed by Supabase GoTrue. Trigger `on_auth_user_created` fires `AFTER INSERT` -> `public.handle_new_user()` (`SECURITY DEFINER SET search_path = public, pg_temp`), inserting into `public.profiles`.
- **`storage.buckets` (`resumes`) & `storage.objects`:** Private bucket (`public = false`, `file_size_limit = 5MB`, MIME allowlist `pdf`, `docx`, `txt`, `md`, `json`) protected by 4 RLS policies enforcing `(storage.foldername(name))[1] = auth.uid()::text`.

---

## 2. How `pgvector` Works in NexteRaS (Simple Beginner Explanation)

1. **What is a vector database and what do embeddings represent?**
   - Normal SQL search checks exact characters (`WHERE description ILIKE '%python%'`). If a student writes *"I build backend APIs with Node and Express"* and an internship asks for *"RESTful server development using TypeScript"*, keyword search misses the match because zero words match verbatim.
   - An **embedding** turns text into a list of **384 numbers** (a point in 384-dimensional math space) representing *meaning*. Texts about similar technical topics point in almost the same direction in space.
   - **`pgvector`** adds a `vector(384)` data type and fast similarity operators directly into PostgreSQL so NexteRaS does **not** need a separate vector database like Pinecone or Qdrant.
2. **Which model & dimensions are actually used?**
   - **Active Model:** Fine-tuned **`sentence-transformers/all-MiniLM-L6-v2`** (`ml/artifacts/minilm-nexteras-v1`, version `1.0.0-nexteras-v1`), producing **384-dimensional** L2-normalized vectors stored in `embedding_minilm_384`.
   - **Legacy Unused Column:** `opportunity_embeddings.embedding vector(768)` (originally for Gemini embeddings) + IVFFlat index `idx_embeddings_vector` remain nullable in schema for zero-data-loss migration compatibility (`20261125000001`), but active queries never write or search it.
3. **Why HNSW index instead of IVFFlat (`20261125000001` & `20261127000002`)?**
   - Partial **HNSW** indexes (`USING hnsw (embedding_minilm_384 vector_cosine_ops) WHERE embedding_minilm_384 IS NOT NULL`) work accurately even when the table starts small or rows are updated incrementally—unlike IVFFlat (`lists = 100`), which requires training centroids on populated data and degrades if built on an empty table.
4. **How Similarity Search Connects with PostgreSQL:**
   - Because vectors live in PostgreSQL inside `opportunity_embeddings`, `EmbeddingRepository.search_similar_by_vector()` joins vectors directly with `public.opportunities` and `public.opportunity_eligibility` in **one ACID SQL query**, filtering out inactive roles (`is_active = TRUE`) and non-ready vectors (`embedding_status = 'ready'`) before scoring!

---

## 3. Real End-to-End Vector Trace (Verified in `router.py`, `opportunities.py`, `embeddings.py`)

1. **Input Text Construction:**
   - When student saves/updates their profile (`PUT /api/v1/users/me/student-profile` or `PATCH /api/v1/career-passport/canonical`), `build_canonical_student_text()` formats college, degree, branch, graduation year, skills, projects, interests, and goals into canonical text (e.g., `"B.Tech CSE 2027 | Skills: Python, FastAPI, PostgreSQL | Interests: Backend systems"`).
   - When an opportunity is ingested, `build_canonical_opportunity_text()` formats title, organization, location, type, required skills, and description.
2. **Embedding Generation & Storage:**
   - `CanonicalEmbeddingAdapter.encode()` tokenizes up to 256 tokens through `ml/artifacts/minilm-nexteras-v1`, runs mean pooling + L2 normalization, and outputs `list[float]` of length `384`.
   - `EmbeddingRepository.upsert_student_embedding()` / `upsert_opportunity_embedding()` stores the vector in `embedding_minilm_384` along with a SHA-256 `content_hash` (so unchanged records aren't recomputed unnecessarily).
3. **Vector Retrieval at Discovery Time (`POST /api/v1/opportunities/discover`):**
   - `OpportunityService.discover()` encodes `request.query` (or falls back to the stored `StudentEmbedding.embedding_minilm_384` vector).
   - `EmbeddingRepository.search_similar_by_vector()` validates `len(vec) == 384`, computes `OpportunityEmbedding.embedding_minilm_384.cosine_distance(validated)` (PostgreSQL `<=>` operator), filters `embedding_status = 'ready'` and `Opportunity.is_active = TRUE`, orders ascending by cosine distance, and converts `cosine_similarity = 1.0 - distance`.
4. **Final Application Usage:**
   - Each retrieved candidate is immediately evaluated deterministically by `EligibilityService.evaluate_loaded()` (checking CGPA, backlogs, batch year, degree, skill overlap) and returned to `/opportunities` with a transparent match score and explanation—ensuring vector similarity never falsely marks an ineligible student as eligible.
