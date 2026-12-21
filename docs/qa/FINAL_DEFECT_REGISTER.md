# NexteRaS — Final Browser Audit Defect Register

**Audit Scope:** Live Chrome E2E Audit (`f387c69` -> `a6b8b6a`)  
**Severity Scale:**
- **`P0`** — Critical security or data-loss issue
- **`P1`** — Major core functionality failure
- **`P2`** — Significant feature defect
- **`P3`** — Minor UI or usability issue
- **`P4`** — Cosmetic improvement

*(Pre-audit integration hardening defects `BUG-001`–`BUG-013` are tracked in [`BUG_AND_DEFECT_REGISTER.md`](file:///d:/ai%20career%20intelligence%20autonomous%20system/docs/qa/BUG_AND_DEFECT_REGISTER.md); `BUG-001`–`BUG-012` are fixed & verified and `BUG-013` repository fix awaits cloud Tab 12 check below.)*

---

## 1. Summary Status Overview
- **Resolved During Live Browser Audit (`DEF-BR-001`–`DEF-BR-018`):** `18` defects fixed at root cause, committed, deployed, and **RETEST PASSED** in Chrome (`1` `P0`-adjacent security boundary leak, `7` `P1`, `5` `P2`, `5` `P3`).
- **Remaining Open Items (`DEF-BR-019`–`DEF-BR-022`):** `0` `P0`, `0` `P1`, `0` runtime `P2` blockers; `1` `P2` n8n Cloud draft verification caveat (`BUG-013` cloud check pending Tab 12 sign-in) + `3` minor `P3` nuances.

---

## 2. Detailed Defect Register (All 12 Required Fields per Entry)

### `DEF-BR-001`
- **Unique ID:** `DEF-BR-001`
- **Severity:** `P2`
- **Feature:** Public Landing Page Navbar, Multilingual Switcher, 3D HUD & Branded 404 (`PUB-01`, `PUB-02`, `PUB-03`, `PUB-08`)
- **Description:** Authenticated visits to `/` still showed `"Sign In"` instead of `"Settings"`, language switching did not persist across reload or translate `#voice-ai`, stale `"7 Native Languages"` / `"7 regional languages"` copy appeared, `Reset Overview` on 3D Campus failed to reset highlights, `#unified-platform` anchor and `loading="lazy"` on Spline were missing, mobile drawer skipped chapters `02`/`03` and language selector, and `/404` lacked branded UI.
- **Reproduction steps:** Sign into NexteRaS, navigate to `https://nexteras.terrafluxapp.xyz/`, switch language to `hi`, reload, click `Reset Overview`, open mobile `390x844` drawer, and navigate to `/audit-nonexistent-page`.
- **Expected result:** `Settings` shown when authenticated, 9-language switcher persisted cleanly, `Reset Overview` clears selection, `#unified-platform` and lazy Spline exist, and unknown URLs render branded NexteRaS 404.
- **Actual result:** Displayed `"Sign In"`, reset to `en` on reload, showed `"7 Native Languages"`, failed to clear 3D highlights, and returned default Next.js 404.
- **Root cause:** Hardcoded strings, missing persistence hook (`localStorage` + `PATCH /users/me`), unwired `onReset` prop on `CampusHUD`, and missing `apps/web/src/app/not-found.tsx`.
- **Fix implemented:** Updated `LandingNavbar.tsx`, `HeroSection.tsx`, `CampusHUD.tsx`, `RoleSwitcher.tsx`, `GenkubRobot.tsx`, `EcosystemCampus.tsx`, `UnifiedPlatformSection.tsx`, `VoiceAISection.tsx`, `page.tsx`, and added `not-found.tsx` + `landing-hero.test.js`.
- **Commit hash:** `768caf9` -> merged `a119bbc`
- **Retest result:** **RETEST PASSED** in Chrome (`en->hi->te` persisted across reload, `390x844` drawer `0` overflow, `Reset Overview` reset to `9 Native Languages`, `/audit-nonexistent-page` rendered branded `404`).
- **Remaining action:** None.

---

### `DEF-BR-002`
- **Unique ID:** `DEF-BR-002`
- **Severity:** `P1`
- **Feature:** Password Recovery & Scanner-Safe Reset Flow (`AUTH-04`)
- **Description:** `/forgot-password` pointed users to `/settings` (which lacked a password update form), and `@bvrit.ac.in` institutional link scanners pre-consumed single-use `{{ .ConfirmationURL }}` recovery links before the user opened them, causing `/login?error=missing_oauth_code` / `otp_expired`.
- **Reproduction steps:** Request password recovery for `demo.student@example.com` via `/forgot-password` and open the delivered recovery link.
- **Expected result:** Recovery email arrives cleanly, survives corporate/university URL pre-scanners, and lets the user set a new password securely.
- **Actual result:** Institutional link scanner fetched `ConfirmationURL`, invalidating the OTP token prior to user interaction.
- **Root cause:** Missing in-app password form, missing public `/reset-password` confirm-button route (`token_hash`), server `/auth/callback` dropping hash fragments, and Supabase template using auto-consumed `ConfirmationURL`.
- **Fix implemented:** Added `Account Security & Password` section in `/settings`, public `/reset-password` route (confirm-button `token_hash`, PKCE/hash recovery, 6-digit recovery OTP), inline 6-digit OTP on `/forgot-password`, hash-error diagnostics on `/login`, `validatePasswordUpdate` tests, and updated Supabase Reset Password template (`{{ .SiteURL }}/reset-password?token_hash={{ .TokenHash }}&type=recovery` + `{{ .Token }}`).
- **Commit hash:** `ad30a3c` -> `f38b397`, then `f5eba6d` -> `031e78f`
- **Retest result:** **RETEST PASSED** (`nexteras-web@031e78fa3a74`: zero automatic `GET` token verification calls; user verified end-to-end recovery & login in Chrome).
- **Remaining action:** None.

---

### `DEF-BR-003`
- **Unique ID:** `DEF-BR-003`
- **Severity:** `P1`
- **Feature:** Career Passport Pre-Profile Auto-Provisioning (`STU-03`, `STU-05`)
- **Description:** First-time authenticated users without a pre-existing `student_profiles` row hit `404 Student Profile Not Found` on `POST /career-passport/items`, education mutations, and `POST /resumes/generate`.
- **Reproduction steps:** Authenticate as a freshly created/unprovisioned student and click Add Project or `Generate from Career Passport`.
- **Expected result:** Backend auto-provisions an empty canonical `student_profiles` row and succeeds cleanly.
- **Actual result:** Returned HTTP `404` because `student_profiles` did not exist yet.
- **Root cause:** `career_passports.py`, `profiles.py`, and `resumes.py` queried existing profile strictly without calling an idempotent upsert helper.
- **Fix implemented:** Added `StudentProfileRepository.ensure_for_user`, wired it across passport/education/resume-generate flows, and added `257` lines of unit tests in `apps/api/tests/unit/test_student_profile_autoprovision.py`.
- **Commit hash:** `1c33198` -> `f3fe1c8`
- **Retest result:** **RETEST PASSED** (`POST /items` `200`, `DELETE /items` `200`, `POST /resumes/generate` `201`).
- **Remaining action:** None.

---

### `DEF-BR-004`
- **Unique ID:** `DEF-BR-004`
- **Severity:** `P2`
- **Feature:** Onboarding Step 2 Validation & Decimal CGPA Coercion (`STU-02`)
- **Description:** Step 2 allowed blank required fields initially, and once strict validation was added, rejected valid prefilled decimal strings such as `"8.50"` returned by FastAPI `Decimal` serialization.
- **Reproduction steps:** Visit `/onboarding`, advance to Step 2 with prefilled `"8.50"` or empty College Name, and click Next.
- **Expected result:** Blank required fields block progression cleanly, while numeric strings like `"8.50"` pass CGPA range checks.
- **Actual result:** Initially allowed empty submit; later threw false validation error on `"8.50"`.
- **Root cause:** Missing Step 2 client guard (`a0a013a`), followed by strict type/parsing mismatch on decimal strings (`8ce388d`).
- **Fix implemented:** Added `apps/web/src/lib/validation/onboarding.ts` guard + numeric Decimal string coercion and tests (`routes-and-adapters.test.js`).
- **Commit hash:** `a0a013a` -> `f3fe1c8`, refined `8ce388d` -> `d24fb9e`
- **Retest result:** **RETEST PASSED** on `d24fb9ee6761` (blank College blocked; `"8.5"` + `"BVRIT"` advanced cleanly to Step 3).
- **Remaining action:** None.

---

### `DEF-BR-005`
- **Unique ID:** `DEF-BR-005`
- **Severity:** `P2`
- **Feature:** Role Selection Active Role Status & History (`STU-09`)
- **Description:** `/role-selection` did not render the user's current active role badge cleanly or load `GET /api/v1/users/me/role-requests`.
- **Reproduction steps:** Visit `https://nexteras.terrafluxapp.xyz/role-selection` as an authenticated student.
- **Expected result:** Displays `Active Role: Student (verified)` badge and loads request history.
- **Actual result:** Active status indicator & role-requests query were absent.
- **Root cause:** Unwired `useRoleUpgradeRequests` hook and missing status badge in `apps/web/src/app/role-selection/page.tsx`.
- **Fix implemented:** Surfaced `Active Role` status badge and `useRoleUpgradeRequests` query in `role-selection/page.tsx`.
- **Commit hash:** `a0a013a` -> `f3fe1c8`
- **Retest result:** **RETEST PASSED** (`Active Role: Student (verified)`, `GET /users/me/role-requests` `200`, `0` console errors).
- **Remaining action:** None.

---

### `DEF-BR-006`
- **Unique ID:** `DEF-BR-006`
- **Severity:** `P1`
- **Feature:** Resume Studio Edit Wipe, Stale Tailored Override & Missing Delete (`STU-06`, `STU-07`)
- **Description:** Background React Query refetches overwrote unsaved summary text on `/resume`, UI preferred stale `tailored_summary` over edited summary, export buttons lacked loading states, and no delete action existed (`useDeleteResume`).
- **Reproduction steps:** Open `/resume`, edit summary text, wait or save and tailor, attempt to delete synthetic version.
- **Expected result:** Edits never get wiped while typing, updated summary persists across reload, and Delete removes test versions cleanly.
- **Actual result:** Summary reverted during background refetch / tailored override and lacked delete UI.
- **Root cause:** Unconditional `useEffect` reset without dirty-check, `tailored_summary` precedence, and missing delete hook in `useOpportunityOs.ts` / `resume/page.tsx`.
- **Fix implemented:** Preserved local edit state, corrected save precedence, added `useDeleteResume` two-step delete UX, accessible labels, and export loading spinners.
- **Commit hash:** `8ce388d` -> `d24fb9e`
- **Retest result:** **RETEST PASSED** (`PATCH` `200`, reload persistence, NLI tailor `50%` rejecting 1 unsupported claim, PDF `1522 B` / DOCX `36862 B` `200`, Delete `204` -> `[]`).
- **Remaining action:** None.

---

### `DEF-BR-007`
- **Unique ID:** `DEF-BR-007`
- **Severity:** `P1`
- **Feature:** Automatic Resume Skill Merging & Default `sync_to_profile` (`STU-04`)
- **Description:** Extracted skills from uploaded resumes did not merge case-insensitively into `student_profiles.skills`, initially omitted nested keys (`profile.technical_skills`/`frameworks`/`programming_languages`/`tools`), and `POST /resumes/upload` defaulted `sync_to_profile` to `False`.
- **Reproduction steps:** Call `POST /api/v1/resumes/upload` with `audit_sync_test.txt` without explicitly passing `sync_to_profile=true`.
- **Expected result:** Parsed skills from flat or nested extraction fields automatically merge into canonical `student_profiles.skills` and increment profile completeness.
- **Actual result:** Canonical `skills` remained `[]` on default uploads and ignored nested extraction keys.
- **Root cause:** Incomplete extraction reader `_extract_skills_list` in `apps/api/app/services/resumes.py` and `sync_to_profile: bool = Form(default=False)` in `router.py`.
- **Fix implemented:** Implemented case-insensitive union merge across flat & nested extraction dicts and changed `sync_to_profile` default to `True` with regression unit tests (`test_student_profile_autoprovision.py`).
- **Commit hash:** `db88509` -> `9bcdbb2`, completed in `21d5573` -> `b43d278`
- **Retest result:** **RETEST PASSED** on `b43d278` (`audit_sync_test.txt` without flag synced `["PostgreSQL","LangGraph","FastAPI","Python"]`, completeness `45->60`, then cleaned `204`).
- **Remaining action:** None.

---

### `DEF-BR-008`
- **Unique ID:** `DEF-BR-008`
- **Severity:** `P2`
- **Feature:** Opportunities Catalog Pagination, Filter A11y, Env Query Init & `Deadline TBD` `.ics` (`OPP-01`, `OPP-04`)
- **Description:** `/opportunities` lacked `Load More Opportunities` cursor pagination beyond 60 rows, filter `<select>` controls lacked `id`/`name`/`aria-label`, navigating to `/opportunities?environment=simulation` ignored the URL query and showed Env A listings, and `Deadline TBD` hid the `Add to Calendar (.ics)` CTA.
- **Reproduction steps:** Scroll past 60 opportunities, inspect DevTools Issues, open `/opportunities?environment=simulation`, and open an opportunity with `Deadline TBD`.
- **Expected result:** Cursor pagination loads 60 -> 120 -> 180 unique listings with 0 duplicates, `?environment=simulation` immediately filters to Sandbox (Env B), and `.ics` download stays available even with `Deadline TBD`.
- **Actual result:** Pagination stopped at 60, DevTools flagged select accessibility, URL query stayed on Env A, and `.ics` CTA was hidden.
- **Root cause:** Missing cursor state, missing `<select>` attributes & `useSearchParams` initialization in `opportunities/page.tsx`, and conditional render hiding `.ics` in `opportunities/[id]/page.tsx`.
- **Fix implemented:** Added deduplicated cursor pagination, `#filter-*` IDs/labels, `?environment=` query initialization, and persistent `.ics` button.
- **Commit hash:** `cff227e` -> `9bcdbb2`, `?environment` fix `8e057ec` -> `b43d278`
- **Retest result:** **RETEST PASSED** (`60->120->180`, 0 dupes; `?environment=simulation` showed `3` Sandbox matches; `Deadline TBD` exported `200 text/calendar`; `0` console/a11y errors).
- **Remaining action:** None.

---

### `DEF-BR-009`
- **Unique ID:** `DEF-BR-009`
- **Severity:** `P1`
- **Feature:** Slim-API `/api/v1/ml/*` `torch` Crash Guard (`OPP-06`)
- **Description:** On `nexteras-api` (slim Docker image where `ml/src` is present on disk but `torch` is intentionally omitted), calling `GET /api/v1/ml/health` (or ML routes) triggered an unhandled `500 ModuleNotFoundError: No module named 'torch'` traceback lacking CORS headers.
- **Reproduction steps:** Request `GET https://api.nexteras.terrafluxapp.xyz/api/v1/ml/health` from Chrome on the slim API container.
- **Expected result:** Returns `HTTP 200` (`status: "degraded_api_only"`, `mlAvailable: false`) with valid CORS headers, while heavy ML endpoints return structured `503` w/ CORS.
- **Actual result:** Returned unhandled `500` crash without CORS headers.
- **Root cause:** `ml/adapter.py` checked module presence of `ml.src` without checking `importlib.util.find_spec("torch")`.
- **Fix implemented:** Added `importlib.util.find_spec("torch")` guard in `apps/api/app/ml/adapter.py` + `apps/api/app/api/v1/ml.py` + `apps/api/tests/integration/test_ml_routes.py`.
- **Commit hash:** `309256f`/`7bc44c1` -> `5a8e981`
- **Retest result:** **RETEST PASSED** on `5a8e981` (authed `/ml/health` `200 degraded_api_only`, `/ml/extract-resume` `503` w/ CORS, unauthed `401`, `5/5` integration tests passed).
- **Remaining action:** None.

---

### `DEF-BR-010`
- **Unique ID:** `DEF-BR-010`
- **Severity:** `P3`
- **Feature:** Career Passport Category Select Accessibility & Mock Interview Rubric Feedback (`STU-03`, `VOI-03`)
- **Description:** `<select>` `#passport-category` on `/career-passport` lacked `id`/`name`/`aria-label`, and `/interview` omitted persisted `Strengths` and `Next Improvements` bullet lists on session feedback cards.
- **Reproduction steps:** Load `/career-passport` inspecting DevTools Issues, and reload a scored `/interview` session (`eebaf46c...`).
- **Expected result:** `0` form control a11y warnings on `/career-passport`, and `/interview` surfaces `Score`, `Summary`, `Strengths`, and `Next Improvements`.
- **Actual result:** DevTools logged missing `id`/`name` on category select; `/interview` hid `Strengths`/`Next Improvements` arrays.
- **Root cause:** Unbound select element in `career-passport/page.tsx` and omitted array rendering in `interview/page.tsx`.
- **Fix implemented:** Added `id="passport-category"`, `name="passportCategory"`, `aria-label="Passport record category"`, and rubric lists + tests (`routes-and-adapters.test.js`).
- **Commit hash:** `e997dae` -> `5a8e981`
- **Retest result:** **RETEST PASSED** on `5a8e981` (`0` a11y issues on `/career-passport`; `/interview` displayed Q1–Q3 strengths & improvements cleanly).
- **Remaining action:** None.

---

### `DEF-BR-011`
- **Unique ID:** `DEF-BR-011`
- **Severity:** `P1`
- **Feature:** Headless Playwright Chromium Execution Inside `nexteras-api` (`APP-04`)
- **Description:** All Playwright endpoints (`POST /agents/runs` with `runPlaywright: true`, `/prepare-automation`, `/execute-approved`) crashed in `nexteras-api` with `Exception: Connection closed while reading from the driver` (`net::ERR_FAILED` / CORS `500` in browser).
- **Reproduction steps:** Click `Run Sandbox Automation Agent` on `/opportunities/a0000000-...0101` (`Kaveri`) or `Prepare Sandbox Form` on `/applications`.
- **Expected result:** Playwright Chromium launches headlessly inside `nexteras-api`, fills sandbox form fields, halts pre-submit, and stores pre/post screenshots.
- **Actual result:** Driver process crashed immediately with zero `BrowserExecutionLog` rows created.
- **Root cause:** `infra/docker/Dockerfile.api` installed the `playwright` Python package via `--extra automation` without `libatomic1`, `PLAYWRIGHT_BROWSERS_PATH`, or `playwright install chromium --only-shell --with-deps`, and Chromium lacked `--no-sandbox`/`--disable-dev-shm-usage`.
- **Fix implemented:** Installed Chromium shell + deps and `libatomic1` in `infra/docker/Dockerfile.api` and added container Chromium launch args in `apps/api/app/automation/playwright_runner.py`.
- **Commit hash:** `21d5573` -> `b43d278`
- **Retest result:** **RETEST PASSED** on `b43d278` (Nalanda full Playwright M01–M11 -> `Approve & Resume Agent` -> `NX-SBX-2B2BB338` + `158604 B` pre-submit & `103309 B` post-submit PNGs).
- **Remaining action:** None.

---

### `DEF-BR-012`
- **Unique ID:** `DEF-BR-012`
- **Severity:** `P0`
- **Feature:** Unpinned `full_pipeline` Environment A Isolation Boundary (`APP-02`)
- **Description:** Clicking `LAUNCH PIPELINE` in `/agent-control-center` (`POST /agents/runs` with `workflowType: "full_pipeline"` and no `targetOpportunityId`) allowed M03/M06 to select an **Environment A** listing (`in.indeed.com`) and create a `pending` M11 approval (`d333cabe...` / `ec215bc3...`).
- **Reproduction steps:** Click `LAUNCH PIPELINE` without a `targetOpportunityId` in `/agent-control-center`.
- **Expected result:** Autonomous `full_pipeline` discovery stays strictly confined to Environment B (`simulation`) sandbox targets, and pinned Env A opportunities exit cleanly at `requires_manual_completion` (`approvalRequestId: null`).
- **Actual result:** M03 returned mixed Env A listings and generated an M11 approval against a real Indeed URL.
- **Root cause:** `apps/api/app/agents/orchestrator.py` queried default `environment` instead of locking unpinned `full_pipeline` discovery to `environment="simulation"`.
- **Fix implemented:** Forced `environment="simulation"` in unpinned `full_pipeline` discovery and halted pinned Env A at `manual_external_required` (`approvalRequestId: null`), verified by `test_student_profile_autoprovision.py` / orchestrator tests.
- **Commit hash:** `21d5573` -> `b43d278`
- **Retest result:** **RETEST PASSED** on `b43d278` (unpinned `LAUNCH PIPELINE` discovered `3` Env B opportunities & picked `Kaveri`; pinned Env A returned `requires_manual_completion` with `approvalRequestId: null`).
- **Remaining action:** None.

---

### `DEF-BR-013`
- **Unique ID:** `DEF-BR-013`
- **Severity:** `P2`
- **Feature:** `/applications` Opportunity Hydration Beyond Page 50 & Approval Flow UX (`APP-01`, `APP-02`)
- **Description:** `/applications` joined opportunity names/environments exclusively from `GET /opportunities?limit=50`, causing cards beyond item 50 (`RingTrunk` Env A `19bdda09...`) to render raw UUID + erroneous `"Prepare Sandbox Form"` CTA; M11 approval cards hid filled form packet fields; approved cards lost `Execute Approved Submit` once removed from `pendingApprovals`.
- **Reproduction steps:** Draft an Env A application (`19bdda09...`), view `/applications`, or inspect `Approve` without resume.
- **Expected result:** All cards show real opportunity titles/organizations and accurate Env A `"Apply Externally (Manual)"` link; M11 cards show `Prepared Form Packet Preview`; `approved` cards expose `Execute Approved Submit`.
- **Actual result:** Raw UUID, wrong Sandbox CTA, missing packet preview, and missing dispatch CTA after `Approve`.
- **Root cause:** Missing backend `opportunity` / `latestApprovalId` hydration in `common.py` / `services/applications.py` and fragile client lookup / fail-open Env B ternary in `applications/page.tsx`.
- **Fix implemented:** Hydrated `opportunityTitle`, `organizationName`, `opportunityEnvironment`, `isSimulated`, `applicationUrl`, and `latestApprovalId` directly in `ApplicationRecord`, enforced fail-closed Env A handling, added `Prepared Form Packet Preview`, and surfaced `Execute Approved Submit`.
- **Commit hash:** `21d5573` + `8e057ec` -> `b43d278`
- **Retest result:** **RETEST PASSED** on `b43d278` (`Agentic AI Intern at RingTrunk` + `Apply Externally (Manual)` rendered cleanly; `Prepared Form Packet Preview` & `Execute Approved Submit` verified). *(See `DEF-BR-020` for reused already-`submitted` row nuance.)*
- **Remaining action:** None.

---

### `DEF-BR-014`
- **Unique ID:** `DEF-BR-014`
- **Severity:** `P3`
- **Feature:** Sandbox Application Form Pre-Fill (`CGPA`, `why_interested`, A11y) (`APP-03`)
- **Description:** `/sandbox/apply/[slug]` pre-filled `CGPA` as `"8.50"` instead of canonical `"9.20"`, dropped `why_interested` from submission JSON (`questionnaireSummary.whyInterested: null`), and lacked `id` on `#resume_id` and `#relocation_ok`.
- **Reproduction steps:** Open `/sandbox/apply/deccan-fullstack-intern` with canonical `cgpa: "9.20"`, enter `Why interested`, and submit.
- **Expected result:** `#cgpa` pre-fills `"9.20"`, `#resume_id`/`#relocation_ok` have IDs, and `why_interested` persists cleanly.
- **Actual result:** Pre-filled `"8.50"`, omitted `whyInterested`, and lacked `id` attributes.
- **Root cause:** Fallback override ordering, controlled/FormData extraction bug, and unbound form elements in `apps/web/src/app/sandbox/apply/[slug]/page.tsx`.
- **Fix implemented:** Fixed canonical CGPA priority (`9.20`), added `FormData` fallback for `why_interested`, and bound `#resume_id` & `#relocation_ok`.
- **Commit hash:** `8e057ec` -> `b43d278`
- **Retest result:** **RETEST PASSED** on `b43d278` (`#cgpa="9.20"`, `hasResumeId: true`, `hasRelocationOk: true`, `0` console/a11y issues).
- **Remaining action:** None.

---

### `DEF-BR-015`
- **Unique ID:** `DEF-BR-015`
- **Severity:** `P3`
- **Feature:** Agent Control Center A11y, Telemetry Integrity & Copy (`APP-05`)
- **Description:** Search/command inputs lacked `id`/`name`/`aria-label` (2 Chrome DevTools issues); UI hardcoded `64 ms` latency, `100.0%` NLI score, `100.0%` session readiness, static `IN PROGRESS` workflow badges, `100%` idle agent success, emerald `API ONLINE` on M06, `"BGE Embeddings"`, and `"LaTeX PDF generation"`.
- **Reproduction steps:** Load `/agent-control-center` idle and after failed/rejected runs; inspect Telemetry, Workflows, Inspector, and Integrations tabs.
- **Expected result:** `0` DevTools a11y issues; live measured event-span latency, true session success %, real NLI claim ratio, dynamic workflow statuses, `—` for `0`-run agents, amber `API ONLY (DEGRADED)`, `MiniLM`, and `ATS PDF & DOCX`.
- **Actual result:** Hardcoded optimistic telemetry and outdated M04/M08 descriptions displayed unconditionally.
- **Root cause:** Static placeholder JSX/selectors inside `AgentEventStream.tsx`, `AgentInspector.tsx`, `AgentInventoryView.tsx`, `AgentCommandBar.tsx`, `AgentControlHeader.tsx`, `Phase5IntegrationSurface.tsx`, `agentData.ts`, and `useAgentControlStore.ts`.
- **Fix implemented:** Added accessible IDs/labels, replaced hardcoded metrics/badges with real session & event telemetry, and corrected M04/M06/M08 copy.
- **Commit hash:** `8e057ec` -> `b43d278`
- **Retest result:** **RETEST PASSED** on `b43d278` (`0` a11y/console issues, `MiniLM`/`ATS PDF & DOCX`, amber `API ONLY (DEGRADED)`, `10883 ms`, `66.7%`, `0.0%` NLI, dynamic `COMPLETED`/`STANDBY`, idle `—`).
- **Remaining action:** None.

---

### `DEF-BR-016`
- **Unique ID:** `DEF-BR-016`
- **Severity:** `P2`
- **Feature:** Observability Exception Helper & Olostep Webhook Secret Comparison (`SYS-04`, `AUTH-08`)
- **Description:** `capture_exception_safe(..., extra=...)` raised `TypeError: got an unexpected keyword argument 'extra'` (`NEXTERAS-BACKEND-A` in Sentry), and `apps/api/app/api/v1/router.py` compared `X-Olostep-Secret` with plain `!=` instead of constant-time `hmac.compare_digest`.
- **Reproduction steps:** Call `capture_exception_safe` with `extra` metadata or inspect `router.py` header validation.
- **Expected result:** `capture_exception_safe` attaches `extra` context to Sentry scope cleanly without raising `TypeError`, and webhook secret validation uses `hmac.compare_digest`.
- **Actual result:** Raised `TypeError` and used string `!=`.
- **Root cause:** Missing `extra` parameter signature in `observability.py` and non-constant-time operator in `router.py`.
- **Fix implemented:** Added safe `extra: dict[str, Any] | None = None` handling in `apps/api/app/core/observability.py` and `hmac.compare_digest` in `apps/api/app/api/v1/router.py`.
- **Commit hash:** `21d5573` -> `b43d278`
- **Retest result:** **RETEST PASSED** (`0` new unresolved Sentry backend crashes after `b43d278` deployment + clean backend unit tests).
- **Remaining action:** None.

---

### `DEF-BR-017`
- **Unique ID:** `DEF-BR-017`
- **Severity:** `P2`
- **Feature:** Dry-Run M11 -> `Execute Approved Submit` Fallback & Post-Submit Screenshot Label (`APP-01`, `APP-04`)
- **Description:** When executing a previously approved dry-run M11 application (`Kaveri` `9ca3a523...`) via `/execute-approved`, missing optional/required form fields caused Playwright portal submission to remain incomplete (`confirmationCode: null`, `submissionMethod: "manual"`), approval lookup did not prioritize already-`approved` requests, and Browser Execution Logs mislabeled `"submit"` screenshots as `"Playwright Pre-Submit Screenshot"`.
- **Reproduction steps:** Run `POST /agents/runs` (`runPlaywright: false`) -> Approve -> call `POST /applications/{id}/execute-approved` -> inspect `Browser Execution Logs`.
- **Expected result:** Playwright fills missing required fields from canonical profile (`_build_candidate_field_map`), receives real `NX-SBX-*` confirmation receipt, and labels `actionType === "submit"` as `Playwright Post-Submit Screenshot`.
- **Actual result:** Kaveri showed `confirmationCode: null` and pre-submit screenshot label.
- **Root cause:** Empty `filled_fields` not supplemented in `playwright_runner.py`, unprioritized approval lookup in `services/applications.py`, and static caption string in `applications/page.tsx`.
- **Fix implemented:** Added `_build_candidate_field_map` required-field fallback, approved-status ordering in `applications.py`, and conditional post-submit captioning in `applications/page.tsx`.
- **Commit hash:** `a7e2f26` & `79bdd23` -> `a6b8b6a`
- **Retest result:** **RETEST PASSED** on `a6b8b6a` (`Kaveri` `execute-approved` -> `200`, `NX-SBX-9755FC7C`, `submissionMethod: "sandbox_portal"`, `Playwright Post-Submit Screenshot` `517bfcea...` `102675 B` PNG `200` showing Sandbox Confirmed screen).
- **Remaining action:** None (see `DEF-BR-020` for reused `submitted` row card nuance).

---

### `DEF-BR-018`
- **Unique ID:** `DEF-BR-018`
- **Severity:** `P3`
- **Feature:** `/company/create` Student-Role UI Guard (`PRT-01`)
- **Description:** Unlike `/company/dashboard`, `/company/candidates`, and `/company/applicants`, visiting `/company/create` as a Student showed no restriction banner and kept `"Publish to Ecosystem"` clickable (though backend enforced `403`).
- **Reproduction steps:** Navigate directly to `https://nexteras.terrafluxapp.xyz/company/create` while logged in as a `student`.
- **Expected result:** Displays the amber Company-role restriction banner, `"Switch Workspace Role"` link, and disables `"Publish to Ecosystem"`.
- **Actual result:** Rendered enabled creation CTA to a Student user.
- **Root cause:** Missing `useUserProfile().userRole !== "company"` guard in `apps/web/src/app/company/create/page.tsx`.
- **Fix implemented:** Added role banner + `Switch Workspace Role` link + `disabled` button state on non-company sessions (`79bdd23` + regression assertion in `routes-and-adapters.test.js`).
- **Commit hash:** `79bdd23` -> `a6b8b6a`
- **Retest result:** **RETEST PASSED** on `a6b8b6a` (rendered banner + `"Switch Workspace Role"` + `disabled: true` CTA, `0` console errors, `0` a11y issues).
- **Remaining action:** None.

---

## 3. Open / Remaining Defects & Nuances (`4` Tracked Items)

### `DEF-BR-019`
- **Unique ID:** `DEF-BR-019`
- **Severity:** `P3`
- **Feature:** Playwright Browser Execution Screenshot Durability Across Container Redeploys (`APP-01`, `APP-04`)
- **Description:** `Playwright` pre/post screenshots written to `test-results/screenshots/*.png` live on Railway container ephemeral disk and disappear on backend redeploy (e.g., `8e21f2a4...` from `b43d278` returned `404` after `a6b8b6a` deploy, showing graceful fallback text).
- **Reproduction steps:** Run Playwright on `nexteras-api`, redeploy `nexteras-api`, then view older log on `/applications`.
- **Expected result:** Historical audit screenshots remain viewable across container restarts (or gracefully indicate cleanup).
- **Actual result:** Graceful UI fallback renders (`"Playwright Post-Submit Screenshot: Screenshot PNG file is no longer present on disk."`, `1` expected `404` network log for legacy row), while new container screenshots (`517bfcea...`) return `200`.
- **Root cause:** Screenshots stored on local ephemeral container filesystem instead of Supabase Storage object bucket.
- **Fix implemented:** None yet (graceful `404` fallback already active).
- **Commit hash:** N/A (open `P3` enhancement)
- **Retest result:** Graceful UI fallback verified on `a6b8b6a`.
- **Remaining action:** Post-audit durability improvement: persist Playwright PNG blobs to private Supabase Storage and serve via signed URL.

---

### `DEF-BR-020`
- **Unique ID:** `DEF-BR-020`
- **Severity:** `P3`
- **Feature:** `/applications` `Execute Approved Submit` CTA When Re-Running Dry-Run M11 on an Already-`submitted` Application (`APP-01`, `APP-04`)
- **Description:** Re-running unpinned or dry-run M11 against an already-`submitted` application (`Kaveri` `9ca3a523...`) keeps `application.status = "submitted"`, so `/applications` suppresses `Execute Approved Submit` even after clicking `Approve`.
- **Reproduction steps:** Submit `Kaveri`, run another dry-run M11 on `Kaveri`, click `Approve`, and view `/applications`.
- **Expected result:** Clean separation of new dry-run retry vs already-submitted status (fresh `ready_for_review` / `approved` rows render `Execute Approved Submit` cleanly).
- **Actual result:** `/applications` suppresses the CTA on `status === "submitted"` rows (direct `POST /execute-approved` `200` succeeded).
- **Root cause:** Deliberate single-application-per-opportunity reuse combined with `status === "approved"` UI guard on `Execute Approved Submit`.
- **Fix implemented:** Documented behavior; backend priority fix (`a7e2f26`) ensures `execute-approved` uses latest `approved` request.
- **Commit hash:** `a7e2f26` (partial scope)
- **Retest result:** Confirmed direct `execute-approved` `200` on `a6b8b6a`; fresh applications in `approved` state render CTA normally.
- **Remaining action:** Optionally prevent re-queuing M11 against already-`submitted` applications or allow re-dispatch button when `latestApprovalStatus === "approved"`.

---

### `DEF-BR-021` (Carries Forward `BUG-013` Cloud Verification Caveat)
- **Unique ID:** `DEF-BR-021`
- **Severity:** `P2` *(Repository JSON fixed & tested; live n8n Cloud Workflows tab check blocked by Tab 12 `/signin` redirect)*
- **Feature:** n8n Cloud Workflows Tab Inspection & `BUG-013` Sub-Workflow Trigger Cloud Sync (`SYS-03`, `AUT-01`)
- **Description:** Repository JSON files `WF-00b`–`WF-09b` have `"inputSource": "passthrough"` (`BUG-013`, passing static pytest `3/3`), and live `Executions` `#155`–`#179` (`101/1000` quota, `84` prod, `3` historical failures `3.6%`) succeeded, but `/rest/workflows` `401` redirected Tab 12 to `/signin`, preventing verification of the live `Workflows` UI (`15/15` + `BUG-013` cloud sync) and inspection of the `3` earlier failure logs.
- **Reproduction steps:** Attempted read-only `/rest/workflows` inspection in Tab 12 without n8n `browser-id` header.
- **Expected result:** Confirm `15/15` active workflows, zero `node-validation-error` on `WF-00b`..`WF-09b`, and root cause of the `3` historical early runs.
- **Actual result:** Tab 12 sits on `/signin?redirect=%252Fhome%252Fexecutions`.
- **Root cause:** n8n Cloud requires authenticated `browser-id` SPA header; safety rules prohibit re-authenticating the user's cloud session autonomously.
- **Fix implemented:** Repository JSON fixed in `BUG-013` (`test_n8n_workflows_static.py` passing); live `WF-00a`–`WF-10` executions `#155`–`#179` observed `Success`.
- **Commit hash:** Pre-audit `infra/n8n/workflows/*.json` (`BUG-013`)
- **Retest result:** **PARTIAL** — runtime executions `#155`–`#179` `Success`; Workflows UI check awaits user sign-in on Tab 12.
- **Remaining action:** User signs back into Tab 12 (`sanjusk.app.n8n.cloud`), confirms `15/15` workflows & `Accept all data` (`passthrough`) on `WF-00b`–`WF-09b`, and inspects the `3` historical failure logs.

---

### `DEF-BR-022`
- **Unique ID:** `DEF-BR-022`
- **Severity:** `P3`
- **Feature:** Historical Dec-01 Sentry Verification Event IP & `/analytics` Secondary Cards (`OBS-01`, `OBS-02`)
- **Description:** The pre-fix Dec-01 synthetic Sentry test issue `NEXTERAS-FRONTEND-1` (`ae0c013b...`) retains a legacy `user.ip_address` (`0` new post-deploy crashes exist; current backend events show `user.ip_address: null` & `Authorization: "[Filtered]"`), and `/analytics` displays live opportunities, applications, top skills, and top locations without rendering `recentEventsCount` / interview / resume sub-cards.
- **Reproduction steps:** Inspect `NEXTERAS-FRONTEND-1` (`2026-12-01`) in Sentry EU and inspect `/analytics` vs `/api/v1/analytics/overview`.
- **Expected result:** Only live scrubbed events persist once legacy test issue is resolved; `/analytics` displays optional extra counters if desired.
- **Actual result:** `NEXTERAS-FRONTEND-1` still sits open from Dec 01 (`count: 1`), and `/analytics` shows primary live KPIs cleanly.
- **Root cause:** Pre-scrubber Dec-01 test artifact never resolved in Sentry dashboard; `/analytics` UI focuses on catalog/application metrics.
- **Fix implemented:** Verified live scrubbing settings (`scrubIPAddresses: true`, `dataScrubber: true`) and live `user.ip_address: null` on current backend events.
- **Commit hash:** N/A (`OBS-01`/`OBS-02` verified on `b43d278`)
- **Retest result:** Verified live telemetry cleanly (`0` post-deploy Sentry issues).
- **Remaining action:** Resolve/archive old Dec-01 `NEXTERAS-FRONTEND-1` verification event in Sentry EU UI if desired; optionally surface `recentEventsCount` on `/analytics`.
