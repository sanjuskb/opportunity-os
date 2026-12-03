# NexteRaS — Canonical Career Passport & Resume Intelligence Report

**Scope:** Unified Career Passport Synchronization, Resume Auto-Generation, Immutable Versioning, NLI Factuality Gate, Private Storage & ATS Exports
**Primary Files:** `apps/api/app/services/{career_passports,resumes,resume_parser,resume_pdf}.py`, `apps/api/app/integrations/supabase_storage.py`, `supabase/migrations/20261128000002_canonical_passport_and_application_meta.sql`

---

## 1. Canonical Career Passport Architecture

Prior synchronization drift between onboarding profiles, Settings, Career Passport items, Education records, and Resume Studio was resolved through a single canonical API contract (`GET /api/v1/career-passport/canonical` and `PATCH /api/v1/career-passport/canonical`) backed by:

- **`public.profiles`**: Core identity (`full_name`, `email`, `preferred_language`, `user_role`, institutional/corporate verification columns).
- **`public.student_profiles`**: Extended via migration `20261128000002` with `phone`, `linkedin_url`, `github_url`, `portfolio_url`, `interests` (`text[]`), `career_goals` (`text`), `preferred_roles` (`text[]`), `preferred_industries` (`text[]`), and `languages` (`text[]`), alongside `college_name`, `degree`, `branch`, `graduation_year`, `cgpa`, `state`, `bio`, `skills`, and `preferred_locations`.
- **`public.education` & `public.career_passports`**: Granular academic degrees and categorized JSONB collections (`verified_achievements`, `coursework`, `certifications`, `projects`, `work_experience`).
- **Completeness & Embedding Representation**: `compute_passport_completeness` and `build_canonical_student_text` in `career_passports.py` compute uniform completion percentages and deterministic profile strings across every downstream surface.

**Browser E2E Proof (`S04`, `S05`, `S06`):**
- Completing the 5-step `/onboarding` wizard populated `/overview` canonically (`S04`).
- Updating profile fields, adding a project (`career-passport/items`), and adding an education entry (`users/me/education`) rendered accurately on `/career-passport` (`S05`).
- Editing canonical fields inside `/settings` immediately reflected back in `/career-passport` on navigation (`S06`).

---

## 2. Resume Intelligence & Security Controls

### 2.1 File Ingestion & Validation (`resume_parser.py`)
- **Strict Format Whitelist (`ALLOWED_EXTENSIONS`):** `.pdf`, `.docx`, `.txt`, `.md`, `.json`.
- **Size & Bomb Guards:** `MAX_RESUME_UPLOAD_BYTES = 5 MiB`; `MAX_DOCX_UNCOMPRESSED_BYTES = 20 MiB`.
- **Binary Signature Checks (`validate_resume_upload`):** Verifies `%PDF-` header on PDFs, valid `PK\x03\x04` OOXML ZIP structure containing `[Content_Types].xml` and `word/document.xml` on DOCX files, rejects binary NUL bytes in text/JSON uploads, and computes `file_sha256` digests.

### 2.2 Private Storage (`integrations/supabase_storage.py`)
- Storage path isolated strictly per owner: `{user_id}/{resume_id}/{safe_name}`.
- Hosted Supabase bucket `resumes` verified private (`public: false`, HTTP `200` on bucket inspection).
- Download links issue `300`-second signed URLs (`create_signed_url`), with local sandbox disk fallback (`LOCAL_RESUME_STORAGE_DIR`) only in non-production (`ENVIRONMENT != production`).

### 2.3 Passport-Grounded Synthesis, Versioning & NLI Verification
1. **Auto-Generation (`POST /api/v1/resumes/generate`)**: Synthesizes structured ATS resumes directly from the canonical student profile, education, projects, experience, certifications, and coursework (`ResumeService.generate_from_passport`).
2. **Immutable Versioning (`PATCH /api/v1/resumes/{id}` & `GET /api/v1/resumes/{id}/versions`)**: Every content update creates an immutable `resume_versions` snapshot while incrementing active resume version (`S08` verified v1 -> v2 mutation).
3. **NLI Hallucination Gate (`POST /api/v1/resumes/{id}/tailor`, `verify_claim_against_premise`)**: Aligns summary and bullet emphasis against a target opportunity using `EvidenceVerificationService` (`LexicalConsistencyFallbackBackend` + strict regex numeric verification rejecting fabricated metrics or unsupported claims absent from the student's Career Passport/Resume).

### 2.4 Real Document Exports (`resume_pdf.py`)
- `render_resume_pdf` (`fpdf2` ATS single-column layout) & `render_resume_docx` (`python-docx`).
- Verified live downloads in Chrome E2E `S08`: **PDF = `1,783` bytes**, **DOCX = `37,081` bytes** (valid non-empty binaries matching `%PDF-` and OOXML headers).

---

## 3. Background Embedding Sync

When resumes are uploaded, `process_uploaded_resume` (`apps/api/app/tasks/jobs.py`) runs via ARQ to upsert `384`-dimensional MiniLM vectors into `public.student_embeddings` keyed by `content_hash`. Cross-user resume PDF download protection returned HTTP `404` during Negative Path `N03`.
