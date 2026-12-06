# System Design Document
## (Architecture, Database, and Module Design)
### NexteRaS (*Opportunity OS*) — AI Career Intelligence & Autonomous Employability System
**Version 1.0**  
*Prepared as technical architecture specification for Engineering, B.Tech SE Lab & 41st IEC Evaluation*  
**Team `SyNtRax`** (`Sanjay [Leader]`, `Nikhil`, `Ramaraju`, `Ravi`, `Akshaya`) — B.V. Raju Institute of Technology (BVRIT)

---

## Table of Contents

- [1. Introduction](#1-introduction)
  - [1.1 Purpose](#11-purpose)
  - [1.2 Scope](#12-scope)
- [2. System Architecture](#2-system-architecture)
  - [2.1 Architectural Style](#21-architectural-style)
  - [2.2 High-Level Architecture Overview](#22-high-level-architecture-overview)
  - [2.3 Deployment View](#23-deployment-view)
- [3. Database Design](#3-database-design)
  - [3.1 Entity-Relationship Overview](#31-entity-relationship-overview)
  - [3.2 Table Schemas (All Implemented Tables & Buckets)](#32-table-schemas)
- [4. Module Design](#4-module-design)
- [5. User Interface Design](#5-user-interface-design)
- [6. Data Flow Overview](#6-data-flow-overview)

---

## 1. Introduction

### 1.1 Purpose

This System Design Document translates all functional, non-functional, AI safety, and governance requirements specified in the NexteRaS SRS into a complete technical blueprint covering layered distributed architecture, PostgreSQL 17/`pgvector` database schemas across all `15` migrations, modular backend/frontend/ML/agentic decomposition, `38`-route user-interface structure, and end-to-end data flows. It documents every implemented component faithfully from live production `a6b8b6a` through `04f4013` (`HEAD`).

### 1.2 Scope

The design covers:
- The Next.js `15.5.29` / React `19.0.9` Presentation Layer (`apps/web`) and typed workspace libraries (`packages/*`).
- The FastAPI Python `3.13` Business Logic, LangGraph Orchestrator (`M01`–`M14`), Gemini Voice/Copilot Gateway, and Playwright Headless Chromium API service (`apps/api`, `132` route handlers).
- The decoupled CPU ML & ARQ Asynchronous Worker (`nexteras-worker`, `10` tasks / `6` cron schedules, `all-MiniLM-L6-v2` / `minilm-nexteras-v1`).
- Hosted Supabase PostgreSQL `17.12` (`pgvector 384-d HNSW`, RLS, `40` public SQL tables across `15` migrations + `3` LangGraph checkpoint tables + `2` private Storage buckets).
- External AI/web providers (`Google Gemini`, `Olostep`, `Crustdata`), `15` **n8n Cloud** workflows (`WF-00a`–`WF-10`), **Resend** custom SMTP, and **Sentry EU / PostHog US** IP-scrubbed observability.

---

## 2. System Architecture

### 2.1 Architectural Style

NexteRaS implements a **modular, event-driven multi-tier service architecture** separating:
1. **Presentation & Edge Security Layer:** SSR/CSR React web application with Edge middleware (`middleware.ts`), TanStack Query caching, Zustand client UI state, and WebGL/Web Audio browser runtimes.
2. **Core API, Agentic & Browser Automation Layer (`nexteras-api`):** Stateless REST/SSE/WebSocket ASGI service enforcing JWT authentication, RBAC, RFC 7807 `ProblemDetailError`, deterministic ML gates, stateful LangGraph orchestration (`PostgresSaver`), and isolated Environment B Chromium runs (explicitly excluding PyTorch to stay within container RAM limits).
3. **Asynchronous Compute & Heavy ML Layer (`nexteras-worker` + `Redis`):** Dedicated CPU PyTorch worker executing `384-d` vector backfills, Olostep/Crustdata catalog polling, analytics rollups, and signed HMAC-SHA256 transactional outbox webhook dispatch.
4. **Data, Auth & Storage Layer (`Hosted Supabase`):** Relational PostgreSQL `17.12` with `pgvector` HNSW indexes, row-level security, private S3-backed object storage (`resumes`, `company-documents`), and Supabase Auth.
5. **External Workflow & Notification Orchestration Layer (`n8n Cloud` + `Resend`):** Stateless webhook consumers verifying HMAC signatures and `300s` replay bounds while keeping all DB secrets, `service_role` credentials, and `M11` human approval permissions strictly out of n8n.

### 2.2 High-Level Architecture Overview

```text
[ Student / Company / University / Admin Client Browser (360px - 1440px) ]
        │  HTTPS (REST / SSE)  +  WSS (16kHz / 24kHz PCM Audio)
        ▼
[ Vercel Edge & Next.js 15.5.29 SSR Middleware (apps/web — 38 Routes) ]
   ├── @supabase/ssr (PKCE Google/GitHub/LinkedIn, 6-Digit OTP, Password, token_hash Reset)
   ├── Three.js EcosystemCampus + Lazy Spline (Desktop >=1024px) | VoiceDrawer
   ├── @opportunity-os/api-client + TanStack Query + Sentry (@sentry/nextjs) + PostHog
        │  Bearer Supabase JWT
        ▼
[ Railway nexteras-api (FastAPI + Uvicorn + LangGraph M01-M14 + Playwright Chromium) ]
   ├── SecurityHeadersMiddleware + Redis/Local Rate Limiter + SSRF validate_public_http_url
   ├── Gemini Client (REST 9-Tool Copilot / M14 Grading / Multi-Model Failover + Live Audio WS)
   ├── Olostep API v1 + Crustdata API + Deterministic Eligibility & Lexical NLI Verifier
   ├── LangGraph StateGraph (11 Nodes + M11 interrupt() + PostgresSaver) & Env B Runner
        │                                  │
        ▼                                  ▼
[ Hosted Supabase (PG 17.12 + pgvector + RLS) ]    [ Railway Redis (GETDEL 30s Tickets + ARQ Queue) ]
   ├── 40 Public SQL Tables + 3 LangGraph Checkpoints         ▲
   └── Private Buckets: `resumes`, `company-documents`          │
        ▲                                                       ▼
        └────────[ Railway nexteras-worker (ARQ + CPU PyTorch minilm-nexteras-v1) ]
                     │  Transactional Outbox (`X-NexteRaS-Signature` HMAC-SHA256, 300s guard)
                     ▼
                 [ n8n Cloud (15 Published Workflows: WF-00a .. WF-10) ]
                     ├── Resend REST & SMTP (`notifications@mail.nexteras.terrafluxapp.xyz`, SPF/DKIM)
                     └── Read-Only/Notification Callbacks (`X-NexteRaS-Service-Token`, M11 = 403)
```

### 2.3 Deployment View

- **Frontend Hosting (`Vercel`):** Project `nexteras` (`sanjus-projects-ad03de60`) deployed at `https://nexteras.terrafluxapp.xyz` (`CNAME -> vercel-dns-017.com`) and `https://nexteras-eosin.vercel.app`, Root Directory `apps/web`, auto-building from `main`.
- **Backend API & Worker (`Railway`):** Project `victorious-warmth` (`production`) running:
  - `nexteras-api` (`infra/docker/Dockerfile.api`: `python:3.13-slim`, `uv`, Playwright headless Chromium shell + `libatomic1`, live at `https://api.nexteras.terrafluxapp.xyz`).
  - `nexteras-worker` (`infra/docker/Dockerfile.worker`: `3.6 GB` image with CPU `torch`, `sentence-transformers`, cached `minilm-nexteras-v1`, Chromium).
  - `Redis` (`redis-volume`) powering ARQ tasks, rate limiting, and `GETDEL` voice tickets.
- **Database, Auth & Object Storage (`Supabase ap-northeast-1`):** Instance `bmaousfsdtqudvmbbhmb` (`PG 17.12`, `pgvector`), `15` synced migrations, Custom SMTP via `smtp.resend.com:465`.
- **DNS Isolation (`Gen.xyz` `terrafluxapp.xyz`, `domainid=126365`):** Uses dedicated subdomains (`nexteras`, `api.nexteras`, `send.mail.nexteras`, `rsend.mail.nexteras`, `resend._domainkey.mail.nexteras`) without modifying existing legacy Terraflux records (`@`, `www`, `api`, `_railway-verify.api`).
- **Automation, Monitoring & CI/CD:** `n8n Cloud` (`sanjusk.app.n8n.cloud`), `Resend` (`df645cb9-...`), `Sentry EU DE` (`nexteras-frontend` `4512526832435280`, `nexteras-backend` `4512526832631888`), `PostHog US` (`project/781302`), and GitHub Actions (`ci.yml`: `frontend-checks`, `backend-checks`, `ml-verify`, `security-checks` Gitleaks).

---

## 3. Database Design

### 3.1 Entity-Relationship Overview

The PostgreSQL `17.12` schema models six tightly linked domains governed by RLS (`rowsecurity=true`) and `auth.users(id)` foreign-key cascades:
1. **Identity, Profile & Preferences:** Each `auth.users` row triggers creation of `profiles` (role, onboarding flag, verified org/university links), linked 1:1 to `user_preferences` (DPDP quiet hours & opt-outs), `student_profiles`, `career_passports` (1:1 with `student_profiles`), `student_embeddings` (`vector(384)`), `education` (1:N), and `role_upgrade_requests` (1:N).
2. **Opportunities, Organizations & Vector Catalog:** `organizations` (with Crustdata firmographics + CIN/GSTIN/Udyam verification workflow) and `simulation_companies` (3 allowlisted Env B partners) link 1:N to `opportunities` (locked by CHECK constraints separating `real`/`external_manual` from `simulation`/`sandbox_autonomous`), each pairing with `opportunity_eligibility`, `opportunity_embeddings` (`vector(768)` + HNSW-indexed `vector(384)`), `saved_opportunities`, `opportunity_sources`, and `olostep_usage_logs`.
3. **Resumes & Applications:** `resumes` stores private object metadata (`resumes` bucket, SHA-256, confidence, raw text) and branches into 1:N `resume_versions` and `resume_customizations`. `applications` uniquely pairs `(user_id, opportunity_id)` with optional `resume_id`, `questionnaire_answers`, and `NX-SBX-*` `confirmation_code`.
4. **Agents, Approvals, Playwright, Voice & Mock Interviews:** `agent_sessions` owns 1:N `agent_events`, `approval_requests` (`M11` human gate), and `browser_execution_logs` (pre/post screenshot paths), plus internal LangGraph `PostgresSaver` checkpoint tables (`checkpoints`, `checkpoint_blobs`, `checkpoint_writes`). `conversations` owns `conversation_messages`, paired with `voice_sessions`, `interview_sessions`, `opportunity_monitors`, `notifications`, and `analytics_events`.
5. **Transactional Outbox & Delivery:** `automation_outbox_events` (`UNIQUE idempotency_key`, retry backoff, `SKIP LOCKED`) links 1:N to `automation_delivery_logs`.
6. **Company Verification & University Governance (`04f4013`):** `organizations` owns 1:N `company_verification_documents` (`company-documents` bucket) and `company_verification_audit_logs`. `university_institutions` (seeded `BVRIT` / `bvrit.ac.in`) links 1:N to `university_admin_memberships`, `student_institution_affiliations` (consent scopes), `university_verifications`, and immutable `university_access_audit_logs`.

### 3.2 Table Schemas

#### Table: `profiles`
| Field | Type | Description |
| :--- | :--- | :--- |
| `id` | `UUID (PK, FK)` | References `auth.users(id)` (`ON DELETE CASCADE`) |
| `email` | `TEXT (UNIQUE)` | Primary user email address |
| `full_name` | `TEXT` | Full display name |
| `avatar_url` | `TEXT` | Optional OAuth/profile avatar URL |
| `preferred_language` | `VARCHAR(10)` | Active ISO language code (`en`, `hi`, `te`, `ta`, `kn`, `ml`, `bn`, `mr`, `gu`) |
| `user_role` | `VARCHAR(30)` | Active workspace role (`student`, `company`, `university`, `admin`) |
| `role_verification_status` | `VARCHAR(30)` | Role verification state (default `verified` for student; `pending` etc. for upgrades) |
| `verified_organization_id` | `UUID (FK)` | References `organizations(id)` for company recruiters |
| `verified_university_name` | `TEXT` | Verified college name for university placement coordinators |
| `welcome_sent_at` | `TIMESTAMPTZ` | Idempotency guard timestamp for `WF-01` welcome email |
| `onboarding_completed` | `BOOLEAN` | Enforced server onboarding completion flag (`30321c2`) |
| `onboarding_completed_at` | `TIMESTAMPTZ` | Timestamp when student finished 5-step onboarding |
| `created_at`, `updated_at` | `TIMESTAMPTZ` | Creation and modification timestamps |

#### Table: `student_profiles`
| Field | Type | Description |
| :--- | :--- | :--- |
| `id` | `UUID (PK)` | Unique student profile identifier |
| `user_id` | `UUID (FK)` | References `profiles(id)` |
| `college_name` | `TEXT` | Declared university / institute name |
| `degree`, `branch` | `TEXT` | Academic degree (e.g., `B.Tech`) and branch (e.g., `CSE`) |
| `graduation_year`, `current_academic_year` | `INT` | Graduation batch year and current year of study |
| `cgpa` | `NUMERIC(4,2)` | Cumulative GPA (`0.00–10.00`) |
| `active_backlogs`, `experience_months` | `INT` | Active backlogs count and prior experience in months |
| `state`, `citizenship`, `bio` | `TEXT` | Home state, nationality, and headline/summary |
| `skills`, `preferred_locations`, `interests`, `preferred_roles`, `preferred_industries`, `languages` | `TEXT[]` | Canonical arrays synchronized from onboarding, passport, and resume upload |
| `open_to_relocate` | `BOOLEAN` | Relocation willingness flag |
| `phone`, `linkedin_url`, `github_url`, `portfolio_url`, `career_goals` | `TEXT` | Canonical contact, external profile URLs, and career goal statement |
| `created_at`, `updated_at` | `TIMESTAMPTZ` | Audit timestamps |

#### Table: `education`
| Field | Type | Description |
| :--- | :--- | :--- |
| `id` | `UUID (PK)` | Education entry ID |
| `student_id` | `UUID (FK)` | References `student_profiles(id)` |
| `institution`, `degree`, `field_of_study` | `TEXT` | Academic institution, degree, and major |
| `start_year`, `end_year` | `INT` | Study period years |
| `score` | `TEXT` | Grade/CGPA/percentage text |
| `created_at` | `TIMESTAMPTZ` | Creation timestamp |

#### Table: `skills`
| Field | Type | Description |
| :--- | :--- | :--- |
| `id` | `UUID (PK)` | Canonical skill ID |
| `name` | `VARCHAR(100) (UNIQUE)` | Normalized skill name |
| `category` | `VARCHAR(50)` | Skill taxonomy category (default `technical`) |
| `created_at` | `TIMESTAMPTZ` | Creation timestamp |

#### Table: `user_preferences`
| Field | Type | Description |
| :--- | :--- | :--- |
| `id` | `UUID (PK)` | Preferences record ID |
| `user_id` | `UUID (UNIQUE, FK)` | References `profiles(id)` |
| `preferred_roles`, `preferred_locations` | `TEXT[]` | Matching filter preferences |
| `remote_only` | `BOOLEAN` | Remote-only work preference |
| `min_stipend` | `NUMERIC(10,2)` | Minimum stipend expectation |
| `notification_frequency` | `VARCHAR(20)` | Alert cadence (`instant`, `daily`, `weekly`, `paused`) |
| `email_digest`, `email_urgent`, `calendar_invites` | `BOOLEAN` | Email digest, urgent alert, and `.ics` calendar consent flags |
| `whatsapp_urgent`, `whatsapp_verified` | `BOOLEAN` | Opt-in WhatsApp flag & server verification state (`DEF-03`) |
| `whatsapp_phone`, `timezone` | `TEXT` | Optional WhatsApp phone and IANA timezone (default `Asia/Kolkata`) |
| `quiet_hours_start`, `quiet_hours_end` | `SMALLINT` | DPDP do-not-disturb hours (`22`–`7` IST) |
| `unsubscribed_all` | `BOOLEAN` | Global RFC 8058 unsubscribe state |
| `created_at`, `updated_at` | `TIMESTAMPTZ` | Audit timestamps |

#### Table: `career_passports`
| Field | Type | Description |
| :--- | :--- | :--- |
| `id` | `UUID (PK)` | Career Passport ID |
| `student_id` | `UUID (UNIQUE, FK)` | References `student_profiles(id)` |
| `verified_achievements`, `coursework`, `certifications`, `projects`, `work_experience` | `JSONB` | Structured career portfolio entries used for ATS generation & NLI verification |
| `last_updated` | `TIMESTAMPTZ` | Last modification timestamp |

#### Table: `organizations`
| Field | Type | Description |
| :--- | :--- | :--- |
| `id` | `UUID (PK)` | Organization identifier |
| `name`, `domain` | `TEXT` | Company name and unique domain |
| `industry`, `headcount_range`, `funding_stage`, `description` | `TEXT` | Crustdata firmographic & profile attributes |
| `hiring_velocity_score` | `NUMERIC(5,2)` | Enriched hiring momentum score |
| `is_verified` | `BOOLEAN` | Publishing gate synced with `verification_status == 'VERIFIED'` |
| `crustdata_payload` | `JSONB` | Cached Crustdata response snapshot |
| `verification_status`, `company_type` | `VARCHAR` | `NOT_SUBMITTED`/`PENDING_REVIEW`/`UNDER_REVIEW`/`VERIFIED`/`REJECTED`/`NEEDS_MORE_INFORMATION` + legal type |
| `cin`, `gstin`, `udyam_number`, `mca21_record_status` | `VARCHAR` | Indian statutory IDs & manual review flag (`PLANNED_MANUAL_REVIEW`) |
| `website_url`, `official_domain`, `domain_verified`, `registered_address` | `TEXT / BOOLEAN` | Corporate web & domain alignment fields |
| `authorized_rep_name`, `_designation`, `_email`, `_phone` | `TEXT` | Authorized company representative contact details |
| `verification_notes`, `verification_review_notes`, `rejection_reason` | `TEXT` | Applicant notes and Admin reviewer remarks |
| `owner_user_id`, `verification_reviewed_by` | `UUID (FK)` | Owning recruiter and Admin reviewer references (`profiles(id)`) |
| `verification_submitted_at`, `verification_reviewed_at`, `last_enriched_at`, `created_at`, `updated_at` | `TIMESTAMPTZ` | Verification & enrichment audit timestamps |

#### Table: `simulation_companies`
| Field | Type | Description |
| :--- | :--- | :--- |
| `id` | `UUID (PK)` | Simulation partner ID |
| `slug` | `TEXT (UNIQUE)` | URL slug (`deccan-robotics`, `nalanda-ai`, `kaveri-cloud`) |
| `name`, `tagline`, `description`, `industry`, `headquarters` | `TEXT` | Fictional Environment B company profile |
| `logo_svg_url`, `banner_color`, `simulation_badge` | `TEXT` | Visual badge (`CONTROLLED SANDBOX SIMULATION`) |
| `hiring_announcements` | `JSONB` | Sample simulated announcements |
| `is_active` | `BOOLEAN` | Active partner visibility toggle |
| `created_at`, `updated_at` | `TIMESTAMPTZ` | Audit timestamps |

#### Table: `opportunities`
| Field | Type | Description |
| :--- | :--- | :--- |
| `id` | `UUID (PK)` | Opportunity identifier |
| `title`, `organization`, `location`, `type`, `description`, `stipend_or_salary` | `TEXT / VARCHAR` | Role metadata, full JD body, and compensation |
| `deadline`, `retrieval_timestamp`, `last_verified_at`, `verification_checked_at` | `TIMESTAMPTZ` | Deadline and web freshness audit timestamps |
| `source_url`, `source_provider`, `source_domain`, `source_type` | `TEXT / VARCHAR` | Full source URL provenance (`olostep`, `internal`, etc.) |
| `opportunity_environment`, `is_simulated`, `application_execution_mode` | `VARCHAR / BOOLEAN` | DB CHECK-locked separation (`real`/`external_manual` vs `simulation`/`sandbox_autonomous`) |
| `organization_id`, `simulation_company_id` | `UUID (FK)` | References `organizations(id)` or `simulation_companies(id)` |
| `verification_status`, `verification_http_status`, `verification_error` | `VARCHAR / INT / TEXT` | `accessible_verified` / `newly_discovered` / `expired_or_removed` sweep state |
| `content_hash`, `confidence_score` | `TEXT / NUMERIC` | SHA-256 deduplication hash & source confidence |
| `country`, `state`, `city`, `work_mode`, `experience_level` | `TEXT / VARCHAR` | Structured location (`India`), work mode, and seniority |
| `is_active`, `raw_data`, `created_at` | `BOOLEAN / JSONB / TIMESTAMPTZ` | Active listing flag and raw provider payload |

#### Table: `opportunity_eligibility`
| Field | Type | Description |
| :--- | :--- | :--- |
| `id` | `UUID (PK)` | Eligibility rule record ID |
| `opportunity_id` | `UUID (FK)` | References `opportunities(id)` |
| `eligible_batches`, `eligible_academic_years` | `INT[]` | Allowed graduation years & study years |
| `eligible_degrees`, `eligible_branches`, `allowed_locations` | `TEXT[]` | Allowed academic streams and geographic cities |
| `min_cgpa`, `max_active_backlogs`, `min_experience_months` | `NUMERIC / INT` | Quantitative academic/backlog/experience cutoffs |
| `remote_allowed`, `required_citizenship` | `BOOLEAN / TEXT` | Remote flag and nationality requirement |
| `required_skills`, `preferred_skills` | `TEXT[]` | Mandatory and bonus skill arrays |
| `created_at` | `TIMESTAMPTZ` | Creation timestamp |

#### Table: `opportunity_sources`
| Field | Type | Description |
| :--- | :--- | :--- |
| `id` | `UUID (PK)` | Source tracker ID |
| `provider`, `domain`, `status` | `VARCHAR / TEXT` | Provider (`olostep`, `crustdata`), domain, health (`healthy`) |
| `last_scraped_at`, `updated_at`, `scrape_frequency_hours` | `TIMESTAMPTZ / INT` | Crawl schedule and last execution time |
| `last_response_code`, `requests_count`, `last_error` | `INT / TEXT` | Telemetry counters and last HTTP error |

#### Table: `olostep_usage_logs`
| Field | Type | Description |
| :--- | :--- | :--- |
| `id` | `UUID (PK)` | Telemetry log ID |
| `user_id` | `UUID (FK)` | Optional triggering user (`profiles(id)`) |
| `operation_type` | `VARCHAR(30)` | CHECK in (`search`, `scrape`, `answer`, `crawl`, `map`, `batch`, `monitor`, `verify`) |
| `query_or_url`, `country_code`, `location_filter` | `TEXT / VARCHAR` | Search query or target URL with India geo filters |
| `http_status`, `results_found`, `results_accepted`, `results_filtered_noise`, `latency_ms` | `INT` | Discovery yield and noise-filtering telemetry |
| `error_message`, `created_at` | `TEXT / TIMESTAMPTZ` | Failure details and log timestamp |

#### Table: `opportunity_embeddings` & `student_embeddings`
| Field | Type | Description |
| :--- | :--- | :--- |
| `id` | `UUID (PK)` | Embedding record ID |
| `opportunity_id` / `user_id` | `UUID (UNIQUE, FK)` | References `opportunities(id)` (`opportunity_embeddings`) or `profiles(id)` (`student_embeddings`) |
| `embedding` / `embedding_minilm_384` | `vector(768)` / `vector(384)` | Legacy `768-d` plus HNSW-indexed `384-d` MiniLM cosine vector |
| `embedding_model_id`, `embedding_model_version`, `content_hash` | `TEXT` | Model provenance (default `all-MiniLM-L6-v2` / `minilm-nexteras-v1`) and SHA-256 skip cache |
| `embedding_status`, `retry_count`, `error_message`, `created_at`, `updated_at` | `VARCHAR / INT / TEXT / TIMESTAMPTZ` | `pending`/`ready`/`failed` worker backfill state (`opportunity_embeddings`) |

#### Table: `saved_opportunities` & `applications`
| Field | Type | Description |
| :--- | :--- | :--- |
| `saved_opportunities` (`id`, `user_id`, `opportunity_id`, `saved_at`, `notes`) | `UUID / TIMESTAMPTZ / TEXT` | Bookmarked opportunities per student |
| `applications.id` | `UUID (PK)` | Application ID (unique per `(user_id, opportunity_id)`) |
| `user_id`, `opportunity_id`, `resume_id` | `UUID (FK)` | Student, opportunity, and attached resume references |
| `status`, `submission_method` | `VARCHAR(50)` | Lifecycle state (`drafting`, `ready_for_review`, `approved_ready_for_dispatch`, `submitted`, etc.) and method (`manual`, `sandbox_portal`) |
| `applicant_notes`, `confirmation_code`, `questionnaire_answers` | `TEXT / JSONB` | Application Memory answers, notes, and `NX-SBX-*` receipt code |
| `applied_at`, `created_at` | `TIMESTAMPTZ` | Submission and creation timestamps |

#### Table: `resumes`, `resume_versions` & `resume_customizations`
| Field | Type | Description |
| :--- | :--- | :--- |
| `resumes` (`id`, `user_id`, `title`, `master_content JSONB`) | `UUID / VARCHAR / JSONB` | Canonical editable resume record |
| `resumes` storage metadata (`storage_bucket`, `storage_path`, `original_filename`, `mime_type`, `file_size_bytes`, `file_sha256`) | `TEXT / BIGINT` | Private Supabase `resumes` bucket pointer (`<= 5 MB`) and integrity hash |
| `resumes` parsing (`raw_text`, `extraction_status`, `extraction_confidence`, `created_at`, `updated_at`) | `TEXT / VARCHAR / NUMERIC` | Extracted text, parser status (`valid`), and confidence (`0.819`) |
| `resume_versions` (`id`, `resume_id`, `version_number`, `content JSONB`, `pdf_url`, `created_at`) | `UUID / INT / JSONB` | Versioned snapshots on edit |
| `resume_customizations` (`id`, `resume_id`, `opportunity_id`, `tailored_content JSONB`, `alignment_score NUMERIC(5,2)`, `created_at`) | `UUID / JSONB / NUMERIC` | NLI-verified, opportunity-tailored bullet variants and alignment score |

#### Table: `agent_sessions`, `agent_events`, `approval_requests` & `browser_execution_logs`
| Field | Type | Description |
| :--- | :--- | :--- |
| `agent_sessions` (`id`, `user_id`, `agent_type`, `state JSONB`, `is_active`, `created_at`) | `UUID / VARCHAR / JSONB / BOOLEAN` | Active/completed LangGraph workflow state thread |
| `agent_events` (`id`, `session_id`, `node_name`, `event_type`, `payload JSONB`, `created_at`) | `UUID / VARCHAR / JSONB` | Streamed node transition & guardrail telemetry (`SSE`) |
| `approval_requests` (`id`, `session_id`, `user_id`, `opportunity_id`, `action_type`, `payload_summary JSONB`, `status`, `user_decision_at`, `rejection_reason`, `created_at`) | `UUID / VARCHAR / JSONB / TIMESTAMPTZ` | `M11` human-in-the-loop gate records (`pending`, `approved`, `rejected`, `executed`) |
| `browser_execution_logs` (`id`, `approval_request_id`, `session_id`, `step_description`, `action_type`, `target_selector`, `screenshot_url`, `is_success`, `error_message`, `executed_at`) | `UUID / TEXT / BOOLEAN` | Playwright DOM fill (`prepare`) and post-submit (`submit`) screenshots & execution audit |
| LangGraph Checkpointer (`checkpoints`, `checkpoint_blobs`, `checkpoint_writes` — Migration `20261130000001`) | `LangGraph PostgresSaver` | RLS-hardened binary state checkpoints for deterministic `interrupt()` / `resume()` |

#### Table: `conversations`, `conversation_messages`, `voice_sessions` & `interview_sessions`
| Field | Type | Description |
| :--- | :--- | :--- |
| `conversations` (`id`, `user_id`, `title`, `created_at`) | `UUID / TEXT / TIMESTAMPTZ` | Persisted AI Copilot chat threads |
| `conversation_messages` (`id`, `conversation_id`, `role`, `content`, `language`, `created_at`) | `UUID / VARCHAR / TEXT` | Ordered multi-language turn history |
| `voice_sessions` (`id`, `user_id`, `detected_language`, `audio_duration_seconds`, `transcript`, `status`, `created_at`) | `UUID / VARCHAR / NUMERIC / TEXT` | Metadata & transcripts (raw audio bytes are strictly volatile, never persisted) |
| `interview_sessions` (`id`, `user_id`, `target_role`, `language`, `questions JSONB`, `responses JSONB`, `feedback JSONB`, `overall_score NUMERIC(5,2)`, `status`, `created_at`) | `UUID / VARCHAR / JSONB / NUMERIC` | Mock Interview Q&A, rubric feedback arrays, and composite score (`M14`) |

#### Table: `notifications`, `opportunity_monitors` & `analytics_events`
| Field | Type | Description |
| :--- | :--- | :--- |
| `notifications` (`id`, `user_id`, `title`, `message`, `type`, `is_read`, `created_at`) | `UUID / VARCHAR / TEXT / BOOLEAN` | In-app notification inbox & bell counter |
| `opportunity_monitors` (`id`, `user_id`, `target_organization`, `criteria JSONB`, `is_active`, `created_at`) | `UUID / VARCHAR / JSONB / BOOLEAN` | SSRF-validated Olostep Watchtower company monitors |
| `analytics_events` (`id`, `user_id`, `event_name`, `event_metadata JSONB`, `created_at`) | `UUID / VARCHAR / JSONB` | Platform KPI snapshots and worker rollups |

#### Table: `automation_outbox_events`, `automation_delivery_logs` & `role_upgrade_requests`
| Field | Type | Description |
| :--- | :--- | :--- |
| `automation_outbox_events` (`id`, `event_type`, `event_version`, `aggregate_type`, `aggregate_id`, `user_id`, `idempotency_key UNIQUE`, `payload JSONB`, `status`, `retry_count`, `max_retries`, `next_attempt_at`, `last_error`, `last_error_classification`, `dispatched_at`, `created_at`) | `UUID / VARCHAR / JSONB / INT / TIMESTAMPTZ` | Transactional outbox guaranteeing at-least-once signed delivery with retry backoff |
| `automation_delivery_logs` (`id`, `outbox_event_id`, `workflow_name`, `channel`, `user_id`, `idempotency_key UNIQUE`, `provider_message_id`, `status`, `error_code`, `delivered_at`, `created_at`) | `UUID / VARCHAR / TEXT / TIMESTAMPTZ` | Idempotent n8n / Resend / In-App delivery receipts |
| `role_upgrade_requests` (`id`, `user_id`, `requested_role`, `organization_name`, `work_email`, `verification_evidence`, `status`, `reviewed_by`, `reviewed_at`, `created_at`) | `UUID / VARCHAR / TEXT / TIMESTAMPTZ` | Company/University role elevation audit queue |

#### Table: Company Verification & University Governance Tables (`04f4013`)
| Table | Columns & Constraints | Description |
| :--- | :--- | :--- |
| `company_verification_documents` | `id (PK)`, `organization_id (FK)`, `uploaded_by_user_id (FK)`, `document_type` CHECK (`COI_MCA21`, `GST_CERTIFICATE`, `UDYAM_CERTIFICATE`, `DOMAIN_PROOF`, `AUTHORIZED_REP_ID`, `OTHER`), `original_filename`, `mime_type`, `file_size_bytes > 0`, `file_sha256`, `storage_bucket`, `storage_path`, `created_at` | Private `company-documents` bucket metadata for recruiter corporate proof |
| `company_verification_audit_logs` | `id (PK)`, `organization_id (FK)`, `actor_user_id (FK)`, `previous_status`, `new_status`, `action`, `notes`, `metadata JSONB`, `created_at` | Immutable corporate verification state transition log |
| `university_institutions` | `id (PK)`, `name`, `short_name`, `domain (UNIQUE)`, `aliases TEXT[]`, `city`, `state`, `is_demo_mode`, `verification_status` CHECK (`DEMO_ACTIVE`, `PENDING_OFFICIAL_VERIFICATION`, `OFFICIALLY_VERIFIED`), `created_at`, `updated_at` | Registered institutions (seeded for `B V Raju Institute of Technology (BVRIT)`, `bvrit.ac.in`) |
| `university_admin_memberships` | `id (PK)`, `user_id (UNIQUE, FK)`, `institution_id (FK)`, `admin_role`, `is_active`, `authorized_email`, `granted_by (FK)`, `created_at` | Binds Placement Officers strictly to their authorized institution |
| `student_institution_affiliations` | `id (PK)`, `student_profile_id (UNIQUE, FK)`, `user_id (UNIQUE, FK)`, `institution_id (FK)`, `declared_college_name`, `institutional_email_domain`, `affiliation_status` (`self_declared`, `domain_matched`, `institution_verified`), `consent_granted`, `consent_scope` (`none`, `academic_only`, `academic_and_applications`), `consent_updated_at`, `created_at`, `updated_at` | Explicit opt-in consent contract between student and campus placement cell |
| `university_verifications` | `id (PK)`, `student_profile_id (FK)`, `verified_by_user_id (FK)`, `status`, `credential_type`, `notes`, `verified_at`, `created_at` | Internal institutional credential attestation (`M07`) |
| `university_access_audit_logs` | `id (PK)`, `institution_id (FK)`, `actor_user_id (FK)`, `action`, `target_student_profile_id (FK)`, `filters_used JSONB`, `record_count`, `created_at` | Tamper-evident log of every university coordinator dashboard/record query |

**Private Storage Buckets:** `resumes` (`5 MB` limit, private RLS, signed URLs) and `company-documents` (`5 MB` limit, private RLS, signed URLs).

---

## 4. Module Design

- **4.1 Authentication & Route-Resolution Module (`apps/web/src/middleware.ts`, `route-guard.ts`, `redirect.ts`, `core/security.py`):** Handles Supabase PKCE OAuth, Email 6-digit OTP, scanner-safe `token_hash` reset, SSR fail-closed redirects (`307 -> /login`), open-redirect sanitization, CORS enforcement, JWT (`HS256`/`JWKS`) verification, and `resolvePostAuthRoute` enforcing `profiles.onboarding_completed` (`30321c2`).
- **4.2 Onboarding & Career Passport Module (`services/profiles.py`, `career_passports.py`, `repositories/student_profiles.py`):** Implements the 5-step onboarding persistence, idempotent `ensure_for_user` student row provisioning, dynamic completeness scoring, and unified Canonical Career Passport patching.
- **4.3 Resume Intelligence & Binary Export Module (`services/resumes.py`, `ml/src/extraction/`, `integrations/supabase_storage.py`):** Performs magic-byte/MIME validation, SHA-256 deduplication, private bucket upload/signed URL generation, PyMuPDF/`python-docx` parsing, automatic skill merging (`sync_to_profile=True` default), ATS scoring, NLI-filtered tailoring (`LexicalConsistencyFallbackBackend` live; DeBERTa offline), and `fpdf2`/`python-docx` export.
- **4.4 Discovery, Olostep & Crustdata Intelligence Module (`services/opportunities.py`, `intelligence.py`, `integrations/olostep.py`, `crustdata.py`):** Executes filtered cursor pagination, SSRF validation (`validate_public_http_url`), constant-time `hmac.compare_digest` webhook verification, Crustdata company enrichment, live Olostep discovery/freshness checks, and Watchtower CRUD.
- **4.5 ML Semantic Matching, Eligibility & Ranking Module (`ml/src/`, `apps/api/app/ml/adapter.py`, `api/v1/ml.py`):** Separates slim API graceful degradation (`find_spec("torch")` -> `200 degraded_api_only` / CORS `503`) from full CPU worker inference (`minilm-nexteras-v1` `384-d` cosine embeddings, `paraphrase-multilingual-MiniLM-L12-v2` with Hinglish/Indic fallback, `DeterministicEligibilityEngine` `M06`, and `DeterministicOpportunityRanker`).
- **4.6 LangGraph Multi-Agent Orchestrator (`M01`–`M14`, `apps/api/app/agents/orchestrator.py`, `contracts.py`):** Compiles the `11`-node `StateGraph` (`m01_supervisor_router` .. `m09_post_approval_monitor`) with PostgreSQL `PostgresSaver`, SSE telemetry emission (`/agents/sessions/{id}/stream`), `pause`/`resume`/`query` commands, and strict unpinned `simulation` locking (`DEF-BR-012`).
- **4.7 Human Gate (`M11`) & Playwright Sandbox Automation Module (`services/applications.py`, `services/approvals.py`, `automation/playwright_runner.py`, `api/v1/sandbox.py`):** Blocks Environment A automation (`403 real_external_submission_forbidden`, `manual_external_required`), pauses Environment B at `M11` (`langgraph.types.interrupt`), captures pre-submit DOM PNGs, and executes approved Sandbox submits with `_build_candidate_field_map` fallback (`a7e2f26`), `NX-SBX-*` receipts, post-submit PNGs, and strict zero CAPTCHA/MFA bypass.
- **4.8 Multilingual Voice & AI Copilot (`M13`) & Mock Interview (`M14`) (`integrations/gemini.py`, `voice/tickets.py`, `api/v1/voice.py`, `services/interview.py`):** Manages `30s` single-use Redis `GETDEL` WebSocket tickets, bidirectional `16/24 kHz` PCM Gemini Live audio streaming, `9`-tool REST chat with immediate `500`/`503`/timeout multi-key/model failover, and structured mock interview grading.
- **4.9 Background ARQ Worker, Transactional Outbox & n8n Cloud Module (`tasks/worker.py`, `jobs.py`, `embeddings.py`, `services/automation_outbox.py`, `api/v1/n8n_internal.py`, `infra/n8n/workflows/WF-00a..WF-10`):** Runs `10` worker jobs (`6` crons), signs outbox webhooks with HMAC-SHA256 + `300s` replay checks, strictly blocks n8n from `M11` approval (`403 m11_boundary_violation`), validates RFC 8058 unsubscribe and `22:00–07:00 IST` quiet hours, and delivers Resend custom-domain emails and `.ics` calendars.
- **4.10 Corporate Verification, University Governance & Admin Module (`services/company_verification.py`, `institution_matching.py`, `api/v1/portals.py`):** Enforces corporate `CIN`/`GSTIN`/`Udyam`/domain rules and `VERIFIED` publishing gate (`04f4013`), Admin review desk transitions, BVRIT institution matching, `consent_scope` field filtering, and `university_access_audit_logs`.
- **4.11 Observability & Hardening Module (`core/observability.py`, `sentry-scrub.ts`, `core/security_middleware.py`):** Attaches OWASP response headers, Redis rate limits, Sentry release tagging + IP/token/email regex scrubbing, and privacy-safe PostHog event capture.

---

## 5. User Interface Design

NexteRaS provides **`38` implemented Next.js App Router pages/handlers** (`+ /_not-found`) across `7` functional portal zones:

- **5.1 Public & Marketing Screens (`6` + `/_not-found`):** `/` (7 narrative chapters, 3D `EcosystemCampus` maquette, lazy Spline, 9-language selector, mobile drawer), `/about`, `/features`, `/how-it-works`, `/ai-agents`, `/icon.svg`, and branded `not-found.tsx` (`404`).
- **5.2 Authentication & Onboarding Screens (`7`):** `/login` (OTP, Password, Google/GitHub/LinkedIn OAuth), `/register` (Role tabs, Password/OTP toggle, 9 languages), `/forgot-password` (scanner-safe email recovery + inline 6-digit OTP), `/reset-password` (human `token_hash` confirm + OTP + password update), `/auth/callback` (PKCE exchange), `/onboarding` (`30321c2`: 5-step wizard w/ local draft + Step 5 university consent), `/role-selection` (`Active Role` badge, verification request forms, portal links).
- **5.3 Student Career OS Screens (`12` + global `DashboardLayout` / `VoiceDrawer`):** `/overview`, `/career-passport`, `/resume`, `/opportunities`, `/opportunities/[id]`, `/applications`, `/interview`, `/analytics`, `/notifications`, `/settings` (`#password-security` & University Placement Cell Consent), `/voice-ai`, `/agent-control-center` (`Graph`/`Inventory`/`Events`/`Telemetry`/`Workflows`/`Inspector`/`Integrations` + Command Bar).
- **5.4 Environment B Controlled Sandbox Screens (`3`):** `/sandbox/companies`, `/sandbox/companies/[slug]`, `/sandbox/apply/[slug]` (`CONTROLLED SANDBOX SIMULATION` form & `NX-SBX-*` confirmation screen for Deccan Robotics, Nalanda AI, Kaveri Cloud).
- **5.5 Company Recruiter Portal Screens (`5`):** `/company/verification` (`04f4013`: Indian corporate dossier, private document upload, audit trail, 5 planned integrations), `/company/dashboard` (`VERIFIED` gate banner & tenant postings), `/company/create`, `/company/candidates`, `/company/applicants`.
- **5.6 University Placement Governance Screens (`4`, Seeded BVRIT):** `/university/dashboard` (demo/pilot notice, aggregate readiness, application pipeline), `/university/students` (branch/batch/attested filterable cohort with least-privilege masking), `/university/applications` (`04f4013`: consent-scoped tracking & access audit trail), `/university/verification` (internal academic credential attestation).
- **5.7 Platform Admin Verification Desk (`1`):** `/admin/verifications` (`04f4013`: corporate verification review queue, signed document preview, status transitions & institutional registry).

---

## 6. Data Flow Overview

### Level 0 (Context)
Students, Company Recruiters, University Placement Officers (BVRIT), and Platform Administrators interact over HTTPS/WSS with the **NexteRaS System** (Vercel UI + FastAPI API + Railway Worker + Supabase PG17/Storage). Externally, NexteRaS communicates with **Supabase Auth** (identity & OAuth PKCE), **Google Gemini** (voice/copilot/grading), **Olostep & Crustdata** (web discovery & firmographics), **n8n Cloud & Resend** (event-driven email notifications), and **Sentry/PostHog** (scrubbed telemetry). Real Environment A corporate portals receive only manual human visits (`external_manual`); only allowlisted **Environment B** simulation routes accept Playwright automation after explicit human `M11` approval.

### Level 1 (Core Sub-Process Data Flows)
1. **Onboarding, Voice & Career Passport Flow:** Student speech/text (`9` languages) or 5-step onboarding input flows through `VoiceDrawer` (`30s` Redis ticket -> `WS /voice/stream`) or `/onboarding` into FastAPI -> persists `profiles` (`onboarding_completed`), `student_profiles`, `career_passports`, and `student_institution_affiliations` (`consent_scope`), triggering `nexteras-worker` to update `student_embeddings` (`vector(384)`).
2. **Resume Parsing, Skill Sync & NLI Tailoring Flow:** Student uploads PDF/DOCX (`<= 5 MB`) -> FastAPI validates magic bytes, stores in private `resumes` bucket, parses text/skills, merges skills into `student_profiles.skills`, queues `process_uploaded_resume` & `wf05` outbox alert -> On tailoring, `M08`/`M09` extracts JD requirements, filters Career Passport facts through `LexicalConsistencyFallbackBackend` (rejecting unsupported claims), persists `resume_customizations`, and exports `%PDF-1.3`/`.docx`.
3. **Discovery, Ranking & LangGraph `M11` Execution Flow:** Olostep/Crustdata ingestion (or ARQ cron) populates `opportunities` & `organizations`; `nexteras-worker` indexes `vector(384)`. When Student runs `M06` + `LAUNCH PIPELINE`, LangGraph `M01`–`M10` traverses discovery (Env B locked when unpinned), eligibility, NLI tailoring, and Playwright pre-fill PNG, freezing at **`M11` (`interrupt()`)** in `checkpoints` & `approval_requests`. Clicking **Approve & Resume Agent** triggers `M12` Playwright Env B submission, saving `NX-SBX-*` + post-submit PNG (`browser_execution_logs`) and `M14` interview preparation.
4. **Transactional Outbox & n8n Dispatch Flow:** Domain mutations write atomic rows into `automation_outbox_events` (`SKIP LOCKED`) -> ARQ cron `dispatch_outbox_events` signs payloads (`X-NexteRaS-Signature` HMAC-SHA256) -> n8n `WF-00a` verifies signature + `300s` replay -> routes to `WF-01`..`WF-09b` -> `WF-00b` verifies quiet hours/consent and dispatches via **Resend** SMTP/REST + `/internal/automation/notifications/dispatch` -> logs idempotent receipt in `automation_delivery_logs`.

— End of Document —
