# Test Plan Document
## (Testing Phase Related Document)
### NexteRaS (*Opportunity OS*) — AI Career Intelligence & Autonomous Employability System
**Version 1.0**  
*Prepared as comprehensive QA verification specification for B.Tech SE Lab & 41st IEC Evaluation*  
**Team `SyNtRax`** (`Sanjay [Leader]`, `Nikhil`, `Ramaraju`, `Ravi`, `Akshaya`) — B.V. Raju Institute of Technology (BVRIT)

---

## Table of Contents

- [1. Introduction and Objectives](#1-introduction-and-objectives)
- [2. Scope](#2-scope)
  - [2.1 In Scope](#21-in-scope)
  - [2.2 Out of Scope](#22-out-of-scope)
- [3. Test Strategy](#3-test-strategy)
  - [3.1 Levels of Testing](#31-levels-of-testing)
  - [3.2 Types of Testing](#32-types-of-testing)
- [4. Test Environment](#4-test-environment)
- [5. Sample Test Cases & Audited Defect Summary](#5-sample-test-cases--audited-defect-summary)
  - [5.1 Comprehensive Functional, Security, AI & Portal Test Cases (`TC-01` to `TC-32`)](#51-comprehensive-functional-security-ai--portal-test-cases)
  - [5.2 Consolidated Audited Defect, Blocker & Post-Audit Summary (`BUG-001..013`, `DEF-BR-001..022`, `04f4013`)](#52-consolidated-audited-defect-blocker--post-audit-summary)
- [6. Roles and Responsibilities](#6-roles-and-responsibilities)
- [7. Risks and Contingencies](#7-risks-and-contingencies)

---

## 1. Introduction and Objectives

This Test Plan defines the strategy, scope, test environments, test cases, defect tracking, responsibilities, and risk mitigations used to verify that **NexteRaS (*Opportunity OS*)** meets all functional, non-functional, AI grounding, and security requirements defined in the SRS. The primary objectives are:
- Confirm deterministic zero-hallucination hard-rule eligibility verification (`M06`) and NLI-enforced resume grounding (`M09`).
- Guarantee non-bypassable **`M11` human-in-the-loop approval isolation** and zero autonomous submissions on real external **Environment A** portals.
- Validate end-to-end authentication, RBAC multi-tenant isolation, private object storage, SSRF protection, HMAC webhook signing, IP/PII telemetry scrubbing, responsive accessibility (`WCAG 2.1 AA`), and ML offline/worker pipelines across local CI and live cloud production deployments.
- Establish complete transparency separating features **Verified in Live Browser/Cloud Production (`a6b8b6a`)**, **Implemented Post-Audit (`30321c2`/`04f4013`)**, **Partially Verified at Human/Role Checkpoints**, and **Deferred by Design (`DEF-01`–`DEF-05`)**.

---

## 2. Scope

### 2.1 In Scope

- **Public & Multilingual Localization (`PUB-01`–`09`):** Landing chapters, Three.js `EcosystemCampus` 3D interactions/reset, lazy Spline showcase, `9`-language selection & reload persistence, mobile drawer, secondary pages (`/about`, `/features`, `/how-it-works`, `/ai-agents`), and custom `404` (`not-found.tsx`).
- **Authentication, Session Security & Onboarding (`AUTH-01`–`08`, `STU-02`, `30321c2`):** Email 6-digit OTP (`60s` cooldown + replay guard), Email + Password + Logout, PKCE `Google` / `GitHub` / `LinkedIn OIDC`, scanner-safe `token_hash` Password Recovery + OTP fallback, SSR fail-closed route guards (`307 -> /login`), open-redirect defense (`//evil.com`), CORS, and database-backed 5-step onboarding redirect enforcement.
- **Career Passport, Resume Studio & Settings (`STU-01`, `STU-03`–`09`):** Canonical Passport CRUD, `ensure_for_user` provisioning, private `resumes` storage (`5 MB` MIME + `.exe` rejection + signed URLs), automatic flat/nested skill sync, passport-to-resume generation, edit versioning, ATS check, NLI tailoring rejection of unsupported claims, `.pdf`/`.docx` export, delete lifecycle, DPDP quiet hours (`22:00–07:00 IST`), and RFC 8058 unsubscribe.
- **Opportunity Discovery, ML, Research & Watchtower (`OPP-01`–`06`):** Cursor pagination (`60 -> 120 -> 180`), accessible `#filter-*` dropdowns, `?environment=simulation`, semantic `384-d` `pgvector` matching (`minilm-nexteras-v1` offline `25/25`), Olostep search/freshness, Crustdata enrichment, deterministic eligibility (`M06`), `.ics` exports (even `Deadline TBD`), Watchtower CRUD + `.local` SSRF block (`422`), and slim-API `/ml/health` graceful `200 degraded_api_only` / `503` behavior.
- **Voice AI, 9-Tool Copilot & Mock Interview (`VOI-01`–`03`):** `30s` Redis `GETDEL` voice tickets, Hindi/multilingual drawer UI, `gemini-3-flash-preview` Copilot tool calls + conversation reload, multi-turn `M14` interview scoring & `Strengths`/`Next Improvements` UI.
- **LangGraph (`M01`–`M14`), ACC, Env A Guard & Env B Playwright Sandbox (`APP-01`–`05`):** Live ACC telemetry integrity (`MiniLM`, `API ONLY (DEGRADED)`, measured latencies, `pause`/`resume`/`query`), unpinned `full_pipeline` locked to `simulation`, Env A `403`, `M11` interrupt freeze + pre-submit PNG, approved Playwright submits across `Deccan Robotics`, `Nalanda AI`, and `Kaveri Cloud` (`NX-SBX-*` receipts + post-submit screenshots).
- **n8n Cloud, Resend Email & Observability (`SYS-01`–`04`, `AUT-01`–`02`, `OBS-01`–`02`):** HMAC-SHA256 webhook verification (`300s` replay guard), `WF-00a`–`WF-10` executions, M11 `403` callback block, Resend custom-domain delivery (`mail.nexteras.terrafluxapp.xyz`), PostgreSQL RLS, Sentry EU IP/email scrubbing, PostHog US IP-discard & opt-out verification.
- **Company Verification, University Portal & Admin Review Desk (`PRT-01`, `PRT-02`, `04f4013`):** Student `403` isolation across all Company/University routes (verified live `a6b8b6a`), plus post-audit (`04f4013`) CIN/GSTIN/Udyam validation, private `company-documents` upload, Admin verification workflow (`/admin/verifications`), and BVRIT consent-scoped tracking (`/university/applications`).

### 2.2 Out of Scope

- Live external corporate registry verification APIs (`MCA21/API Setu`, `GSTN`, `MSME Udyam` automated lookup, automated company trust scoring, DIN/eKYC — `PLANNED_FUTURE_INTEGRATION`).
- Real external Environment A third-party ATS form auto-submission, CAPTCHA/Turnstile/MFA solving, or portal password storage (excluded permanently by ethical safety design).
- Deferred capabilities `DEF-01` (DigiLocker/NAD pull), `DEF-02` (supervised GBDT clickstream training `< 500` real sessions), `DEF-03` (Meta WABA live WhatsApp sends), `DEF-04` (Two-Way Google Calendar OAuth sync), and `DEF-05` (synchronous pretrained DeBERTa in slim RAM-limited API).
- High-scale stress loading beyond `5,000` concurrent WebSocket voice/web users and vendor-internal SLA testing of Supabase/Vercel/Railway/Resend infrastructure.

---

## 3. Test Strategy

### 3.1 Levels of Testing

1. **Unit Testing:** Isolated logic validation across backend Python services, Pydantic `StrictCamelModel` contracts, HMAC/unsubscribe crypto, NLI lexical verifiers, eligibility rules (`135` API unit tests + `5` ML route tests in `tests/unit` / `test_ml_routes.py`; expanded to `141` at `04f4013`), frontend native Node runner (`apps/web/tests/*.test.js` & `packages/api-client`: `36` checks covering auth/redirects/routes/observability), and offline ML suites (`ml/.venv`: `25/25` passing across `7` test modules; earlier full `32/32` run verified baseline).
2. **Static Analysis, Contract Parity & Secret Hygiene:** Monorepo TypeScript strict check (`pnpm -r run type-check`, `5/5` workspaces), ESLint (`next lint`), Next.js production compile (`34` routes at `a6b8b6a`; `38` built app routes at `04f4013`), Python `ruff check` (`117` files) & `ruff format --check`, `mypy --strict` (`73–75` source files), static n8n JSON verification (`3/3` checks across `15` exports), and `gitleaks` CI secret scan (`4/4` GitHub Actions jobs green).
3. **Integration Testing:** Live PostgreSQL `17` schema, RLS, `SKIP LOCKED` outbox idempotency, preference/unsubscribe/SSRF `.ics` integration (`test_database_schema.py`, `test_n8n_outbox_postgres_live.py`, `test_ml_routes.py`), ARQ worker `--healthcheck` across PG17 & Redis, and live outbox webhook HMAC fan-out (`9/9` verified webhooks).
4. **System & Cross-Viewport Browser Testing (Phase 8 & Live Production Audits):**
   - **Pre-Production Cross-Viewport Playwright Matrix:** `115/115` checks (`40` public renders + `75` authenticated renders across `1440×900`, `1366×768`, `768×1024`, `375×812`, `390×844` + `15/15` SSR login redirects) cleanly passing with `0` horizontal overflows (`scrollWidth <= innerWidth`) and `0` JS page errors.
   - **Deployed Production Playwright Matrix (`verify_deployed_web_playwright.py`):** `84/84` live checks (`28` public + `56` authenticated across `1440`, `1280`, `768`, `390` viewports).
   - **Live Interactive Chrome DevTools Production Audit (`a6b8b6a`, `55` Tracked Checks):** Real user authentication (`demo.student@example.com`), Gemini Copilot, real PDF upload, Olostep crawl, Playwright Chromium Env B runs, n8n Cloud execution inspection (`#155`–`#179`), Sentry EU, and PostHog US checks yielding **`25` PASS, `19` RETEST PASSED, `6` PARTIAL (Human/Account Boundaries), `5` DEFERRED (`DEF-01`–`05`), and `0` unresolved `P0`–`P1` defects**.
5. **User Acceptance Testing (UAT) & Founder Operational Verification:** Validation by first-year founder/student (`demo.student@example.com`) covering OTP, OAuth linkings, password reset, `my_resume.pdf` extraction, Sandbox checkout flows, and readiness sign-off (`FINAL_PRODUCTION_READINESS_ASSESSMENT.md`).

### 3.2 Types of Testing

- **Functional Testing:** End-to-end verification of every student workflow (Discover → Understand → Match → Prepare → Approve → Apply → Verify → Monitor → Improve) plus error/edge states (`400`, `401`, `403`, `404`, `422`, `503`).
- **Regression Testing:** Re-running unit, static, integration, ML (`25/25`), and live Chrome retests after each defect patch (`BUG-001`–`013` & `DEF-BR-001`–`018`).
- **Security & Privacy Testing:** Penetration checks on SSRF (`.local`, loopback), open-redirect (`//evil.com`), cross-tenant student/company/university reads/mutations (`403`/`404`), private `resumes` signed URLs (`404`/`400`), HMAC invalid sig/expired `300s` timestamp (`401`), M11 n8n bypass rejection (`403`), constant-time `hmac.compare_digest`, React2Shell upgrades (`Next 15.5.29`/`React 19.0.9`), OWASP headers, and Sentry/PostHog IP/email regex scrubbing.
- **ML Offline & Synthetic Evaluation Testing:** Benchmarking `minilm-nexteras-v1` (`24` held-out synthetic queries vs `48` docs: `Recall@1` `0.7917 -> 1.0000`), `paraphrase-multilingual-MiniLM-L12-v2` across `8` locales + fallback hooks, `nli-deberta-v3-small` (`0.8889` accuracy, `0.0` false-supported) vs lexical fallback (`0.7778` accuracy, `0.0` false-supported), and `DeterministicEligibilityEngine` (`1.0` exact accuracy, `0.0` false eligible).
- **Accessibility (`WCAG 2.1 AA`) & Responsive Testing:** Chrome DevTools form-field `#id`/`aria-label` checks, `0` console/a11y regressions on fixed pages (`#passport-category`, `#filter-*`, `#agent-search-input`, `#resume_id`), mobile drawers at `390×844`, WebGL `webglcontextlost` recovery.
- **Fault Injection & Graceful Degradation Testing:** Upstream Gemini `503` rapid multi-model failover (`test_gemini_client_failover_immediately_on_upstream_503`), missing `torch` in slim API (`200 degraded_api_only`), invalid PG foreign key nullification on `delivery-receipt`, and missing pre-restart screenshot `404` UI fallback.

---

## 4. Test Environment

- **Production Target Under Audit:** Vercel frontend (`https://nexteras.terrafluxapp.xyz`), Railway `nexteras-api` (`https://api.nexteras.terrafluxapp.xyz`) + `nexteras-worker` + `Redis`, Hosted Supabase (`bmaousfsdtqudvmbbhmb`, PG `17.12`, `ap-northeast-1`), `sanjusk.app.n8n.cloud` (`v3.4.1`), Resend (`mail.nexteras.terrafluxapp.xyz`), Sentry EU, and PostHog US (`project/781302`). *(Test execution obeys zero destructive writes and protects legacy `terrafluxapp.xyz`.)*
- **Local & CI Runners:** Windows PowerShell / Ubuntu GitHub Actions runners (`Node 22`, `pnpm 12.4.2`, Python `3.13` slim `apps/api/.venv` + CPU ML `ml/.venv`), local Docker PG `17` (`127.0.0.1:54332`) strictly isolated from `HOSTED_DATABASE_URL`, local Redis, ephemeral mock GoTrue (`:54399`) for pre-deploy authenticated Playwright matrix.
- **Test Accounts & Fixtures:** Verified canonical student (`demo.student@example.com`, linked Google/GitHub/LinkedIn OIDC) with preserved real upload `my_resume.pdf` and strict cleanup of synthetic `[AUDIT-TEST]` entities; three Environment B allowlisted Sandbox partners (`Deccan Robotics`, `Nalanda AI`, `Kaveri Cloud`); seeded B.V. Raju Institute of Technology (`bvrit.ac.in`).

---

## 5. Sample Test Cases & Audited Defect Summary

### 5.1 Comprehensive Functional, Security, AI & Portal Test Cases

| Test ID | Description | Test Steps | Expected Result | Priority |
| :--- | :--- | :--- | :--- | :--- |
| **TC-01** | Verify 6-digit Email OTP login & replay block | 1. Open `/login` 2. Enter email & click Send OTP 3. Verify 60s cooldown & `<6`-digit guard 4. Submit 6-digit OTP (`000000`) 5. Re-submit same OTP | `POST /otp` `200`; `/verify` logs in (`307 -> /overview`); replay blocked with `403 otp_expired`; session persists reload | High |
| **TC-02** | Verify OAuth PKCE linking & fail-closed SSR guards | 1. Visit `/overview` unauthenticated 2. Visit `/login?next=//evil.com` 3. Sign in via Google / GitHub / LinkedIn OAuth | Step 1 redirects `307 -> /login?next=%2Foverview`; Step 2 neutralizes `//evil.com`; Step 3 links canonical user (`200`) | High |
| **TC-03** | Verify scanner-safe password reset (`AUTH-04`) | 1. Request reset on `/forgot-password` 2. Open `/reset-password?token_hash=...&type=recovery` (simulate `GET` email scanner) 3. Click verify button & update password | Initial `GET` triggers zero `/verify` consumption calls; confirmation `POST` + 6-digit OTP fallback updates password cleanly | High |
| **TC-04** | Verify enforced 5-step onboarding & Decimal CGPA (`30321c2`) | 1. Authenticate student with `onboarding_completed=false` 2. Clear College on Step 2 and click Next 3. Enter `"BVRIT"` + prefilled `"8.50"` CGPA & complete Step 5 w/ consent | User routed to `/onboarding`; blank College blocked; `"8.50"` advances cleanly; completion persists `onboarding_completed=true` | High |
| **TC-05** | Verify 9-language UI switcher & 3D `EcosystemCampus` | 1. Open `/` at desktop & `390×844` 2. Switch `EN -> HI -> TE` and hard reload 3. Click `Companies`, `Students`, `Reset Overview` | Language persists via `localStorage`/API across `/#voice-ai`; `Reset Overview` restores `Central AI Intelligence Core` (`0` overflow) | Medium |
| **TC-06** | Verify Career Passport CRUD & auto-provisioning | 1. Open `/career-passport` on newly initialized student 2. Add Project via `#passport-category` 3. Reload page 4. Delete item | `ensure_for_user` prevents `404`; completeness rises (`35%->50%`), persists reload, restores on delete (`50%->35%`), `0` a11y warnings | High |
| **TC-07** | Verify resume upload security & auto skill sync | 1. Upload `.exe` on `/resume` 2. Upload `.txt`/`.pdf` (`<= 5 MB`) without extra flags | `.exe` rejected (`422`); valid upload saved privately (`signedUrl` `200`); extracted skills auto-merge into canonical profile (`45%->60%`) | High |
| **TC-08** | Verify Passport resume generation, NLI tailor & exports | 1. Click `Generate from Career Passport` 2. Edit summary & reload 3. Run `ATS Check` & `Tailor to Opportunity` 4. Download `PDF` & `DOCX` | Summary persists reload; ATS breakdown returns (`80%`); lexical NLI rejects unsupported claims; valid `%PDF-1.3` & `PK` `.docx` download | High |
| **TC-09** | Verify cursor pagination, `?environment=simulation` & pgvector | 1. Open `/opportunities` 2. Click `Load More` twice 3. Filter `Mumbai` / `Remote` 4. Open `/opportunities?environment=simulation` 5. Run `Semantic Match` | Catalog grows `60->120->180` (`0` dupes); simulation URL renders `3` Sandbox partners; distinct semantic queries return distinct rankings | Medium |
| **TC-10** | Verify Olostep discovery, freshness sweep & Crustdata | 1. Trigger `Discover Fresh Real Roles` (`"AI Intern Hyderabad"`) 2. Run `Verify Link Freshness` | Returns new verified listings (`9` new accepted); freshness sweep audits HTTP status (`0` crash) and logs metrics in `olostep_usage_logs` | Medium |
| **TC-11** | Verify deterministic eligibility `M06`, Save & `.ics` | 1. Open Env A `/opportunities/[id]` (`Deadline TBD`) 2. Click `Evaluate My Eligibility` 3. Toggle `Save` & reload 4. Click `Add to Calendar (.ics)` | Shows exact percentage + matched/missing skills (`0` hallucination); Save persists; `.ics` downloads `200 text/calendar` despite `TBD` | High |
| **TC-12** | Verify Watchtower SSRF protection & notifications | 1. On `/notifications`, submit `http://internal.local` monitor 2. Add valid `https://` monitor -> reload -> pause -> delete | `.local` blocked (`422`); valid monitor created (`201`), persisted, toggled (`200`), and deleted cleanly (`204`) | High |
| **TC-13** | Verify slim-API ML degradation (`OPP-06`) & `ml/.venv` suite | 1. Call `/api/v1/ml/health` without JWT 2. Call authenticated `/ml/health` & `/ml/extract-resume` on Railway API 3. Run `pytest` in `ml/.venv` | Unauth returns `401`; authed returns `200 degraded_api_only` and CORS `503`; `ml/.venv` passes `25/25` (`minilm-nexteras-v1` `1.00 Recall@1`) | High |
| **TC-14** | Verify AI Copilot 9-tool chat & Voice WS ticket (`M13`) | 1. Switch global drawer to `HI` (`"इंडिक वॉइस कोपायलट"`) 2. Issue voice ticket 3. Ask Copilot skill/opportunity query on `/voice-ai` & reload | `POST /voice/tickets` `200` (`ttlSeconds: 30`); Gemini `3-flash-preview` invokes live DB tools (`get_career_passport`, `search_opportunities`, etc.) & persists | High |
| **TC-15** | Verify Mock Interview `M14` scoring & rubric cards | 1. Start mock session on `/interview` 2. Submit 3 answers 3. Hard reload `/interview` | Persists `overall_score` (`98.33/100`) and displays `Score`, `Summary`, `Strengths`, and `Next Improvements` cleanly (`0` console errors) | Medium |
| **TC-16** | Verify Agent Control Center telemetry & Env B locking (`M01`–`M14`) | 1. Open `/agent-control-center` 2. Inspect `Integrations` & `Telemetry` 3. Run unpinned `LAUNCH PIPELINE` 4. Send `pause`, `resume`, `query` | Shows `MiniLM`, `ATS PDF & DOCX`, amber `API ONLY (DEGRADED)`, real latency/success, idle `—`; unpinned pipeline stays strictly on Env B | High |
| **TC-17** | Verify Environment A real-portal auto-submit block | 1. On Env A `/opportunities/[id]` call `runPlaywright: true` / `/prepare-automation` 2. Inspect pinned Env A run & `/applications` card | Direct automation rejected (`403 real_external_submission_forbidden`); pinned run exits at `manual_completion_required`; card shows `Apply Externally (Manual)` | High |
| **TC-18** | Verify Env B Sandbox direct submission (`Deccan Robotics`) | 1. Open `/sandbox/apply/deccan-fullstack-intern` 2. Verify prefilled `9.20` CGPA, `#resume_id`, screening answers 3. Submit | Displays `Application Confirmed (Sandbox Simulation)` with `NX-SBX-*` code (`NX-SBX-2E1A39BE`) synced to `/applications` | High |
| **TC-19** | Verify M11 freeze -> Playwright `Approve & Resume Agent` (`Nalanda AI`) | 1. Launch Env B Playwright workflow (`M01`–`M10`) 2. Inspect `/applications` pending gate (`Prepared Form Packet Preview` + pre-submit PNG) 3. Click `Approve & Resume Agent` | Halts in `ready_for_review` with zero submit until click; after approval executes Chromium submit & persists `NX-SBX-2B2BB338` + post-submit PNG | High |
| **TC-20** | Verify dry-run M11 -> `Execute Approved Submit` fallback (`Kaveri Cloud`) | 1. Run dry-run (`runPlaywright: false`) 2. Click `Approve` (`200`) 3. Click `Execute Approved Submit` | Fallback populates required fields, captures `Playwright Post-Submit Screenshot` (`200 image/png`), and persists `NX-SBX-9755FC7C` | High |
| **TC-21** | Verify n8n HMAC security, replay window & `M11` `403` isolation | 1. Send invalid HMAC or `>300s` stale timestamp to `WF-00a` 2. Send `"action": "approve"` to `/internal/webhooks/n8n-callback` 3. Inject localhost SSRF to `/ingest-batch` | Invalid/stale rejected (`401`); M11 callback blocked (`403 m11_boundary_violation`); SSRF URL rejected (`insertedCount: 0`) | High |
| **TC-22** | Verify Resend email dispatch, quiet hours & RFC 8058 unsubscribe | 1. Trigger `user.first_login` / approval / resume event 2. Test `GET/POST /preferences/unsubscribe` (valid, invalid, missing) 3. Update quiet hours on `/settings` & reload | `WF-00b` delivers Resend email cleanly (`welcome_sent_at` stamped); respects `22:00–07:00 IST` (`skipped_quiet_hours`); invalid returns `400`/`422`; settings persist `200` | High |
| **TC-23** | Verify Sentry EU / PostHog US PII & IP scrubbing | 1. Load `/login` & generate resume 2. Inspect Sentry payload & PostHog events | Both emit `HTTP 200` (`0` CSP errors); Sentry strips IP & masks inline email/auth header (`[Filtered]`); PostHog sets `$ip: null` w/ Autocapture `OFF` | High |
| **TC-24** | Verify Student `403` RBAC isolation on Company/University portals | 1. Sign in as `student` 2. Navigate to `/company/{dashboard,create,candidates,applicants}` & `/university/{dashboard,students,verification}` | API returns `403` across all protected routes; `/company/create` disables `Publish to Ecosystem` & displays role switcher (`0` JS errors) | High |
| **TC-25** | Verify Company Verification dossier & private doc gate (`04f4013`) | 1. Sign in as recruiter 2. Register org at `/company/verification` w/ invalid then valid `CIN`/`GSTIN`/`Udyam` 3. Upload PDF into `company-documents` 4. Attempt `/company/create` before `VERIFIED` | Invalid statutory formats blocked (`422`); valid draft & private PDF upload succeed; `/company/create` enforces `VERIFIED` backend/UI gate | High |
| **TC-26** | Verify Admin Verification Review Desk (`04f4013`) | 1. Sign in as `admin` & open `/admin/verifications` 2. Filter queue, inspect signed doc URL 3. Issue `VERIFIED` / `NEEDS_MORE_INFORMATION` decision | Status updates atomically, immutable `company_verification_audit_logs` row created, recruiter notified, verified company unlocked | High |
| **TC-27** | Verify BVRIT University isolation & student consent scope (`04f4013`) | 1. Set Student A consent `none` & Student B `academic_and_applications` at BVRIT 2. Query `/university/students` & `/university/applications` as BVRIT admin 3. Check `university_access_audit_logs` | Non-BVRIT students blocked; Student A masked; Student B shown without private resume bytes; every query audited in `university_access_audit_logs` | High |
| **TC-28** | Verify ARQ Worker `--healthcheck` & scheduled outbox drain | 1. Run `python -m app.tasks.worker --healthcheck` 2. Enqueue PG17 outbox events & drain via dispatcher | `--healthcheck` exits `0` (`worker_liveness=True database=True redis=True`); `9/9` live outbox webhooks pass `verify_webhook_signature` (`deadLetter: 0`) | High |
| **TC-29** | Verify Cross-Tenant ownership isolation & Private Storage RLS | 1. Student B requests `GET`/`PATCH`/`DELETE` on Student A records & signed resume URL 2. Request resume URL anonymously | All Student B operations return `404`; anonymous bucket access returns `400`; only Student A gets `200` signed URL | High |
| **TC-30** | Verify Market Analytics counters (`/analytics`) | 1. Open `/analytics` after submitting Env B Sandbox applications 2. Verify backend KPIs vs UI | Displays live `totalOpportunities` (`200`), `totalApplications` (`3`), location chart, and top skill demand (`0` errors) | Low |
| **TC-31** | Verify Gemini `503` rapid upstream failover | 1. Inject `HTTP 503` on primary preview model in unit test 2. Verify live chat continuity | Client breaks out of congested preview model immediately to fallback model sequence instead of exhausting all keys | Medium |
| **TC-32** | Verify cross-viewport responsiveness (`360px`–`1440px`) | 1. Render all public & authenticated routes at `1440`, `1366`/`1280`, `768`, `375`/`390` | `0` horizontal overflows (`scrollWidth <= innerWidth`), `0` JS `pageErrors`, `0` unintended HTTP `5xx` across `115/115` & `84/84` matrices | High |

### 5.2 Consolidated Audited Defect, Blocker & Post-Audit Summary

Across all `46` audited files in `docs/qa/`, engineering and QA identified and resolved **`13` pre-audit integration defects (`BUG-001`–`BUG-013`)**, **`8` deployment activation blockers (`BLOCKER-001`–`BLOCKER-008`)**, and **`22` live Chrome audit findings (`DEF-BR-001`–`DEF-BR-022`)**:
- **Resolved & Verified Security / Core Fixes (`P0`/`P1`/`P2`):** Prevented role-escalation via spoofed work emails (`BUG-001`) and cross-tenant Company/University reads (`BUG-002`/`003`/`DEF-BR-018`); mapped `ingest-batch` status enums to PG CHECK constraints (`BUG-012`); eliminated middleware cross-origin prefetch loops (`BUG-011`) and `try_upsert_student_embedding` `20s` timeout (`BUG-010`); locked unpinned `full_pipeline` strictly to Env B (`DEF-BR-012`); built Playwright headless Chromium into `Dockerfile.api` (`DEF-BR-011`) + required-field fallback (`DEF-BR-017`); hardened scanner-safe `token_hash` reset (`DEF-BR-002`); fixed slim-API `/ml/health` `500` crash (`DEF-BR-009`), auto-provisioning `ensure_for_user` (`DEF-BR-003`), auto skill-sync (`DEF-BR-007`), `If v2.2` n8n nodes + `delivery-receipt` PG FK nullification (`BLOCKER-005`), Gemini `503` rapid failover (`BLOCKER-006`), Sentry inline email scrubbing (`BLOCKER-007`), and `Next.js 15.5.29` / `React 19.0.9` React2Shell upgrades.
- **Open Minor Nuances & Cloud Boundary (`4` remaining items):**
  - `DEF-BR-021` (`P2` — Cloud Check Pending): n8n Cloud Tab 12 session `/signin` redirect paused verification of `BUG-013` (`inputSource: "passthrough"`) re-sync inside live Workflows UI (`#155`–`#179` prod executions passed).
  - `DEF-BR-019` (`P3`): Move local container Playwright PNGs (`test-results/screenshots/*.png`) to private Supabase Storage so pre-restart screenshots persist across redeploys.
  - `DEF-BR-020` (`P3`): Guard re-queuing dry-run M11 on already-`submitted` application rows so CTA visibility remains intuitive.
  - `DEF-BR-022` (`P3`): Archive legacy Dec-01 `NEXTERAS-FRONTEND-1` Sentry test issue and optionally expose extra `/analytics` sub-counters.
- **Post-Audit Delta (`30321c2` & `04f4013`):** Added database-enforced student onboarding (`profiles.onboarding_completed`) and complete Company Verification (`/company/verification`), Admin Review Desk (`/admin/verifications`), and BVRIT University Governance (`/university/applications`, `consent_scope`); these new `04f4013` surfaces are implemented and await interactive multi-role browser E2E runs (`company` & `admin` accounts).

---

## 6. Roles and Responsibilities

| Role | Responsibility |
| :--- | :--- |
| **Test Lead / Architecture QA (`Sanjay` & QA Harness)** | Defines test strategy, enforces `55`-check verification gates, coordinates Chrome/CI regression runs, reviews defect triage (`P0`–`P3`), and compiles final readiness & handover assessments. |
| **ML & Frontend Engineers (`Sanju`, `Team SyNtRax`)** | Maintain `ml/.venv` benchmark harnesses (`minilm-nexteras-v1`, NLI, deterministic rules), Next.js unit tests, accessibility compliance (`WCAG 2.1 AA`), 3D/Voice UX, and fix frontend defects (`DEF-BR-001`–`018`). |
| **Backend, DB & Automation Engineers (`Ramaraju`, `Sanjeeth`, `Team SyNtRax`)** | Maintain FastAPI `pytest` (`unit` + live PG17 `integration`), `mypy --strict`, `ruff`, LangGraph `M11` isolation, Playwright Env B runner, ARQ crons, and n8n/Resend HMAC workflows (`BUG-001`–`013`). |
| **Multi-Role UAT Participants (`Student`, `Recruiter`, `BVRIT Placement`, `Admin`)** | Validate end-to-end live email OTP, OAuth PKCE, real resume parsing, `getUserMedia` voice audio (`VOI-01`), Company dossier verification, and institutional BVRIT placement readiness workflows before campus pilot rollout. |

---

## 7. Risks and Contingencies

| Risk | Impact | Mitigation |
| :--- | :--- | :--- |
| **Gemini API `503` congestion or quota limits** | Slows or blocks AI Copilot (`M13`), Interview grading (`M14`), or extraction fallback | Implemented multi-key rotation, immediate `break` to fallback models (`gemini-3-flash-preview`, `3.1-flash-lite`, `2.5-flash`), deterministic offline chat/interview fallbacks, and Voice -> Text degradation. |
| **Slim API container RAM limits vs. heavy ML models** | `OOM` crashes if `torch`/`DeBERTa` loaded inside `nexteras-api` | Enforced slim-API split (`ENABLE_PRETRAINED_NLI=False`, `200 degraded_api_only`, fast lexical NLI live) while dedicating `3.6 GB` `nexteras-worker` + Redis for vector encoding (`DEF-05`). |
| **External Environment A anti-bot / CAPTCHA / link rot** | Risks broken autonomous runs or portal Terms violation | Hard `403` block & `manual_external_required` handoff on Env A; `WF-03b` & `/verify-freshness` expire dead URLs; Env B hosts clean isolated simulation portals with zero CAPTCHA bypass. |
| **Ephemeral Railway container disk loss (`DEF-BR-019`)** | Pre/post Playwright screenshots created before a redeploy return `404` | UI renders a non-crashing fallback notice on old logs while active runs return `200`; roadmap item migrates blobs to private Supabase Storage. |
| **Institutional email scanner pre-consuming reset links** | One-time recovery links expire (`otp_expired`) before user opens browser | Deployed `/reset-password?token_hash=...&type=recovery` with human-clicked `POST` confirmation button + 6-digit recovery OTP fallback (`DEF-BR-002`). |
| **n8n Trial quota exhaustion or un-synced cloud workflow draft (`DEF-BR-021`)** | Automated digests paused or `executeWorkflowTrigger` validation stall | Trial cadences tuned sustainably (`101/1000` used); repo JSON blueprints (`inputSource: "passthrough"`) validated `3/3`; critical in-app & transactional outbox states persist safely in PostgreSQL. |
| **Supabase Free Plan lacking automated daily backups (`BLOCKER-003`)** | Schema migration mistake risks unrecoverable state loss | Mandatory `pg_dump` custom + plain SQL backups stored locally in gitignored `logs/db_backups/` before applying any production SQL migration. |

— End of Document —
