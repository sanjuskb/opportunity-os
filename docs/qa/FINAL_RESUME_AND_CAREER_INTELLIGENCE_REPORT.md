# NexteRaS — Final Resume & Career Intelligence Verification Report

**Routes Audited:** `/overview`, `/onboarding`, `/career-passport`, `/resume`, `/settings`, `/role-selection`  
**Final Audited Commit:** `a6b8b6aaaa3de32b8edabaff3e4982c4fdb463c0` (`a6b8b6a`)  
**Private Storage Bucket:** Supabase `resumes` (`5 MB` max, `4` RLS storage policies)

---

## 1. End-to-End Verification Results

### 1.1 Onboarding Wizard (`/onboarding`)
- **Defect Caught & Fixed (`a0a013a` -> `f3fe1c8`, `8ce388d` -> `d24fb9e`):** Step 2 allowed empty required fields previously, and after adding validation, rejected prefilled decimal strings such as `"8.50"` emitted by PostgreSQL/FastAPI `Decimal` serialization.
- **Browser Retest (`d24fb9e`):** Blank College Name properly blocked Step 2 (`"Enter your college or university name..."`), while `"BVRIT"` + prefilled `"8.5"` advanced cleanly to Step 3 with `0` console errors.

### 1.2 Career Passport & Pre-Profile Auto-Provisioning (`/career-passport`)
- **Defect Caught & Fixed (`1c33198` -> `f3fe1c8`, `e997dae` -> `5a8e981`):** First-time `POST /career-passport/items`, education CRUD, or `POST /resumes/generate` on an account without an initialized `student_profiles` row failed `404 Student Profile Not Found`; additionally `<select>` `#passport-category` lacked `id`/`name`/`aria-label`.
- **Fix & Browser Verification:** Added `StudentProfileRepository.ensure_for_user` + `30` backend regression tests and `#passport-category` attributes. Verified synthetic `[AUDIT-TEST]` project addition (`35% -> 50%` completeness), reload persistence, deletion (`200`, `50% -> 35%`), and `0` Chromium form a11y warnings on `5a8e981`.

### 1.3 Resume Upload, Private Storage & Auto Skill-Sync (`/resume`)
- **Validation & Security:** `.exe` file upload cleanly rejected (`HTTP 422`).
- **Real Student PDF Upload:** User selected & uploaded `my_resume.pdf` (`1d4fc29f-c2eb-4cdd-8f83-b0f73979cbc6`, `28422` bytes, `sha256: 1137eff4...`, `extractionStatus: "valid"`, `extractionConfidence: "0.819"`, `17` extracted skills, CGPA `9.20`, batch `2029`). Private bucket `signedUrl` returned `200`; `my_resume.pdf` remains intact.
- **Auto Skill-Sync Fixes (`db88509` -> `9bcdbb2`, `21d5573` -> `b43d278`):**
  1. Initial `_sync_extracted_profile` did not merge extracted technical/normalized skills case-insensitively into `student_profiles.skills`, and later missed nested `profile.technical_skills`/`frameworks`/`programming_languages`/`tools`.
  2. `POST /api/v1/resumes/upload` previously defaulted `sync_to_profile=False` when omitted by clients.
  - **Live Retest (`b43d278`):** Uploaded synthetic `audit_sync_test.txt` (`e37a420a-a903-472c-a329-b44f94762a0f`) **without** `sync_to_profile` (`201`) -> `GET /api/v1/career-passport/canonical` synced `["PostgreSQL", "LangGraph", "FastAPI", "Python"]` (`completenessScore: 45 -> 60`), then cleanly deleted (`DELETE /resumes/{id}` `204`) and restored canonical state (`skills: []`, `completenessScore: 45`).

### 1.4 Resume Generation, Edit, NLI Tailoring, Versions, Export & Delete (`/resume`)
- **Defect Caught & Fixed (`8ce388d` -> `d24fb9e`):** Background React Query refetches overwrote unsaved summary edits, UI preferred stale `tailored_summary`, and `/resume` lacked a working Delete mutation (`useDeleteResume`).
- **Live Retest (`d24fb9e`):**
  - `POST /api/v1/resumes/generate` (`201`): Synthesized non-hardcoded Master Resume (`B.Tech`, `8.50 CGPA`, `demo.student@example.com`) from Canonical Career Passport.
  - Edited summary, saved (`PATCH /resumes/{id}` `200`), reloaded — edits persisted in both views.
  - `POST /analyze` (`200`): Returned `80%` ATS score breakdown.
  - `POST /tailor` (`200`): Lexical NLI consistency check scored `50%` and rejected `1` unsupported claim cleanly.
  - Binary exports: PDF (`200`, `application/pdf`, `%PDF-1.3`, `1522 B`) and DOCX (`200`, `.docx`, `PK`, `36862 B`).
  - Two-step Delete (`204`): Removed test `v8` cleanly, confirmed `[]` after reload.

### 1.5 Settings & Role Selection (`/settings`, `/role-selection`)
- **`/settings`:** `Analytics` toggle and `quietHoursEnd` (`7 -> 8 -> 7`, `PUT /users/me/preferences` `200`) persisted cleanly across hard reload *(note: echoing read-only `whatsappVerified` from `GET` back into `PUT` is rejected by `StrictCamelModel` with `422 extra_forbidden`; frontend omits read-only fields)*.
- **`/role-selection` (`a0a013a` -> `f3fe1c8`):** Renders `Active Role: Student (verified)`, queries `GET /users/me/role-requests` (`200`), and exposes accessible verification request forms for both Company Recruiter and University Placement Authority (`0` console errors, `0` a11y issues).
