# NexteRaS (Opportunity OS) — Complete System Operation Manual & Founder Demonstration Guide

**Release Covered:** Audited Commit `a6b8b6a` (`a6b8b6aaaa3de32b8edabaff3e4982c4fdb463c0`) & Phase 21 Documentation (`19234b8`)  
**Live Frontend URL:** `https://nexteras.terrafluxapp.xyz` (Vercel)  
**Live Backend API URL:** `https://api.nexteras.terrafluxapp.xyz` (Railway `nexteras-api` & `nexteras-worker`)  
**Primary Sources:** Verified browser walkthroughs, source inspections, and the 16 Phase 21 QA reports under `docs/qa/` ([`FINAL_BROWSER_AUDIT_REPORT.md`](file:///d:/ai%20career%20intelligence%20autonomous%20system/docs/qa/FINAL_BROWSER_AUDIT_REPORT.md), [`FINAL_FEATURE_INVENTORY.md`](file:///d:/ai%20career%20intelligence%20autonomous%20system/docs/qa/FINAL_FEATURE_INVENTORY.md), [`FINAL_PRODUCTION_READINESS_ASSESSMENT.md`](file:///d:/ai%20career%20intelligence%20autonomous%20system/docs/qa/FINAL_PRODUCTION_READINESS_ASSESSMENT.md)).

---

## How Status Labels Are Used in This Guide

Every feature in this manual carries one exact evidence-based status so you never overclaim during a hackathon demo or investor review:

- **IMPLEMENTED AND VERIFIED** — Operated end-to-end in live production Chrome / API / database checks during the audit (`55`-item audit: `25` direct pass + `19` retest passed after fixes = `44` fully verified).
- **IMPLEMENTED — PARTIALLY VERIFIED** — Core implementation works, while one external or human boundary was not exercised (`6` items: live mic permission `VOI-01`, n8n Tab 12 `/signin` re-auth for `Workflows` tab `SYS-03`/`AUT-01`, live `/register` new-user creation `AUTH-01`, positive write mutations on Company/University portals `PRT-01`/`PRT-02`).
- **IMPLEMENTED — NOT VERIFIED** — Code exists in repository, without live browser execution evidence.
- **PARTIALLY IMPLEMENTED** — Database/UI hooks or toggles exist while external transport credentials remain unprovisioned (e.g., WhatsApp alert settings, Company/University verification flows without verified test accounts).
- **PLANNED / FUTURE INTEGRATION** — Intentionally not built yet (e.g., external DigiLocker / NAD bridge, supervised LightGBM/XGBoost GBDT ranker).
- **DEFERRED BY DESIGN** — Intentionally turned off or excluded in v1 for safety, RAM budget, or anti-fabrication policy (`DEF-01` through `DEF-05`).

---

## SECTION A — PRODUCT OVERVIEW

### A.1 What NexteRaS Is & What Problem It Solves
**NexteRaS (Opportunity OS)** is a multilingual, safety-guarded career intelligence and autonomous application assistant built primarily for Indian college students (Tier 1, Tier 2, and Tier 3 institutions), with verified portals for hiring companies and university placement cells.

Indian students face five everyday bottlenecks:
1. **Fragmented discovery:** Internships, hackathons, fellowships, and campus drives sit scattered across dozens of job boards and PDFs, often with broken or expired links.
2. **Eligibility confusion & misleading AI advice:** Standard AI chatbots guess eligibility badly (e.g., rounding up CGPA or missing strict graduation-year or backlog cutoffs) and often hallucinate fake resume achievements.
3. **English-only barriers:** Millions of capable students are more comfortable exploring careers and practicing interviews in regional Indian languages (**9 supported languages:** English, Hindi, Telugu, Tamil, Kannada, Malayalam, Bengali, Marathi, Gujarati).
4. **Repetitive application prep:** Filling long forms and tailoring resumes for every role takes hours—yet unchecked auto-apply bots violate employer terms of service and send spam.
5. **Unverified college credentials:** Recruiters struggle to trust self-reported CGPA and projects without institutional validation.

NexteRaS solves this by unifying one **Canonical Career Passport** (single source of truth for academic records, skills, projects, and resumes) with:
- **Hybrid discovery (`pgvector` semantic search + live Olostep web discovery + link freshness checks)**
- **Zero-hallucination deterministic eligibility rules**
- **Grounded NLI-checked resume tailoring** (blocks unsupported metrics instead of inventing fake percentages)
- **Voice & Text AI Copilot + Mock Interview grading across 9 languages**
- **Checkpointed LangGraph automation (`M01`–`M14`)** that prepares applications and **strictly pauses at Human Approval Gate (`M11`)**, keeping **Environment A (real external portals)** manual while letting you showcase end-to-end **Environment B (Fictional Sandbox)** automation safely.

### A.2 Target Users & Roles
1. **Students (`student` role — primary experience):** Discover real opportunities (`Env A`) and safe sandbox roles (`Env B`), manage Career Passport, upload/generate/analyze/tailor/export PDF & DOCX resumes, run AI Copilot & Mock Interviews, inspect LangGraph preparation, approve submissions manually, track deadlines (`.ics`), and monitor target companies via Watchtower.
2. **Company Recruiters (`company` role — verification-gated):** Post real opportunities into the index, search candidate profiles, and advance applicant stages (`/company/*`). Requires verified `company` role (`403 Forbidden` for students).
3. **University Placement Cells (`university` role — verification-gated):** Monitor institutional placement cohorts and approve student academic credentials (`/university/*`). Requires verified `university` role (`403 Forbidden` for students).

### A.3 End-to-End Lifecycle (`DISCOVER -> UNDERSTAND -> MATCH -> PREPARE -> APPROVE -> APPLY -> VERIFY -> MONITOR -> IMPROVE`)

| Stage | What the Student Does | What NexteRaS Does Internally | Concrete Output Produced | Responsible Module(s) |
|---|---|---|---|---|
| **1. DISCOVER** | Opens **Opportunities** (`/opportunities`), types keywords or runs **Semantic Match (pgvector)** / **Discover Fresh Real Roles (Olostep)**, or sets **Watchtower** monitors (`/notifications`). | Searches indexed PostgreSQL listings, runs 384-d cosine similarity via HNSW (`pgvector`), scrapes/normalizes web results (`Olostep`), filters out dead URLs (`Verify Link Freshness`), and deduplicates (`M03`/`M04`). | Ranked list of real **Env A** opportunities and simulated **Env B** sandbox roles. | `apps/web` `/opportunities`, `/notifications`; `apps/api` `opportunities.py`, `intelligence.py`; LangGraph `M03`/`M04`/`M05` |
| **2. UNDERSTAND** | Opens an opportunity card (`/opportunities/[id]`) or asks the **Voice / Text Copilot** (`/voice-ai`, bottom-right mic icon). | Displays full JD, required skills, deadline `.ics` export, and clear **Environment A (Real-World)** vs **Environment B (Sandbox)** badge; Copilot calls backend tools (`get_career_passport`, `search_opportunities`) rather than guessing. | Clear role summary, source portal link, `.ics` file, or multilingual explanation. | `/opportunities/[id]`, `VoiceDrawer`, Gemini `M13` |
| **3. MATCH** | Clicks **Evaluate My Eligibility** on `/opportunities/[id]`. | Runs **`DeterministicEligibilityEngine`** (strict checks on CGPA, graduation batch, degree/branch, location, work mode) plus skill overlap analysis (`M06`). | Exact numeric match score (e.g., `32.5%` or `90%+`), eligible/ineligible verdict, matched skills, and missing skill gaps. | `EligibilityService`, `ml/src/eligibility`, LangGraph `M06` |
| **4. PREPARE** | Builds **Career Passport** (`/career-passport`), uploads PDF/DOCX or generates resume (`/resume`), runs **ATS Check** / **Tailor to Opportunity**, or starts **Mock Interview** (`/interview`) / **Run Sandbox Automation Agent**. | Parses PDF/DOCX (`pymupdf`/`python-docx`), auto-merges extracted skills into `student_profiles`, updates 384-d embeddings, tailors bullets checked by NLI guardrail (`M08`/`M09`), pre-fills sandbox forms (`M10`), and saves Playwright pre-submit PNG. | ATS breakdown, grounded tailored resume (rejected unsupported claims shown clearly), pre-submit packet + PNG preview, PDF/DOCX binary exports. | `/career-passport`, `/resume`, `/interview`, LangGraph `M02`/`M08`/`M09`/`M10` |
| **5. APPROVE** | Opens **Applications** (`/applications`) and reviews **Human-in-the-Loop Gate** (`Prepared Form Packet Preview` + pre-submit PNG), then clicks **Approve**, **Approve & Resume Agent**, or **Reject**. | LangGraph stops cleanly at **`M11` (`langgraph.types.interrupt`)**, stores state in PostgreSQL `checkpoints`, and waits indefinitely. Only the authenticated student can click Approve (`n8n` cannot bypass `403`). | Explicit `approved` or `rejected` decision recorded; workflow wakes on exact `thread_id`. | `/applications`, `AgentControlCenter`, LangGraph `M11` (`ApprovalService`) |
| **6. APPLY** | **Env A (Real):** Clicks **Apply Externally (Manual)** / **Apply on Official Portal** and submits personally.<br>**Env B (Sandbox):** Submits `/sandbox/apply/[slug]` directly or clicks **Approve & Resume Agent** / **Execute Approved Submit**. | **Env A:** Hard-blocked from auto-submit (`403 real_external_submission_forbidden`).<br>**Env B:** Headless Playwright Chromium fills sandbox form, attaches resume, clicks **Submit Sandbox Application**, captures **Playwright Post-Submit Screenshot**, and stores receipt. | Real confirmation receipt (`NX-SBX-XXXXXXXX`) for Env B; clean manual tracking (`drafting` -> user self-apply) for Env A. | `playwright_runner.py`, `/sandbox/apply/[slug]`, LangGraph `M12` |
| **7. VERIFY** | Checks **Receipt badge** & **Browser Execution Logs** on `/applications`, and checks **Active Role** / credential badge on `/career-passport` & `/role-selection`. | Stores audit log rows (`BrowserExecutionLog`), verifies `NX-SBX-*` code, and checks `university_verifications` (`M07`). *(DigiLocker pull is `PLANNED`.)* | Immutable audit trail (confirmation code + screenshot proof + verified status). | `/applications`, `/career-passport`, `/university/verification` |
| **8. MONITOR** | Watches unread **Notifications bell** (`/notifications`), **Agent Control Center** (`Events`, `Telemetry`, `Workflows`), and receives emails (`WF-05`/`06a`/`06b`/`07`). | ARQ worker runs `dispatch_outbox_events` every 15m -> HMAC-signed webhooks trigger **n8n Cloud** (`WF-00a` -> `WF-00b`/Resend) obeying quiet hours (`22:00–07:00 IST`) and unsubscribe consent. | Timely status emails, `.ics` reminders, live SSE event telemetry, Sentry/PostHog health visibility. | ARQ worker, n8n Cloud, Resend, Sentry, PostHog |
| **9. IMPROVE** | Practices technical Q&A in **Mock Interview AI** (`/interview`), inspects **Market Analytics** (`/analytics`), fixes skill gaps highlighted on opportunity cards, and tunes profile/preferences. | Grades 3+ interview answers via Gemini into `Score`, `Summary`, `Strengths`, and `Next Improvements` (`M14`); aggregates real PostgreSQL top skills & locations on `/analytics`. | Actionable strengths/improvements rubrics and stronger future ATS/match scores. | `/interview`, `/analytics`, `/settings`, LangGraph `M14` |

---

## SECTION B — COMPLETE FEATURE INVENTORY

All `33` Next.js App Router routes/handlers, shared navigation chrome, LangGraph agents, n8n workflows, and deferred capabilities are inventoried below.

| Feature Name (UI / Route) | Location (Route / Menu / Tab) | Purpose | Availability Status | Dependencies Required | User Actions | Expected Result | Evidence / Audit Reference |
|---|---|---|---|---|---|---|---|
| **Landing Page Chapters (`01`–`07`), 3D Maquette & `Reset Overview`** | `/` (`LandingNavbar`, `EcosystemCampus`, `CampusHUD`) | Public introduction to NexteRaS, interactive role perspectives (`Companies`, `Students`, `Universities`, `Opportunities`), and chapter tracker | **IMPLEMENTED AND VERIFIED** | None (public); optional auth changes `Sign In` -> `Settings` | Scroll sections, switch 3D roles, click `Reset Overview`, open `390x844` mobile drawer | Clean rendering, WebGL perspective highlight resets cleanly to core `9 Native Languages`, `0` NexteRaS console errors (`1` external Spline log + `THREE.Clock` warning) | `PUB-01`, `PUB-03` (`768caf9` -> `a119bbc`) |
| **Public 9-Language Selector & Auth Navbar** | `/` Top-right **Select language** globe button & mobile drawer | Switch preview & UI language across `English`, `Hindi`, `Telugu`, `Tamil`, `Kannada`, `Malayalam`, `Bengali`, `Marathi`, `Gujarati` | **IMPLEMENTED AND VERIFIED** | `localStorage` (guests) or authenticated `/users/me` persistence | Open globe menu, pick language (e.g., `Hindi`), reload `/` | Language persists across reload, translates Voice AI showcase (`#voice-ai`), updates `<html lang>`; signed-in users see `Settings` + `Launch NexteRaS` | `PUB-02` (`a119bbc`) |
| **Public Marketing Pages (`/about`, `/features`, `/how-it-works`, `/ai-agents`) & Branded 404** | Footer links (`Footer navigation`) & any invalid URL (e.g. `/audit-nonexistent-page`) | Explain NexteRaS mission, feature suite, architecture, autonomous shuttles (`prefetch={false}` links), and custom error handling | **IMPLEMENTED AND VERIFIED** | None | Navigate via header/footer CTAs or open invalid URL | Clean HTTP `200` on marketing routes; HTTP `404` renders branded `not-found.tsx` with `/`, `/opportunities`, `/overview` links | `PUB-04`–`PUB-09` (`a119bbc`) |
| **Email Registration (`/register`)** | `/register` | Create `Student`, `Company`, or `University` account with Password or Magic Link / OTP and preferred language | **IMPLEMENTED — PARTIALLY VERIFIED** | Supabase Auth + inbox confirmation | Select role tab, fill Full Name/Email/Password (`>= 8` chars)/Language, submit & confirm OTP | Client blocks `<8`-char password with `0` network calls; live new-user DB creation was skipped per user boundary (`AUTH-01`) | `AUTH-01` (`FINAL_AUTHENTICATION_VERIFICATION.md`) |
| **Email OTP & Password Sign-In + Logout** | `/login` (`Email Link / OTP` or `Password` tabs) & sidebar `Sign Out` icon / `/settings` `Sign Out` | Sign into workspace using 6-digit email OTP (`Resend` SMTP) or email + password; end session globally | **IMPLEMENTED AND VERIFIED** | Existing Supabase account + email inbox (for OTP) | Enter email, request OTP (60s cooldown) or password, submit `Verify 6-Digit Code` | Valid OTP (`000000`) or password logs into `/overview`; replay returns `403 otp_expired`; bad password shows alert (`400`); Logout returns `204` | `AUTH-02`, `AUTH-03` |
| **Forgot Password, Scanner-Safe `/reset-password` & `/settings` Password Update** | `/login` -> Forgot password -> `/forgot-password`, `/reset-password`, `/settings#password-security` | Reset forgotten password safely even behind university link scanners (`@bvrit.ac.in`), or change password while logged in | **IMPLEMENTED AND VERIFIED** | Registered email inbox + Supabase `TokenHash`/`Token` template | Submit email on `/forgot-password`, open `/reset-password` + click **Verify Recovery Link & Continue** or enter 6-digit code, click **Save New Password** | Zero GET pre-consumption by email scanners; password updates & unlocks `/overview` cleanly | `AUTH-04` (`ad30a3c`->`f38b397`, `f5eba6d`->`031e78f`) |
| **Google, GitHub & LinkedIn OIDC OAuth Login** | `/login` & `/register` OAuth buttons (`Continue with Google` / `GitHub` / `LinkedIn`) | One-click PKCE OAuth login linking social identities cleanly to canonical user record | **IMPLEMENTED AND VERIFIED** | User consent on external Google/GitHub/LinkedIn page | Click provider button, complete consent, return via `/auth/callback` | Redirects `307 -> /overview`, links `providers: ["email","google","github","linkedin_oidc"]` on canonical ID | `AUTH-05`–`AUTH-07` |
| **Workspace Shell, Role Switcher, Spoken Language Switcher, Bell & Quick Voice Trigger** | Global `DashboardLayout` (Sidebar + Top Header + Bottom-Right Mic Button) | Navigate workspace modules, change active workspace role (verified roles only), switch 9 regional spoken languages, view notifications bell, open Voice Drawer | **IMPLEMENTED AND VERIFIED** | Authenticated Supabase session | Click sidebar items, click `Student`/`Company`/`Univ`, change language globe, click bell (`Mark all as read`), click floating mic button | Hydrates live profile/notifications from PostgreSQL; unverified `Company`/`Univ` click routes cleanly to `/role-selection` | `STU-01`, `STU-09`, `OPP-05` |
| **Student Overview Dashboard** | `/overview` (Sidebar: `Overview`) | Central KPI summary (`Verified CGPA`, `Active Opportunities`, `Tracked Applications`, `Passport Records`), top recommendations, quick Voice & Discovery buttons | **IMPLEMENTED AND VERIFIED** | Authenticated student session | Inspect cards, click `Apply` / `Drafted`, click `Voice Assistant` or `Discover Opportunities` | Shows live PostgreSQL counts (`200` opps, real app count, `0` mock arrays) | `STU-01` |
| **5-Step Collegiate Onboarding Wizard** | `/onboarding` | Initial profile & academic setup: Language (Step 1), Identity & Academics (Step 2), Skills & Interests (Step 3), Target Roles/Locations/Goals (Step 4), Contact & GitHub (Step 5) | **IMPLEMENTED AND VERIFIED** | Authenticated session | Complete Steps 1–5, click `Launch My Workspace` | Validates required Step 2 fields cleanly while accepting decimal CGPA (`"8.50"`); saves canonical profile (`PATCH /career-passport/canonical`) & opens `/overview` | `STU-02` (`a0a013a`, `8ce388d` -> `d24fb9e`) |
| **Canonical Career Passport** | `/career-passport` (Sidebar: `Career Passport` `Verified`) | Single source of truth for contact/links, academics, skills CSV, share link, projects/experience/certifications/coursework/achievements, and education history | **IMPLEMENTED AND VERIFIED** | Authenticated session (auto-provisions profile row on first use) | Toggle edit, click **Save Canonical Passport**, add records via `#passport-category` + **Save Record**, **Add Education**, click **Build ATS Resume**, copy share link | Persists across reloads, auto-updates completeness `%` (`35% -> 50%`), re-indexes 384-d embeddings cleanly | `STU-03` (`1c33198` -> `f3fe1c8`, `e997dae` -> `5a8e981`) |
| **ATS Resume Studio (Upload, Sync, Generate, Edit, Analyze, Tailor, Export PDF/DOCX, Versions, Delete)** | `/resume` (Sidebar: `ATS Resume Studio`) | Private resume lifecycle: upload `.pdf`/`.docx`/`.txt` (auto-syncs skills), generate from Passport, edit summary/skills, run ATS check, run NLI-verified tailoring, download binaries, delete drafts | **IMPLEMENTED AND VERIFIED** | Canonical Career Passport (`generate` auto-provisions if empty); real/test file <= `5 MB` | Click **Generate from Career Passport**, **Upload File**, **Save New Version**, **ATS Check**, select opportunity -> **Tailor to Opportunity**, **PDF**, **DOCX**, **Delete -> Confirm Delete** | Rejects `.exe` (`422`), stores files privately (`5 MB` bucket), syncs nested skills by default (`45 -> 60`), blocks hallucinated claims in NLI tailor (`50%`, `1` rejected claim), downloads valid `%PDF-1.3` & `.docx` (`PK`) binaries | `STU-04`–`STU-07` (`d24fb9e`, `9bcdbb2`, `b43d278`) |
| **Role Selection & Verification Requests** | `/role-selection` (from Sidebar `Company`/`Univ` button when unverified, or Settings) | View active verified role badge, review submitted role requests, and request elevated `Company Recruiter` or `University / College` access | **IMPLEMENTED AND VERIFIED** | Authenticated session + corporate non-free email or `.ac.in`/`.edu.in` email (or invite code) | View `Active Role: Student (verified)`, click `Company Recruiter` or `University / College`, fill details & click **Submit Verification & Unlock Portal** | Loads `/role-requests` (`200`); blocks unverified email domain auto-escalation (`pending` until admin/invite verification) | `STU-09` (`f3fe1c8`) |
| **Opportunities Catalog, Filters, Pagination, Semantic Search & Olostep Live Discovery** | `/opportunities` (Sidebar: `Opportunities` `Env A`) | Search & filter Env A / Env B / All opportunities by city/state/work mode/category, paginate `60->120->180`, run pgvector semantic discovery, trigger Olostep live ingestion & freshness check | **IMPLEMENTED AND VERIFIED** | Auth session (for protected endpoints & research/bookmark) | Toggle `Real-World (Env A)` / `Sandbox (Env B)` / `All` (or URL `?environment=simulation`), select filters, click **Semantic Match (pgvector)**, **Discover Fresh Real Roles (Olostep)**, **Verify Link Freshness**, **Load More Opportunities** | Loads unique cards (`0` dupes), distinct semantic rankings per query, ingests live Env A jobs (`9` new), checks live link health (`15`/`10`/`0`), `0` a11y/console warnings | `OPP-01`–`OPP-03` (`9bcdbb2`, `b43d278`) |
| **Opportunity Detail, Deterministic Eligibility, Bookmark, `.ics` & Draft / Agent Trigger** | `/opportunities/[id]` (clicking any card or `View Opportunity Details`) | Inspect JD, skills, source portal link, Env A vs Env B safety banner; evaluate eligibility; bookmark; download `.ics`; create draft; launch Sandbox or Env A prep agent | **IMPLEMENTED AND VERIFIED** | Authenticated session | Click **Save**, **Add to Calendar (.ics)**, **Evaluate My Eligibility**, **Create Application Draft**, **Run Sandbox Automation Agent** (Env B) or **Prepare Resume & Eligibility** (Env A) | Exact score + matched/gap skills; `.ics` downloads `200 text/calendar` even with `Deadline TBD`; Env B runs Playwright M01–M11; Env A stops safely before any auto-submit | `OPP-04`, `APP-02`, `APP-04` (`9bcdbb2`, `b43d278`) |
| **Notifications Center & Olostep Company Watchtower** | `/notifications` (Header Bell -> `Notifications` link) | View persisted notifications, mark all read, and create/pause/resume/delete automated Watchtower company career-page monitors | **IMPLEMENTED AND VERIFIED** | Authenticated session + valid public `https://` URL | Click **Mark All as Read**, enter Organization + optional URL + frequency -> **Add Monitor**, pause/play or delete monitor | Persists monitor CRUD (`201`/`200`/`204`), blocks internal SSRF URLs (`.local` -> `422`), triggers bell badge counts | `OPP-05` |
| **Indic Voice AI Copilot & Text Copilot Chat (`M13`)** | Bottom-right purple Mic button (`VoiceDrawer`) & `/voice-ai` (`Open Live Voice Copilot`) | Interactive career assistant in 9 Indian languages via text chat (`gemini-3-flash-preview` w/ `3` live DB tools) or bidirectional Voice WebSocket (`WS /voice/stream`) | **IMPLEMENTED — PARTIALLY VERIFIED** *(Text Copilot & WS ticket verified; live mic audio awaits human permission/speech)* | Auth session + Redis (`POST /voice/tickets`) + Browser Microphone access (for live speech) | Open Voice Drawer, pick language, type message or click quick prompt -> `Send` (`Text`), OR click **Start Microphone** (grant mic access, speak, use **Interrupt AI Playback**) | Text Copilot invokes live tools (`get_career_passport`, `search_opportunities`, `check_eligibility`) & saves transcript (`GET /conversations` `200`); `POST /voice/tickets` returns `200` (`ttlSeconds: 30`) | `VOI-01` (`PARTIAL`), `VOI-02` (`PASS`) (`FINAL_VOICE_AI_VERIFICATION.md`) |
| **Mock Interview AI Simulator (`M14`)** | `/interview` (Sidebar: `Mock Interview AI`) | Generate multi-question role-specific interviews via Gemini, submit structured answers, receive rubric scoring (`Score`, `Summary`, `Strengths`, `Next Improvements`, `Ideal Evaluation Rubric`) | **IMPLEMENTED AND VERIFIED** | Auth session | Enter target role -> **Start Interview Session**, type answer -> **Submit & Evaluate Answer**, cycle Q1–Q3 | Scores each answer (`98.33/100` avg verified), persists feedback & displays `Strengths` and `Next Improvements` bullets across reload | `VOI-03` (`e997dae` -> `5a8e981`) |
| **Application Command Center, M11 Gate & Browser Logs** | `/applications` (Sidebar: `Applications`) | Manage Env A manual applications, review **Human-in-the-Loop Gate** (`Prepared Form Packet Preview` + Playwright PNG), Approve/Reject/Execute sandbox submissions, view confirmation receipts & logs | **IMPLEMENTED AND VERIFIED** | Auth session | Filter (`All Applications`, `Submitted`, `Awaiting Approval`, `Drafting`), inspect M11 packet/PNG, click **Reject**, **Approve**, **Approve & Resume Agent**, **Prepare Sandbox Form**, **Execute Approved Submit**, or **Apply Externally (Manual)** | Env A shows external manual link (`0` auto-submit); M11 pause shows packet + pre-submit PNG; approved Env B executes Playwright & shows `NX-SBX-*` receipt + `Playwright Post-Submit Screenshot` (`517bfcea...`); older container-redeploy PNGs show graceful `404` notice (`DEF-BR-019`) | `APP-01`, `APP-02`, `APP-04` (`b43d278`, `a6b8b6a`) |
| **Environment B Fictional Sandbox Portals** | `/sandbox/companies` (Sidebar: `Sandbox Partners` `Env B`), `/sandbox/companies/[slug]`, `/sandbox/apply/[slug]` | Safe, allowlisted simulation target companies (**Kaveri Cloud Labs**, **Nalanda AI & FinOps Labs**, **Deccan Robotics & Edge Systems**) for direct manual testing or autonomous Playwright E2E demos | **IMPLEMENTED AND VERIFIED** | Auth session | Browse 3 partners, open `/sandbox/apply/[slug]`, verify prefilled `#cgpa` (`9.20`), pick resume or attach file, answer questionnaire, click **Submit Sandbox Application** | Creates real `submitted` (`sandbox_portal`) row in PostgreSQL with `NX-SBX-*` confirmation receipt & green confirmation banner | `APP-03` (`b43d278`, `a6b8b6a`) |
| **Agent Control Center (LangGraph Telemetry & Operator Console)** | `/agent-control-center` (Sidebar: `Agent Control Center` `Telemetry`) | Visualize 14-agent LangGraph topology (`Graph` / `Inventory`), inspect SSE live event stream, measured telemetry, dynamic workflows, per-agent Inspector (`Pause Agent`/`Resume`/Integrations), and command bar (`QUERY`/`EXECUTE`) | **IMPLEMENTED AND VERIFIED** | Auth session | Click **LAUNCH PIPELINE**, toggle **Graph**/**Inventory**, switch **Events**/**Telemetry**/**Workflows**, filter pills (`All`/`Gates`/`Errors`/`OK`), click node -> Pause/Resume/Inspect, type `'run <goal>'`/`'pause'`/`'resume'` or natural query -> **EXECUTE** | Unpinned `LAUNCH PIPELINE` runs Env B only (`Kaveri`); live latency (`10883 ms`), real session success % (`66.7%`), real NLI claim score (`0.0%`), `MiniLM`/`ATS PDF & DOCX` copy, amber `API ONLY (DEGRADED)` on `[M06]`, `0` a11y/console errors | `APP-04`, `APP-05` (`b43d278`) |
| **Market Intelligence & Analytics** | `/analytics` (Sidebar: `Market Analytics`) | Display live PostgreSQL aggregate counts (`200` opportunities, user tracked application count, top skills & top locations) | **IMPLEMENTED AND VERIFIED** | Auth session | Open `/analytics` | Renders real PostgreSQL analytics (`GET /analytics/overview` `200`); note: does not yet render `recentEventsCount` or interview sub-cards (`DEF-BR-022`) | `OBS-01` |
| **Account Settings, Password, Notification Quiet Hours, Opt-Outs & Unsubscribe** | `/settings` (Sidebar: `Settings` or landing top nav) & `/api/v1/preferences/unsubscribe` | Change password (`#password-security`), edit profile/academic mirrors, set notification cadence (`instant`/`daily`/`weekly`/`paused`), IST/UTC timezone, `Quiet Hours`, PostHog analytics opt-out, and email unsubscribe validation | **IMPLEMENTED AND VERIFIED** | Auth session (for `/settings`); HMAC email token (for login-free unsubscribe) | Edit fields / Quiet Hours / toggles -> **Save Changes**, or update password -> **Update Password**, or test `/preferences/unsubscribe?token=...` | Persists across hard reload (`PUT /users/me/preferences` `200`); invalid unsubscribe returns `400`, missing returns `422`; WhatsApp switches save flags but actual WhatsApp dispatch is deferred (`DEF-03`) | `STU-08`, `AUT-02` |
| **Company Recruiter Portal** (`/company/dashboard`, `/company/create`, `/company/candidates`, `/company/applicants`) | Sidebar when `userRole === 'company'` or direct URL | Create new opportunities (`Publish to Ecosystem`), filter candidate profiles, review/advance applicants | **IMPLEMENTED — PARTIALLY VERIFIED** *(Student `403` & UI guards verified across all `4` routes including `/company/create` in `a6b8b6a`; verified Company-role writes untested)* | Verified `company` role (`verifiedOrganizationId` set) | As Student: verify RBAC warning & disabled CTA (`Publish to Ecosystem`). As verified Company user: fill job form or advance applicants | Students strictly get `403` + role switch banner (`PRT-01`); verified Company write behavior follows tested unit/API contracts (`BUG-002` fixed in codebase) | `PRT-01` (`79bdd23` -> `a6b8b6a`) |
| **University Placement Cell Portal** (`/university/dashboard`, `/university/students`, `/university/verification`) | Sidebar when `userRole === 'university'` or direct URL | View institutional cohort overview, inspect student directory, click **Approve Credential** to attest student records (`Pending Verification` / `Verified`) | **IMPLEMENTED — PARTIALLY VERIFIED** *(Student `403` & UI guards verified across all `3` routes; verified University-role mutations untested)* | Verified `university` role (`verifiedUniversityName` set) | As Student: verify `403` + role banner. As verified University user: click **Approve Credential** | Students strictly get `403` + role banner (`PRT-02`); verified Officer attestation follows cohort-scoped API (`BUG-003` fixed in codebase) | `PRT-02` |
| **Slim API `/api/v1/ml/*` vs Railway `nexteras-worker`** | Backend `/api/v1/ml/health`, `/ml/extract-resume`, Railway Worker (`Dockerfile.worker`) | Keep API image lightweight (`torch`-free) while offloading heavy `all-MiniLM-L6-v2` embeddings and ML tasks to `nexteras-worker`; `ml/.venv` passes `25/25` ML tests | **IMPLEMENTED AND VERIFIED** | Authenticated JWT for `/api/v1/ml/health` (degrades gracefully) | Hit `/ml/health` or view Agent Control Center `Integrations` (`M06`) | Authed `/ml/health` returns `200 degraded_api_only`; `/extract-resume` returns clean CORS `503`; unauthed returns `401`; Worker `ACTIVE` on `a6b8b6a` | `OPP-06` (`5a8e981`, `task-1463`) |
| **n8n Cloud Automation (`WF-00a`–`WF-10`, 15 Workflows)** | External: `https://sanjusk.app.n8n.cloud` (`infra/n8n/workflows/*.json`) | Event-driven outbox webhooks (`HMAC-SHA256`), Resend emails (`WF-00b`), onboarding/passport/eligibility/resume/M11-alert/follow-up/deadline/digest/error automation | **IMPLEMENTED — PARTIALLY VERIFIED** *(Executions `#155`–`#179` passed live; Tab 12 `/signin` redirect awaits user login to re-verify `Workflows` tab & `BUG-013` cloud sync)* | Authenticated n8n Cloud session + `N8N_SERVICE_TOKEN` + `WEBHOOK_HMAC_SECRET` + Resend key | Trigger student actions (upload resume, hit M11, submit sandbox) & inspect n8n `Executions` | `84` prod runs (`#155`–`#179` `Success`, `101/1000` trial quota, `3` early failures `3.6%`); strictly zero M11 approval capability | `SYS-03`, `AUT-01` (`FINAL_LANGGRAPH_N8N_VERIFICATION.md`) |
| **DigiLocker / NAD Integration (`M07` Bridge)** | Mentioned on `/career-passport` footer note & LangGraph `M07` logs | External cryptographic academic credential fetch from Government DigiLocker / NAD | **PLANNED / FUTURE INTEGRATION** (`DEFERRED BY DESIGN`: `DEF-01`) | Future Setu/DigiLocker OAuth partnership | N/A (today uses internal `university_verifications`) | Internal institutional verification works today; external DigiLocker pull is planned post-hackathon | `DEF-01`, `13_FUTURE_INTEGRATIONS.md` |
| **Supervised GBDT Opportunity Ranker (`LightGBM`/`XGBoost`)** | `ml/src/ranking/supervised_pipeline.py` | Learned click/apply ranker above `500–1,000` labeled student sessions | **PLANNED / FUTURE INTEGRATION** (`DEFERRED BY DESIGN`: `DEF-02`) | `>= 500–1,000` real labeled student sessions | N/A (today `DeterministicOpportunityRanker` linear weights rank candidates) | Refuses synthetic click fabrication cleanly | `DEF-02` |
| **WhatsApp Business Cloud Alerts, Two-Way Google Calendar OAuth & Pretrained DeBERTa NLI in Live API** | `/settings` WhatsApp inputs (`DEF-03`), `WF-08` (`DEF-04`), `ENABLE_PRETRAINED_NLI=False` (`DEF-05`) | Urgent Meta WhatsApp templates, direct Google Calendar push, heavier `DeBERTa-v3-small` online inference | **DEFERRED BY DESIGN** (WhatsApp & Google OAuth also **PARTIALLY IMPLEMENTED** in UI/schema) | Meta WABA token/templates; Google OAuth app verification; extra worker RAM | Toggle WhatsApp consent in `/settings`; use `.ics` download today; lexical NLI runs live | `.ics` downloads & Resend email alerts work cleanly today; DeBERTa passes offline `ml/tests` (`8/9`) while live API uses fast lexical NLI | `DEF-03`, `DEF-04`, `DEF-05` |

---

## SECTION C — STEP-BY-STEP OPERATING INSTRUCTIONS

Follow these exact operating procedures to run every implemented feature in NexteRaS without guessing where controls live.

---

### Feature: Public Landing Page, 9-Language Switcher & 3D Architectural Maquette (`PUB-01`, `PUB-02`, `PUB-03`)

**1. Where to find it**
- URL: `https://nexteras.terrafluxapp.xyz/`
- Navigation bar controls: **Ecosystem**, **Students**, **Companies**, **Universities**, **Voice AI**, **Sign In** (or **Settings** when already logged in), **Select language** globe dropdown (`English` default), and **Launch NexteRaS**.
- Interactive 3D Campus Hero (`#ecosystem`): role selector pills (**Students**, **Companies**, **Universities**, **Opportunities**, **Reset Overview**).

**2. What I need before starting**
- Modern desktop or mobile browser (`WebGL` recommended for the 3D scene; fallback card renders if WebGL is disabled).
- No login is required to browse public pages.

**3. How to operate it**
1. Open `https://nexteras.terrafluxapp.xyz/`.
2. Wait `1–2` seconds for the hero headline and 3D Campus canvas to load smoothly.
3. Click each role perspective button around the hero HUD: **Companies**, **Students**, **Universities**, and **Opportunities**.
4. Click **Reset Overview** to return to the central view.
5. In the top-right header, click the language dropdown button (shows **English** with a globe icon) -> choose **Hindi (हिन्दी)** or **Telugu (తెలుగు)**.
6. Scroll down through chapters (`01` to `07` tracked in the top-left navbar indicator) until you reach the **Voice Intelligence** (`#voice-ai`) section.
7. Reload the page (`F5`) to verify persistence, then switch back to **English** before your demo starts if presenting in English.
8. On mobile width (`<= 768px`), tap the hamburger menu icon (`Toggle navigation menu`) to browse all `7` chapter jump links and the `9`-language 3x3 grid.

**4. Expected output**
- Clicking **Companies** highlights the sapphire campus sector and updates the HUD card; clicking **Students** highlights the cyan student sector; clicking **Reset Overview** returns the HUD to **`Central AI Intelligence Core`** showing **`9 Native Languages`**.
- Switching to **Hindi** translates the Voice AI preview card and persists across page reload.

**5. How to verify success**
- Verify the HUD text resets to **`9 Native Languages`** after clicking **Reset Overview**.
- After reloading in Hindi, verify the top-right dropdown still displays **Hindi** and `#voice-ai` sample prompts display Hindi text.
- Note: Any non-existent URL like `/test-missing` opens the custom branded NexteRaS `404` page with working links to `/`, `/opportunities`, and `/overview`.

**6. What happens internally**
- Selecting a language saves `nexteras_preferred_language` in `localStorage`, updates `<html lang="...">`, updates Zustand state (`useMockStore`), translates `#voice-ai` and `VoiceDrawer`, and—if you are signed in—sends `PATCH /api/v1/users/me` so your PostgreSQL profile remembers the language too. Protected header links use `prefetch={false}` so unauthenticated visitors never trigger console redirect warnings.

**7. Common problems**
- *Seeing two harmless third-party logs if DevTools Console is open:* Upstream `cdn.spline.design` emits 1 asset property log and `@react-three/fiber` logs a `THREE.Clock` deprecation warning. NexteRaS code emits zero errors.
- *Navbar still shows `Settings` instead of `Sign In`:* You already have an active browser session from an earlier login.

**8. Demonstration tip**
- Toggle from **English** to **Hindi** or **Telugu** while anchored on `#voice-ai` so judges visually see regional Indic adaptation before you even log in, then click **Reset Overview** on the 3D Campus HUD and click **Launch NexteRaS** to enter your live workspace.

---

### Feature: Authentication — Email OTP, Email + Password, Forgot/Reset Password & Social OAuth (`AUTH-01`–`AUTH-07`)

**1. Where to find it**
- Sign in: `https://nexteras.terrafluxapp.xyz/login` (or **Sign In** in top navbar).
- New registration UI: `https://nexteras.terrafluxapp.xyz/register`.
- Password recovery: click **Forgot password?** on `/login` -> `https://nexteras.terrafluxapp.xyz/forgot-password` -> `https://nexteras.terrafluxapp.xyz/reset-password`.
- Global sign out: bottom-left icon button (`Sign Out`) in sidebar or **Sign Out** card button on `/settings`.

**2. What I need before starting**
- For **Email OTP** or **Password Reset**: access to the real email inbox (`demo.student@example.com` was tested).
- For **OAuth**: an existing Google, GitHub, or LinkedIn account matching or linkable in Supabase Auth.
- *(Note: On `/register`, creating an extra test account in production DB was intentionally skipped during the audit; password `<8` chars validation is verified client-side.)*

**3. How to operate it**
- **A. Email 6-Digit OTP Sign-In (`/login`):**
  1. Open `/login` and ensure the **`Email Link / OTP`** tab is active.
  2. Type your registered address in **College or Organization Email**.
  3. Click submit to send OTP (a `60`-second cooldown timer appears cleanly).
  4. Check your Gmail/college inbox, copy the 6-digit code, type all 6 digits (note: the submit button stays disabled at 5 digits), and click **`Verify 6-Digit Code`**.
- **B. Email + Password Sign-In (`/login`):**
  1. Switch to the **`Password`** tab.
  2. Enter **College or Organization Email** and **Password**.
  3. Submit to enter `/overview`.
- **C. Google, GitHub or LinkedIn OAuth (`/login`):**
  1. Click **`Continue with Google`**, **`Continue with GitHub`**, or **`Continue with LinkedIn`**.
  2. Approve consent on the provider's official screen.
  3. Wait for `/auth/callback` (`307`) to redirect you into `/overview`.
- **D. Forgot & Reset Password (Scanner-Safe Flow):**
  1. On `/forgot-password`, enter **Registered College / Corporate Email** and click **`Send Recovery Instructions`**.
  2. Either click the recovery link in your email -> opens `/reset-password` -> click **`Verify Recovery Link & Continue`** (human button prevents institutional antivirus scanners from pre-consuming your link), **OR** copy the `6`-digit token shown in the email into the inline OTP box (`Verify 6-Digit Recovery Code`).
  3. Enter **New Password** (`>= 8` chars) and **Confirm New Password** -> click **`Save New Password`** -> click **`Open Workspace`** or **`Go to Sign In`**.

**4. Expected output**
- Authenticated redirect directly into `/overview` showing `Welcome, <your name>`.

**5. How to verify success**
- Refresh `/overview` (`F5`): you stay logged in without bouncing to `/login`.
- Logging out returns HTTP `204` and navigating directly to `/overview` while signed out redirects back to `/login?next=%2Foverview`.

**6. What happens internally**
- `@supabase/ssr` manages HttpOnly auth cookies via Next.js middleware (`getUser()`). Social login uses PKCE OAuth (`S256`) via `/auth/callback`. All FastAPI calls verify your Supabase JWT (`Bearer` header), and Google/GitHub/LinkedIn/Email identities map to one canonical user profile (`00000000...` in audited account). Supabase's Reset Password email template sends `{{ .TokenHash }}` + `{{ .Token }}` to `/reset-password` so link-prefetch scanners cannot burn the token on `GET`.

**7. Common problems**
- *Old recovery email shows `otp_expired`:* Do not click a stale/previously opened link; trigger a fresh email on `/forgot-password` and use the confirmation button or 6-digit recovery code.
- *Wrong password:* Shows a red error banner (`400 invalid_credentials`)—switch cleanly to **Email Link / OTP** or **Forgot password?**.

**8. Demonstration tip**
- Keep yourself logged in **before** stepping onto the demo stage! Show a quick mention of 6-digit OTP + PKCE Google/GitHub/LinkedIn + institutional scanner-safe reset rather than spending precious hackathon minutes typing live OTPs in front of judges.

---

### Feature: Onboarding Wizard & Canonical Career Passport (`STU-02`, `STU-03`)

**1. Where to find it**
- Onboarding wizard: `https://nexteras.terrafluxapp.xyz/onboarding` (also shown to new students).
- Career Passport: click **`Career Passport`** in the left sidebar (`https://nexteras.terrafluxapp.xyz/career-passport`).

**2. What I need before starting**
- Signed-in workspace session (`demo.student@example.com` works out of the box; missing `student_profiles` rows now auto-provision cleanly).

**3. How to operate it**
- **A. Onboarding Wizard (`/onboarding`):**
  1. **Step 1:** Choose one of the 9 languages -> click Next.
  2. **Step 2:** Fill **Full Name**, **College or University Name** (required), **Degree**, **Branch / Major**, **Graduation Year**, and **Current CGPA / Percentage** (decimals like `8.50` or `9.20` are accepted) -> click Next.
  3. **Step 3:** Add comma/pill technical skills (e.g., `Python`, `FastAPI`, `PostgreSQL`) & click **Add** -> Next.
  4. **Step 4:** Enter **Target Roles**, **Preferred Locations**, and **Career Goals** -> Next.
  5. **Step 5:** Add optional **Phone Number** and **GitHub / Portfolio Link** -> click **`Launch My Workspace`**.
- **B. Updating Career Passport & Adding Structured Items (`/career-passport`):**
  1. Click the Edit toggle button at the top right of the profile card -> edit **Headline / Bio**, **CGPA (0–10)**, or **Technical Skills** -> click **`Save Canonical Passport`**.
  2. To add a Project, Experience, Certification, Coursework, or Achievement: select category from `#passport-category` (**`Project`**, **`Work / Research Experience`**, **`Certification`**, **`Coursework`**, **`Achievement`**), enter Title & measurable Impact details -> click **`Save Record`**.
  3. To add past education: fill Institution, Degree, Field of Study, Start/End Years, Score -> click **`Add Education`**.
  4. Click the Share Link button (`Copy Share Link`) or **`Build ATS Resume`** shortcut.

**4. Expected output**
- Completeness percentage updates dynamically (e.g., `45%` -> `60%`), green toast `"Record added to Canonical Career Passport and synced with embeddings"` appears, and items remain visible after page reload.

**5. How to verify success**
- Hard-reload (`/career-passport` -> `F5`) and verify your newly added skill/project/education still displays with the updated completeness %.

**6. What happens internally**
- `PATCH /api/v1/career-passport/canonical` or `POST /api/v1/career-passport/items` ensures a `student_profiles` row exists (`StudentProfileRepository.ensure_for_user`), updates PostgreSQL canonical tables, triggers bounded non-blocking `384-d` student embedding sync, and marks Career Passport completeness immediately across `/overview`, `/resume`, and opportunity matching.

**7. Common problems**
- *Blank College Name in Onboarding Step 2:* Wizard blocks advancing with an inline prompt (`"Enter your college or university name..."`) until filled.

**8. Demonstration tip**
- Open `/career-passport` and point out `"Single Source of Truth"` + `"RLS + 384-d Embedding Synced"`: explain that changing your CGPA or adding one project here automatically propagates to eligibility checks, Resume generation, AI Copilot tools, and semantic job discovery—zero re-typing across pages.

---

### Feature: ATS Resume Studio — Upload, Sync, Generate, Edit, Analyze, NLI Tailor, Export & Delete (`STU-04`–`STU-07`)

**1. Where to find it**
- Click **`ATS Resume Studio`** in the left sidebar (`https://nexteras.terrafluxapp.xyz/resume`).

**2. What I need before starting**
- Either an existing Career Passport (to generate in 1 click) **or** a local `.pdf`, `.docx`, or `.txt` resume (`<= 5 MB`).

**3. How to operate it**
1. **Upload Real/Test Resume:** Click **`Upload File`** (or **`Upload PDF / DOCX`** if empty state) -> select a valid `.pdf` or `.docx` (`<= 5 MB`) -> wait `2–4s`.
2. **Generate from Passport:** Alternatively, click **`Generate from Career Passport`** to synthesize a fresh Master Resume directly from your Career Passport records.
3. **Edit & Version:** Modify **Resume Title**, **Professional Summary**, or **Technical Skills (comma separated)** -> click **`Save New Version`**.
4. **ATS Check:** Select a target job in the **Target Opportunity** dropdown -> click **`ATS Check`**.
5. **NLI-Verified Tailoring:** Enter optional focus in **Optional Tailoring Focus** (e.g., `Emphasize distributed FastAPI backend & pgvector optimization`) -> click **`Tailor to Opportunity`**.
6. **Binary Exports:** Click **`PDF`** or **`DOCX`** to download ready-to-submit documents.
7. **Delete Synthetic Test Resumes:** Click **`Delete`** -> click **`Confirm Delete`** (or **`Keep`** to cancel). Do not delete your own real uploaded resume (`my_resume.pdf`).

**4. Expected output**
- Uploaded files show `extractionStatus: valid`, extraction confidence (e.g. `0.819`), extracted text preview, and automatically merge parsed skills into `/career-passport` (`sync_to_profile=True` by default).
- **ATS Check** displays percentage breakdown (`80%` observed live); **Tailor to Opportunity** displays tailored summary/highlights **plus explicit count/list of any rejected unsupported claims** (`50%` / `1` rejected claim observed live) instead of fabricating achievements.
- **PDF** and **DOCX** initiate valid browser file downloads (`%PDF-1.3`, `.docx`).

**5. How to verify success**
- Navigate to `/career-passport` after uploading a new resume with new skills: confirm the extracted skills merged into your profile automatically.
- Open the downloaded `.pdf` / `.docx` locally to verify formatted layout and non-empty file size.

**6. What happens internally**
- Uploaded files undergo magic-byte validation (`422` for `.exe`/disguised executables), upload to Supabase's **private `resumes` Storage bucket** (`signedUrl` access only), parse via `pymupdf` / `python-docx` + skill taxonomy, and merge skills case-insensitively across both flat and nested extraction keys into `student_profiles`. Tailoring runs **`LexicalConsistencyFallbackBackend`** (`M09`) against Career Passport facts so unsupported numbers/claims are flagged and rejected. Binary PDFs use `fpdf2`/`ReportLab` and DOCX uses `python-docx`.

**7. Common problems**
- *Uploading `.exe` or invalid file type:* Rejected cleanly (`HTTP 422`).
- *Background refetch while typing:* Fixed in `d24fb9e` so local summary edits are no longer wiped mid-typing.

**8. Demonstration tip**
- **Show NLI anti-hallucination (`Tailor to Opportunity`) live!** Explain to judges: *"Most AI resume builders happily invent fake '+40% throughput' numbers. NexteRaS runs Natural Language Inference verification (`M09`) against our canonical Career Passport—you can literally see our system score grounding confidence and reject unsupported claims automatically."* Then click **`PDF`** to prove real binary generation.

---

### Feature: Opportunity Discovery, Filters, Semantic Match, Live Olostep Research, Eligibility & Watchtower (`OPP-01`–`OPP-05`)

**1. Where to find it**
- Catalog: Sidebar **`Opportunities`** (`https://nexteras.terrafluxapp.xyz/opportunities`).
- Role detail: click any opportunity card (`https://nexteras.terrafluxapp.xyz/opportunities/[id]`).
- Watchtower & notifications: Top-right Bell -> **`Notifications`** (`https://nexteras.terrafluxapp.xyz/notifications`).

**2. What I need before starting**
- Signed-in session cleanly configured with academic profile + skills in Career Passport (needed for meaningful eligibility/matching).

**3. How to operate it**
- **A. Browse, Filter & Paginate (`/opportunities`):**
  1. Toggle environment pills at the top: **`Real-World (Env A)`**, **`Sandbox (Env B)`**, or **`All`** (you can also deep-link via `/opportunities?environment=simulation`).
  2. Type keywords in **`Skills, role, or org (e.g. FastAPI, ML, Intern)...`** or filter via dropdowns (**City**, **State**, **Work Mode**, **Category**).
  3. Scroll to the bottom and click **`Load More Opportunities`** to load pages (`60 -> 120 -> 180+` deduplicated roles).
- **B. Hybrid Semantic Search (`/opportunities`):**
  1. Enter natural intent query (e.g., `distributed backend FastAPI Python`).
  2. Click **`Semantic Match (pgvector)`**.
- **C. Live Web Ingestion & Link Freshness (`/opportunities`):**
  1. Enter a fresh query (e.g., `AI Intern Hyderabad`) -> click **`Discover Fresh Real Roles (Olostep)`**.
  2. Click **`Verify Link Freshness`** to test HTTP status of live external postings.
- **D. Detail Evaluation, Save & Calendar (`/opportunities/[id]`):**
  1. Open any opportunity card.
  2. Click **`Evaluate My Eligibility`** in the right-hand card (`Live Eligibility Evaluation`).
  3. Click **`Save`** (toggles to **`Saved`**) or **`Add to Calendar (.ics)`** (works even when the posting says `Deadline TBD`).
  4. On **Env A**: click **`Create Application Draft`** or **`Prepare Resume & Eligibility`** (or inspect **`Apply on Official Portal`** — **never** auto-clicks final employer submit!).
  5. On **Env B Sandbox**: click **`Run Sandbox Automation Agent`** or **`Open Sandbox Form`**.
- **E. Company Watchtower (`/notifications`):**
  1. Under Watchtower, enter **Organization (e.g. Razorpay)**, optional public `https://` URL (**Careers URL**), choose frequency (**`daily`**, **`weekly`**, **`hourly`**), and click **`Add Monitor`**.
  2. Use Play/Pause or Delete icons to manage monitors; click **`Mark All as Read`** at top right for notification cleanup.

**4. Expected output**
- Semantic queries reorder matches cleanly; Olostep ingestion increments **`Olostep Intelligence Telemetry`** counters (`totalAccepted`) and appends real Env A roles; **`Evaluate My Eligibility`** shows **`Deterministic Match %`**, **`Matched:`** skills, **`Skill Gaps:`** missing skills, and exact rule pass/fail reasoning (e.g., why a `2029` batch profile got `32.5%` on an earlier graduating batch role).

**5. How to verify success**
- Confirm **`Load More Opportunities`** loads more cards with zero duplicate titles/IDs.
- Open downloaded `.ics` file in Notepad/Calendar to confirm RFC 5545 `BEGIN:VCALENDAR` / `VEVENT` output.
- Verify Watchtower monitor appears cleanly after page reload (`F5`).

**6. What happens internally**
- Semantic search calls `POST /api/v1/opportunities/discover`, comparing 384-d vectors in Supabase `pgvector` HNSW indexes. Live web discovery calls **Olostep** (plus **Crustdata** org enrichment), sanitizes HTML/SSRF vectors, and stores verified Env A opportunities. Eligibility runs pure deterministic rule checks (`M06`) with zero LLM guessing. Watchtower blocks private/internal hostnames (`.local`, loopback -> HTTP `422`) against SSRF.

**7. Common problems**
- *Watchtower returns error on `http://127.0.0.1` or `.local` URL:* Expected SSRF security guard (`HTTP 422`). Always use public `https://` company career pages.
- *Env A detail page refuses Playwright auto-submit:* Intentional P0 safety rule—see Section G.

**8. Demonstration tip**
- Open an Env A opportunity (like RingTrunk `19bdda09...`), click **`Evaluate My Eligibility`**, and point out the amber **`ENVIRONMENT A — REAL-WORLD VERIFIED INTELLIGENCE`** notice: show judges that eligibility is deterministic and external job portals stay human-safe, then click **`Add to Calendar (.ics)`** before switching to **`Sandbox (Env B)`** to run full autonomous automation!

---

### Feature: Indic Voice AI Copilot & Text Copilot Chat (`VoiceDrawer`, `/voice-ai`) (`VOI-01`, `VOI-02`)

**1. Where to find it**
- Quick trigger on **every workspace page**: floating violet/cyan microphone circle at the **bottom-right corner** (`Open Voice AI Copilot`).
- Dedicated page: `https://nexteras.terrafluxapp.xyz/voice-ai` -> click **`Open Live Voice Copilot`** (or overview header button **`Voice Assistant`**).

**2. What I need before starting**
- Signed-in workspace session.
- **For Text Copilot (`VOI-02`):** Working internet connection only (fully verified).
- **For Live Audio Voice (`VOI-01`):** Working microphone + granting Chrome microphone permission when prompted (note: live mic audio was paused awaiting user mic permission in the audit).

**3. How to operate it**
- **A. Spoken Language Selection (`9` Indic Languages):**
  1. Click the bottom-right Mic button to slide open the right-hand Voice Copilot Drawer.
  2. Pick any of the `9` language pills under **Spoken Language** (`English`, `Hindi`, `Telugu`, `Tamil`, `Kannada`, `Malayalam`, `Bengali`, `Marathi`, `Gujarati`).
- **B. Text AI Copilot (Reliable Tool-Grounded Mode — `VOI-02`):**
  1. Type a question in `#voice-drawer-text-input` (for example: `Which backend Python and FastAPI skills should I prioritize for my resume?`), **OR** click the suggested localized quick-prompt card at the bottom of the drawer.
  2. Click the purple **Send** icon button (or press `Enter`).
  3. Wait `2–5s` for **NexteRaS Intelligence** to run tool calls and reply.
- **C. Live Bidirectional Voice Audio (`VOI-01` — Interactive Mic):**
  1. Click the large circular **Start Microphone** button in the center of the drawer.
  2. Allow Chrome's **"Use your microphone"** permission popup when prompted.
  3. Speak naturally in your selected language; click **`Interrupt AI Playback`** if you want to barge in mid-reply, or click **`Stop Microphone`** when finished.

**4. Expected output**
- Text Copilot displays a markdown-formatted answer grounded in your real Career Passport and opportunity database (with clickable links).
- Live mic displays real-time `Student (<Language>)` transcript and `NexteRaS Intelligence` streaming transcript/audio (if upstream Gemini Live disconnects, the drawer automatically switches cleanly to Text fallback).

**5. How to verify success**
- Reload `/voice-ai` (`F5`): verify your conversation appears persisted under **`Recent AI Copilot Conversations`** (`GET /api/v1/conversations` `200`).
- Look at `Agent Control Center` -> `Events` if you ask the Copilot to prepare a sandbox application (`prepare_application` logs `M13`).

**6. What happens internally**
- **Text path (`POST /api/v1/ai/chat`):** Calls Gemini (`gemini-3-flash-preview` + fallback chain) via `ConversationService`, executes up to `3` live backend tool calls (`get_career_passport`, `search_opportunities`, `check_eligibility`, etc.) against PostgreSQL, and saves the last 8+ conversation messages.
- **Live Voice path:** Requests a single-use `30`-second ticket via `POST /api/v1/voice/tickets` (`200`), stores it in Redis (`GETDEL` on connect so your JWT never sits in a WebSocket URL), and streams `16 kHz` PCM audio over `WS /api/v1/voice/stream` to `gemini-2.5-flash-native-audio-preview-12-2025`.

**7. Common problems**
- *Chrome blocks microphone or mic unavailable:* An amber banner appears (`Microphone unavailable; use text input below.`) — continue immediately with the typed input box (`POST /api/v1/ai/chat`), which works reliably without hardware mic permissions.

**8. Demonstration tip**
- Switch the drawer to **Hindi (`HI`)** to show `"इंडिक वॉइस कोपायलट"`, then send a live **Text Copilot** question (`VOI-02`) asking which skills you should add for Backend/FastAPI internships—judges watch Gemini execute real PostgreSQL tool calls and respond intelligently instead of giving generic boilerplate advice. *(Only click `Start Microphone` live on stage if you already verified mic permissions on that exact venue laptop before the pitch!)*

---

### Feature: Mock Interview AI Simulator (`/interview`) (`VOI-03`)

**1. Where to find it**
- Sidebar: **`Mock Interview AI`** (`https://nexteras.terrafluxapp.xyz/interview`).

**2. What I need before starting**
- Signed-in session; optionally a target job role title (e.g., `Python FastAPI Intern`).

**3. How to operate it**
1. Enter your target role under **Target Internship / Job Role** (`e.g. Python FastAPI Intern`).
2. Click **`Start Interview Session`** (`POST /api/v1/interview/sessions` -> `201`).
3. Read **Technical Prompt** (Question 1).
4. Type a clear, structured answer into **Interview answer** (`Type your structured answer in your preferred language or English...`).
5. Click **`Submit & Evaluate Answer`**.
6. Wait `2–5s` for scoring, then repeat for Questions 2 and 3.
7. Expand **`Evaluation Feedback`**, **`Strengths`**, **`Next Improvements`**, and **`Ideal Evaluation Rubric`**.

**4. Expected output**
- Aggregate numeric score (`0–100`, e.g. `98.33/100`), concise textual **Summary**, bulleted **`Strengths`**, bulleted **`Next Improvements`**, and the **Ideal Evaluation Rubric**.

**5. How to verify success**
- Hard-reload `/interview` (`F5`): your completed session remains persisted in session history with full Q1–Q3 `Score`, `Summary`, `Strengths`, and `Next Improvements` bullets (`0` console errors).

**6. What happens internally**
- `M14` (`services/interview.py`) calls Gemini to generate 3 domain-targeted questions and evaluate each submitted turn against an explicit grading rubric (falling back safely to deterministic scoring if JSON parsing ever fails). Everything saves in `public.interview_sessions`. Approval of an application in M11 can also auto-spawn a starter `M14` interview session for that role.

**7. Common problems**
- *Short one-word answers get low scores:* Type 3–4 concrete technical sentences citing architecture choices, failure handling, or complexity to see rich `Strengths` & `Next Improvements` bullets.

**8. Demonstration tip**
- Open an already-scored completed session (or answer Question 1 live) to show **`Evaluation Feedback`** side by side with **`Strengths`** and **`Next Improvements`**—pointing out how M11 approvals automatically prepare interview readiness too.

---

### Feature: Environment B Fictional Sandbox Portals (`/sandbox/companies`, `/sandbox/apply/[slug]`) (`APP-03`)

**1. Where to find it**
- Sidebar: **`Sandbox Partners Env B`** (`https://nexteras.terrafluxapp.xyz/sandbox/companies`).
- Partner pages & direct application forms:
  - **Deccan Robotics & Edge Systems:** `/sandbox/apply/deccan-fullstack-intern`
  - **Kaveri Cloud Labs:** `/sandbox/apply/kaveri-cloud-backend-intern`
  - **Nalanda AI & FinOps Labs:** `/sandbox/apply/nalanda-applied-ml-intern`

**2. What I need before starting**
- Signed-in session and a saved Master/uploaded resume (or local PDF/DOCX).

**3. How to operate it (Manual Portal Test)**
1. Open `/sandbox/companies` to view all 3 fictional **Environment B** partners.
2. Click into a partner (e.g., **Deccan Robotics**) and open **`/sandbox/apply/deccan-fullstack-intern`**.
3. Check the prefilled fields: **Full Name**, **Email**, **College**, **Degree**, and **CGPA** (automatically prefilled from your Canonical Career Passport, e.g., `9.20`).
4. Under **Resume Attachment (Generated or Local File)**, choose your saved resume in **Select Saved NexteRaS Resume** (`#resume_id`) or attach a local PDF/DOCX.
5. Fill **Employer Screening Questionnaire** (**Why interested / cover note**, **GitHub / Portfolio Link**, and check relocation checkbox `#relocation_ok`).
6. Notice the green safety badge: **`Protected Sandbox Route (No External Network Requests)`**.
7. Click **`Submit Sandbox Application`**.

**4. Expected output**
- Instant confirmation screen displaying **`Application Confirmed (Sandbox Simulation)`** and a unique confirmation receipt formatted **`NX-SBX-XXXXXXXX`** (e.g., `NX-SBX-2E1A39BE`, `NX-SBX-2B2BB338`, `NX-SBX-9755FC7C`), plus **`View in Applications`** and **`Explore Other Sandbox Partners`** buttons.

**5. How to verify success**
- Click **`View in Applications`** (`/applications`) -> filter by **`Submitted`**: the role card displays status **`submitted`**, **`Method: sandbox_portal`**, and **`Receipt: NX-SBX-...`**.

**6. What happens internally**
- `POST /api/v1/sandbox/submissions` (`200 OK`) strictly checks that the target slug/opportunity has `opportunity_environment = 'simulation'` and `is_simulated = TRUE`, generates a deterministic/random `NX-SBX-*` confirmation code, saves the application in `public.applications`, and writes telemetry events (no third-party employer traffic is ever touched).

**7. Common problems**
- *Navigating to `/opportunities?environment=simulation` works directly too:* Shows the exact `3` Sandbox roles (`Showing 3 matches`).

**8. Demonstration tip**
- Contrast this page visually with an Environment A job card: explain to judges that Environment B exists specifically so NexteRaS can verify end-to-end Playwright browser automation **responsibly**, with zero employer portal abuse.

---

### Feature: Application Command Center, M11 Gate & Browser Execution Logs (`/applications`) (`APP-01`, `APP-02`, `APP-04`)

**1. Where to find it**
- Sidebar: **`Applications`** (`https://nexteras.terrafluxapp.xyz/applications`).

**2. What I need before starting**
- Either an application draft created from `/opportunities/[id]` or an autonomous agent run started from `/opportunities/[id]` (Env B) or `/agent-control-center` (**LAUNCH PIPELINE**).

**3. How to operate it**
1. Use top filter tabs: **`All Applications`**, **`Submitted`**, **`Awaiting Approval`**, and **`Drafting`**.
2. **When an Env A Real Application Draft exists:** Look for **`Apply Externally (Manual)`** -> clicking it opens the verified official employer URL so you apply manually in a new browser tab. *(You will NEVER see an autonomous submit button on an Env A card.)*
3. **When an M11 Human-in-the-Loop Gate approval is waiting (`Pending Human Approvals` / `Human-in-the-Loop Gate`):**
   - Inspect the opportunity title, action type (`submit_application`), and target portal URL.
   - Review **`Prepared Form Packet Preview`** (shows prefilled `full_name`, `email`, `college`, `degree`, `cgpa`, `why_interested`, resume attachment).
   - Inspect **`Playwright Pre-Submit Screenshot`** (1280x1133 PNG showing the actual filled sandbox browser form halted *before* clicking submit!).
   - Choose one of **3 explicit student actions**:
     - **`Reject`** — cancels submission cleanly.
     - **`Approve`** — approves submission without immediately running Playwright; marks card `approved` so **`Execute Approved Submit`** appears.
     - **`Approve & Resume Agent`** — atomically approves M11 **and** resumes LangGraph `M12` to run headless Playwright submission + `M14` interview creation immediately!
4. **If an application is in `approved` state:** Click **`Execute Approved Submit`** (`POST /api/v1/applications/{id}/execute-approved`) to run Playwright submission now.
5. **If an Env B Sandbox draft is still in `drafting`:** Click **`Prepare Sandbox Form`** (`POST .../prepare-automation`) to launch headless Playwright form filling & create an M11 approval request.
6. Scroll down to **`Browser Execution Logs`** to view execution timestamps and thumbnails.

**4. Expected output**
- After clicking **`Approve & Resume Agent`** (e.g., tested on Nalanda Sandbox `33623f61...`): `Pending Human Approvals` clears, application transitions to **`submitted`** (`Method: sandbox_portal`) with **`Receipt: NX-SBX-2B2BB338`**, and **`Browser Execution Logs`** shows **`Playwright Post-Submit Screenshot`** (`1280x720` green confirmation page PNG).
- If **`Execute Approved Submit`** runs after a dry-run M11 (e.g., tested on Kaveri `9ca3a523...`): `_build_candidate_field_map` automatically supplements empty required fields and finishes with **`NX-SBX-9755FC7C`** + **`Playwright Post-Submit Screenshot`**.

**5. How to verify success**
- Hard-reload `/applications` (`F5`): confirm **`Submitted`** count increments, **`Receipt: NX-SBX-...`** badge stays visible, and **`Awaiting Approval`** resets to `0`.

**6. What happens internally**
- `ApplicationRecord` hydrates title, organization, environment, URL, and `latestApprovalId` directly from PostgreSQL (solving past `limit=50` lookup drops). `POST /api/v1/agents/approvals/{id}/decision` runs an atomic `WHERE status = 'pending' RETURNING *` database update and wakes the frozen LangGraph thread (`PostgresSaver`). `nexteras-api` spawns headless Chromium (`--no-sandbox`) to fill `/sandbox/apply/[slug]`, capture PNGs, and record `BrowserExecutionLog`.

**7. Common problems**
- *Older pre-deploy screenshots show `"Screenshot PNG file is no longer present on disk."`:* Expected graceful `404` fallback (`DEF-BR-019`) when Railway container restarted/redeployed since an earlier run; new runs capture live `200 image/png` screenshots (`517bfcea...`).
- *Re-running dry-run M11 on an already-`submitted` application (`Kaveri`):* `/applications` keeps the card status as `submitted` and suppresses duplicate `Execute Approved Submit` button rendering (`DEF-BR-020`). Use a fresh or non-submitted Sandbox role for live end-to-end clicking!

**8. Demonstration tip**
- **This is your showstopper safety slide!** Trigger **`Run Sandbox Automation Agent`** on **Nalanda** (`/opportunities/a0000000-0000-0000-0000-000000000102`), wait ~13s, switch to **`Applications`**, scroll slowly over **`Prepared Form Packet Preview`** and the **`Playwright Pre-Submit Screenshot`** halted *before* submitting, tell the judges *"The agent stops right here and waits for human consent—n8n cannot approve it, and real employers are physically blocked with 403"*, then click **`Approve & Resume Agent`** to reveal **`NX-SBX-2B2BB338`** and the **`Playwright Post-Submit Screenshot`**!

---

### Feature: Agent Control Center (`/agent-control-center`) (`APP-04`, `APP-05`)

**1. Where to find it**
- Sidebar: **`Agent Control Center Telemetry`** (`https://nexteras.terrafluxapp.xyz/agent-control-center`).

**2. What I need before starting**
- Signed-in session; optionally an Env B opportunity or your canonical Career Passport ready.

**3. How to operate it**
1. **Top Header Controls:**
   - Toggle speed pills (`high`, `med`, `low`, `paused`) or **`STREAMING ACTIVE`** / **`STREAM PAUSED`**.
   - Filter status chips: **`TOTAL AGENTS`**, **`ACTIVE`**, **`BUSY`**, **`IDLE`**, **`APPROVALS`**, **`FAILED`**, or type into **`#agent-search-input`** (`Search agent or tool...`).
   - Click **`LAUNCH PIPELINE`** (blue play button) to run an unpinned autonomous `full_pipeline` workflow (safely discovers **Env B Sandbox** targets only!).
2. **Left Panel (`Events` / `Telemetry` / `Workflows`):**
   - **Events:** Filter live SSE events by **`All`**, **`Gates`**, **`OK`**, **`Errors`**.
   - **Telemetry:** Inspect real **`EVENT VELOCITY`** (`ev/min`), real measured **`SYSTEM LATENCY`** (ms), **`Live Session Success`**, and live **`NLI Fact Grounding Score`**.
   - **Workflows:** View dynamic workflow status (`COMPLETED`, `STANDBY`, `ACTIVE`, `PENDING`).
3. **Center Panel (`Graph` / `Inventory`):**
   - View interactive multi-agent dependency graph across `M01`–`M14`, click any node to inspect, or switch to **`Inventory`** tabular list.
4. **Right Panel (`Agent Inspector` / `Integrations`):**
   - Click **`Pause Agent`** or **`Resume`** (`OPERATIONAL CONTROLS`), inspect live **`RUNS`**, **`SUCCESS`**, **`LATENCY`** (`—` on `0`-run agents), and check **`Integrations`** (`[M06]` displays honest amber **`API ONLY (DEGRADED)`** when hitting slim API without GPU/torch).
5. **Bottom Command Bar (`QUERY` / `EXECUTE`):**
   - Click quick chips (**`Run ML Internship Pipeline`**, **`Filter Failed Agents`**, **`Inspect Approval Gate`**, **`Pause Session`**, **`Reset Network View`**) **OR** type into `#agent-command-input`:
     - `run <goal>` -> launches LangGraph `full_pipeline` (`Env B`)
     - `discover <topic>` -> launches LangGraph `discovery`
     - `pause` / `resume` -> pauses or resumes active session (`POST /command`)
     - Any natural-language question -> asks `M01` Supervisor + Gemini about the active session state!
   - Click **`EXECUTE`**.

**4. Expected output**
- Header updates **`DB: postgres • SSE`**, left event stream fills with step-by-step `M01`–`M11` events (`task_started`, `guardrail_triggered`, `approval_requested`), and clicking `LAUNCH PIPELINE` settles at `awaiting_human_approval` against an Environment B Sandbox company (e.g., `Kaveri Cloud Labs`).

**5. How to verify success**
- Notice the green banner above the command bar (`LangGraph (postgres) ran to 'awaiting_human_approval'...`) and check `/applications` (`Pending Human Approvals`) to confirm the created `ApprovalRequest`.

**6. What happens internally**
- Frontend connects to `GET /api/v1/agents/sessions/{id}/stream` (Server-Sent Events) and merges real PostgreSQL `agent_events` + `agent_sessions` snapshots via `AgentLiveBridge`.

**7. Common problems**
- *`0`-run agents show `—` for Success/Latency:* Intentional behavior (`8e057ec` fix removed fake hardcoded `100%` / `64ms` placeholders).

**8. Demonstration tip**
- Show the **Center `Graph`**, click node **`M09`** or **`M11`** to highlight grounded verification and the human gate in **`Agent Inspector`**, show **`Telemetry`** live latency & NLI metrics, then run a natural-language **`QUERY`** like *"Why is the active session waiting?"* to demonstrate live `M01` operator observability!

---

### Feature: Market Analytics, Account Settings, Quiet Hours, Unsubscribe & Role Portals (`/analytics`, `/settings`, `/role-selection`, `/company/*`, `/university/*`)

**1. Where to find it**
- Analytics: Sidebar **`Market Analytics`** (`/analytics`).
- Settings: Sidebar **`Settings`** (`/settings`).
- Role Selection: `/role-selection` (via clicking unverified `Company` / `Univ` in sidebar or Role card).
- Company Portal: `/company/dashboard`, `/company/create`, `/company/candidates`, `/company/applicants`.
- University Portal: `/university/dashboard`, `/university/students`, `/university/verification`.

**2. What I need before starting**
- Any signed-in user can use `/analytics`, `/settings`, `/role-selection`.
- Company/University portals **require verified accounts** (`verifiedOrganizationId` / `verifiedUniversityName`).

**3. How to operate it**
- **A. Market Analytics (`/analytics`):** Open to inspect real PostgreSQL numbers (`200 Verified in PostgreSQL`, tracked application count, **`Opportunities by Location`**, and **`Top In-Demand Skills in Index`**).
- **B. Settings & Preferences (`/settings`):**
  1. **Change Password (`Update Password`):** Enter **New Password** & **Confirm New Password** -> click **`Update Password`**.
  2. **Notification Cadence & Quiet Hours:** Choose alert cadence (`Instant High-Match Alerts`, `Daily Consolidated Digest`, `Weekly Summary`, `Paused`), choose timezone (`Asia/Kolkata (IST)`, `UTC`, etc.), adjust **Quiet Hours** start/end (`22` to `7` default), toggle **`Email Career Digest`**, **`Calendar Reminders (.ics)`**, **`Pause All Automation Notifications`**, or **`Anonymous Product Analytics (PostHog)`**, then click **`Save Changes`**.
  3. **Verify Unsubscribe Endpoint (Optional Technical Check):** Visiting `https://api.nexteras.terrafluxapp.xyz/api/v1/preferences/unsubscribe?token=invalid_test_token` returns structured `400` JSON (`0` `500` crash).
- **C. Request Company or University Role (`/role-selection`):**
  1. Confirm badge shows **`Active Role: Student (verified)`** and check **`Submitted Role Verification Requests`**.
  2. Click **`Company Recruiter`** or **`University / College`**, provide company/institution details + non-free / `.ac.in`/`.edu.in` email (plus optional Invite Code) -> click **`Submit Verification & Unlock Portal`**.
- **D. Restricted Portals (`/company/*`, `/university/*`) — Role Guard Demo:**
  1. Visit `/company/create` or `/university/dashboard` as a Student.
  2. Observe the amber RBAC banner (**`"Recruiter portal endpoints require your workspace role to be set to Company."`**), **`Switch Workspace Role`** button, and disabled **`Publish to Ecosystem`** button (plus HTTP `403` protection on backend APIs).

**4. Expected output**
- `/settings` saves changes (`PUT /api/v1/users/me/preferences` `200`) and persists across hard reload.
- Restricted portals gracefully block unauthorized students (`403` RFC 7807 + disabled UI controls).

**5. How to verify success**
- Reload `/settings` (`F5`) after changing `Quiet Hours End` from `7` to `8` (remember to change it back to `7`!) — verify the stored number persists in the UI.

**6. What happens internally**
- Settings updates `public.user_preferences` enforced during every n8n outbox dispatch (`WF-00a`/`WF-00b`). Attempting Company/University routes without `verified_organization_id` or `verified_university_name` triggers `_require_verified_company_org` / `_require_verified_university` (`403 Forbidden`).

**7. Common problems**
- *WhatsApp switches on `/settings`:* Saving toggles stores preference flags, while live WhatsApp delivery is **`DEFERRED BY DESIGN`** (`DEF-03`) until Meta WABA templates are provisioned.
- *Unverified Company/University write tests (`PRT-01`/`PRT-02`):* Students cannot post jobs or verify credentials (`403` guard works as designed; verified non-student demo accounts are needed to test positive write forms live).

**8. Demonstration tip**
- Open `/company/create` quickly during Q&A if a judge asks about multi-tenant RBAC: point to the amber Company-role guard banner and disabled **`Publish to Ecosystem`** CTA (`a6b8b6a`), proving security isn't just backend middleware—even UI surfaces fail closed cleanly!

---

## SECTION D — COMPLETE END-TO-END STUDENT JOURNEY WALKTHROUGH

Use this exact **17-step continuous sequence** when personally exploring NexteRaS from scratch as a real student:

1. **Open NexteRaS Landing (`/`):** Visit `https://nexteras.terrafluxapp.xyz/`. Switch the top-right globe dropdown from **English** -> **Hindi** -> **English** and click **Students** -> **Reset Overview** on the 3D Ecosystem Maquette.
2. **Sign In (`/login`):** Click **Sign In** (or **Launch NexteRaS** if not already signed in). Choose **Continue with Google** (or **Email Link / OTP** with `demo.student@example.com` + your 6-digit Gmail OTP) and land on **`/overview`**.
3. **Inspect Overview (`/overview`):** Confirm your name (`Welcome, sanjay`), `Verified CGPA` (`9.20`), `Active Opportunities` (`200`), and `Tracked Applications`.
4. **Verify Onboarding Data (`/onboarding`, optional review):** Visit `/onboarding`, ensure **Step 1 (`English`)** and **Step 2 (`College Name`, decimal CGPA)** advance cleanly, and return via **`Launch My Workspace`** (or keep your existing verified data intact without overwriting real fields unless intended).
5. **Configure Career Passport (`/career-passport`):** Open **Career Passport** in the sidebar. Confirm your CGPA, College, and links; try adding one clearly labeled temporary item (`#passport-category = Project`, title `[DEMO] Distributed Cache`), click **`Save Record`**, reload to verify completeness %, then delete the temporary demo item if keeping your real profile clean.
6. **Upload & Verify Resume (`/resume`):** Open **ATS Resume Studio**. Verify your uploaded `my_resume.pdf` (`28422 B`, `17` extracted skills) or upload a test `.pdf`/`.docx`/`.txt` -> watch extracted skills sync to your profile automatically.
7. **Analyze, NLI Tailor & Export (`/resume`):** Click **`Generate from Career Passport`** (or pick an active resume), pick a target opportunity in the dropdown, click **`ATS Check`** to review score & keyword gaps, type a tailoring focus -> click **`Tailor to Opportunity`** to view **NLI-Verified Tailored Highlights** (and see any unsupported claims rejected), then click **`PDF`** and **`DOCX`** to verify instant file downloads. Delete only synthetic test versions (`Delete -> Confirm Delete`).
8. **Discover Opportunities (`/opportunities`):** Click **Opportunities Env A**. Type `FastAPI Python` and click **`Semantic Match (pgvector)`** to view semantic ordering. Click **`Discover Fresh Real Roles (Olostep)`** (`AI Intern Hyderabad`) or **`Verify Link Freshness`** to watch live real-world ingestion.
9. **Inspect Environment A Role & Eligibility (`/opportunities/[id]`):** Click a real Env A role (e.g., `Agentic AI Intern at RingTrunk`). Read the amber **Environment A** notice, click **`Evaluate My Eligibility`** to see exact deterministic score + **Matched**/**Skill Gaps**, click **`Save`**, and click **`Add to Calendar (.ics)`**. Click **`Create Application Draft`** (never click final submit on an external employer page).
10. **Practice Mock Interview AI (`/interview`):** Click **Mock Interview AI** in the sidebar, enter `Backend FastAPI Intern`, click **`Start Interview Session`**, answer Question 1 in **`Interview answer`**, and click **`Submit & Evaluate Answer`** to inspect your numeric score, **`Strengths`**, and **`Next Improvements`**.
11. **Consult Voice & Text Copilot (`VoiceDrawer` / `/voice-ai`):** Click the floating violet/cyan Mic button at bottom right. Pick **Hindi (`HI`)** or **English (`EN`)**, ask in the text box: *"Search remote FastAPI internships I qualify for and summarize next steps"* -> watch Gemini call real backend tools (`get_career_passport`, `search_opportunities`, `check_eligibility`) and reply cleanly. *(Click **Start Microphone** only if you allow browser mic access.)*
12. **Enter Environment B Sandbox (`/sandbox/companies`):** Click **Sandbox Partners Env B** -> click **Nalanda AI & FinOps Labs** (`/opportunities/a0000000-0000-0000-0000-000000000102`) -> click **`Run Sandbox Automation Agent`**. Wait ~13 seconds until it settles at **`awaiting_human_approval`**.
13. **Inspect Live LangGraph Telemetry (`/agent-control-center`):** Open **Agent Control Center**. Check **`Events`**, **`Telemetry`** (real velocity/latency/NLI score), **`Graph`** nodes `M01`–`M11`, and ask a **`QUERY`** question in the bottom bar (`Why is M11 waiting for approval?` -> **`EXECUTE`**).
14. **Approve at M11 Gate (`/applications`):** Open **Applications**. Inspect the pending Nalanda approval's **`Prepared Form Packet Preview`** and **`Playwright Pre-Submit Screenshot`**, then click **`Approve & Resume Agent`**. Watch status become **`submitted`**, receipt **`NX-SBX-...`** appear, and **`Browser Execution Logs`** capture **`Playwright Post-Submit Screenshot`**.
15. **Verify Cross-System Tracking (`/analytics` & Notifications):** Open **Market Analytics** to see `applicationsByStatus` count increment in PostgreSQL; click the top-right **Bell** icon and navigate to **`Notifications`** (`/notifications`), add a test company monitor (`https://razorpay.com/jobs`), verify it persists after reload, then remove it if temporary.
16. **Inspect Notification Controls (`/settings`):** Open **Settings**, inspect **Notification Cadence**, **Quiet Hours** (`22:00`–`07:00 IST`), and **`Account Security & Password`**.
17. **Verify Role Boundaries (`/role-selection` & `/company/create`):** Open `/role-selection` (`Active Role: Student (verified)`) and briefly visit `/company/create` to confirm students are safely fenced out of recruiter write tools (`403` + disabled CTA).

Every step connects through **one canonical PostgreSQL user ID** (`public.profiles` -> `public.student_profiles` -> `public.resumes` -> `public.applications` -> `public.agent_sessions`), turning discovery into preparation, preparation into human-approved execution, and execution into interview readiness & telemetry!

---

## SECTION E — AI, ML, LANGGRAPH & VOICE AI OPERATING GUIDE

For hackathon transparency, **do not lump all AI together**. NexteRaS cleanly separates every AI/ML subsystem into four operational behaviors:

### E.1 Component-by-Component Responsibility & Operating Mode

| Subsystem / Model | Real Implementation (`Exact Name`) | Category (How You Interact With It) | What It Actually Does & Honest Benchmark |
|---|---|---|---|
| **Gemini Chat & Reasoning (`M13`)** | `GEMINI_MODEL="gemini-3-flash-preview"` + 7-model / multi-key fallback over `httpx` REST (`integrations/gemini.py`) | **1. Operated directly via UI** (`VoiceDrawer` text box & `/voice-ai`) & **2. Background** (`interview.py`, `M01` operator queries) | Runs multi-turn chat (`last 8` messages), invokes **`9` backend tools**, grades mock interviews (`M14`), answers operator queries. *(Falls back cleanly to localized deterministic tips if quotas fail.)* |
| **Gemini Live Native Audio Voice (`M13`)** | `GEMINI_LIVE_MODEL="gemini-2.5-flash-native-audio-preview-12-2025"` over `WS /api/v1/voice/stream` | **1. Operated via UI** (`Start Microphone`) + **4. Requires Chrome Mic Permission & Primary `GEMINI_API_KEY`** | Bidirectional `16 kHz` PCM upload -> `24 kHz` PCM audio + input/output transcriptions + **`Interrupt AI Playback`**. Uses `30s` single-use Redis WebSocket tickets (`GETDEL`) and auto-falls back to REST text if live WS disconnects. *(Partial audit status: WS ticket verified; live mic audio awaits user permission/speech.)* |
| **9 Indian Language Adaptation** | `en`, `hi`, `te`, `ta`, `kn`, `ml`, `bn`, `mr`, `gu` (`APP_CONFIG.SUPPORTED_LANGUAGES`) | **1. Operated via UI** (Header globe, Landing globe, Onboarding Step 1, Voice Drawer pills) | Switches language preference across Landing `#voice-ai`, `VoiceDrawer`, Gemini system prompts, and Resend email templates. *(Note: core dashboard sidebar links stay in English today; `paraphrase-multilingual-MiniLM-L12-v2` has `0.0` zero-shot `Recall@1` on `te`/`ml` internally so Gemini prompts normalize regional intent first.)* |
| **Dense Semantic Embeddings** | Fine-tuned **`ml/artifacts/minilm-nexteras-v1`** (from `all-MiniLM-L6-v2`, `384-d` cosine normalized vectors) | **2. Runs automatically in background** (`nexteras-worker` + `/opportunities` `Semantic Match (pgvector)`) & **3. Internal ML engine** | Fine-tuned on CPU (`MultipleNegativesRankingLoss`, `48` curated **synthetic** triplets `matching_curriculum_v2`, `780.88s`), boosting held-out synthetic `Recall@1` from `0.7917 -> 1.0000` (`+0.2357` margin). Powers fast `pgvector` HNSW search with zero token fees. |
| **Multilingual Semantic Encoder** | Pretrained `paraphrase-multilingual-MiniLM-L12-v2` + script detection/Hinglish normalization | **3. Internal ML component** (`/api/v1/ml/multilingual/understand` on worker / `ml/`) | Pretrained inference-only (`Recall@1 = 0.50` overall, `en=1.0`, `hinglish=1.0`, `hi=0.67`, `te=0.0`, `ml=0.0` on synthetic eval). Paired with Gemini normalization for weak scripts. |
| **Resume Structured Extractor** | `ResumeExtractionService` (`pymupdf` + `python-docx` + regex + `CANONICAL_SKILLS`) | **2. Runs automatically when you upload a resume** (`/resume` `Upload File`) | **100% deterministic rule/parser pipeline** in `apps/api` (`llm_backend=None`): parses `.pdf`/`.docx`/`.txt`, extracts skills/CGPA/graduation batch (`1.0` schema validity, `90.88 ms` synthetic test), auto-syncs to `student_profiles`. |
| **Deterministic Eligibility Engine (`M06`)** | `DeterministicEligibilityEngine` (`ml/src/eligibility/engine.py`, `EligibilityService`) | **1. Triggered via UI** (`Evaluate My Eligibility`) & **2. Automatic in LangGraph `M06` / n8n `WF-04`** | **0% ML / 100% auditable rules:** enforces CGPA, AICTE % conversion, graduation year, backlogs, degree/branch aliases, deadline, location (`1.0` accuracy, `0%` false-eligible). Never lets an LLM guess eligibility! |
| **Opportunity Ranker (`baseline_ranker`)** | Active: `DeterministicOpportunityRanker` (6-factor weighted linear sum: `0.35` semantic + `0.25` skills + `0.15` prefs + `0.10` urgency + `0.10` source + `0.05` comp) | **3. Internal ranking formula** (`/opportunities/discover`) + **4. `DEF-02` GBDT (`LightGBM`/`XGBoost`) `PLANNED` post `500–1,000` real sessions** | Transparent deterministic re-ranking over eligible candidates. Supervised GBDT trainer sits ready in `supervised_pipeline.py` but intentionally waits for real student clicks instead of fake logs. |
| **NLI Fact Verification (`M09`)** | Active Live Default: `LexicalConsistencyFallbackBackend` (`lexical-number-and-overlap-fallback-v1`). Optional Offline: `cross-encoder/nli-deberta-v3-small` | **2. Runs automatically on `Tailor to Opportunity` & LangGraph `M09`** (**4. Pretrained DeBERTa disabled via `ENABLE_PRETRAINED_NLI=False` in slim API**) | Compares generated resume bullet numbers/negations/tokens against Canonical Career Passport (`10.72 ms`, `0.0` false-supported rate). Blocks invented percentages cleanly; paraphrased phrasing can conservatively mark `insufficient_evidence` (`33.3%` supported recall vs `88.89%` accuracy when DeBERTa is enabled offline). |
| **Slim-API vs ML Worker Runtime Split** | `nexteras-api` (`torch`-free `Dockerfile.api`) vs `nexteras-worker` (`Dockerfile.worker` w/ CPU `torch` + `all-MiniLM-L6-v2`) | **3. Internal infrastructure boundary** | Keeps `nexteras-api` fast/lean inside Railway RAM budgets (`GET /ml/health` returns `200 degraded_api_only`, `/ml/extract-resume` returns clean CORS `503`), while `nexteras-worker` executes heavy embedding jobs and `ml/.venv` passes **`25/25`** local ML pytest checks (`task-1463`). |

### E.2 LangGraph Orchestration Topology (`M01`–`M14`) — What Actually Executes
While docstrings refer to `14` logical agents (`M01`–`M14`), the compiled LangGraph `StateGraph` (`build_autonomous_career_graph`) executes **`11` Python nodes** backed by PostgreSQL **`PostgresSaver`** (`checkpoints`, `checkpoint_blobs`, `checkpoint_writes`):
`START` -> `m01_supervisor_router (M01)` -> `m02_passport_intake (M02)` -> `m03_opportunity_research (M03)` -> `m04_dedup_vector (M04)` -> `m04_company_watchtower (M05)` -> `m05_eligibility_skillgap (M06)` -> `m07_credential_attestation (M07 internal)` -> *(routes if discovery-only)* -> `m06_resume_tailor_nli (M08 + M09)` -> *(routes if tailoring-only)* -> `m07_playwright_prepare (M10 + pre-submit PNG / Env A check)` -> *(routes cleanly out if Env A `manual_completion_required=True`)* -> **`m08_human_approval_gate (M11: calls langgraph.types.interrupt -> FREEZE)`** -> *(resumes only when authenticated student calls `/decision`)* -> `m09_post_approval_monitor (M11 log + M12 Playwright submit + M14 interview starter)` -> `END`. *(Out-of-graph `M13` Voice/Text Copilot can delegate directly into launching `M01`–`M11`.)*

---

## SECTION F — N8N AUTOMATION OPERATING GUIDE (`WF-00a`–`WF-10`)

NexteRaS implements **15 sanitized n8n workflows** under `infra/n8n/workflows/*.json` targeting **n8n Cloud** (`https://sanjusk.app.n8n.cloud`).

### F.1 Crucial Operating Rules for n8n
- **Never run/click workflows randomly inside n8n just to "test all 15"**: `11` of the `15` workflows are triggered **automatically** via PostgreSQL's transactional outbox (`dispatch_outbox_events` every 15m in Railway ARQ worker) -> signed `HMAC-SHA256` webhooks (`X-NexteRaS-Signature`, `300s` replay window) -> **`WF-00a` Router** -> respective sub-workflow! Manual UI button clicks inside `WF-00b`..`WF-09b` fail if triggered bare without the upstream outbox payload.
- **M11 Isolation:** n8n has **zero database passwords, zero `service_role` keys, and zero raw resume bytes**. It cannot approve `M11` gates or submit applications (`403 urn:problem:m11_boundary_violation` if attempted on `/internal/webhooks/n8n-callback`).
- **Audit Trial Caveat (`PARTIAL` status):** Phase 12 audit observed **`101/1000` trial quota (`899` left)**, **`84` prod runs (`3` historical early failures `3.6%`, `5.37s` avg)**, and **today's live executions `#155`–`#179` ALL `Success`** across `WF-00a`, `02`, `04`, `05`, `06a`, `06b`, `07`, `10`. However, a browser `/rest/workflows` call (`401`) redirected Chrome Tab 12 to `/signin`, so re-checking the `Workflows` tab (`15/15` active + whether `BUG-013` sub-workflow `inputSource: "passthrough"` was synced on Cloud drafts) awaits you signing back into Tab 12.

### F.2 Complete Inventory of All 15 Workflows

| ID & Exact Cloud Name | Purpose | Trigger & Schedule | Inputs Needed | Major Stages / Services Involved | Result Produced & Where Visible | Triggering & Limitations |
|---|---|---|---|---|---|---|
| **`WF-00a`** — *Shared HMAC-SHA256 Webhook Ingress & Router* | Single secure front door validating backend events & routing by `eventType` | Webhook (`POST /webhook/nexteras-events`) | JSON event + `X-NexteRaS-Signature` (`300s` replay) | Verify HMAC -> filter 300s timestamp -> Switch on `eventType` -> call sub-workflow -> log `/internal/webhooks/delivery-receipt` (`15` nodes) | Routes events cleanly (`#156`–`#178` `Success`, `65ms–6.29s`); visible in n8n `Executions` & `/api/v1/internal/webhooks/delivery-receipt` | **Triggered automatically** by ARQ outbox dispatcher (`dispatch_outbox_events` every 15 min) or API webhook flush; `401` on bad signatures. |
| **`WF-00b`** — *Shared Multilingual Resend & In-App Dispatcher* | Sends consented emails via Resend API + records in-app delivery (`9` languages) | `Execute Workflow Trigger` (called by child workflows) | `userId`, `eventType`, channel, localized copy, unsubscribe token | Check consent/quiet hours -> `httpBearerAuth` `POST https://api.resend.com/emails` (`Idempotency-Key` + `List-Unsubscribe` RFC 8058) + `/internal/automation/notifications/dispatch` (`6` nodes) | Real email arrives in student inbox + notification appears in NexteRaS bell (`/notifications`) | Called by `WF-01`–`WF-09b` (never triggered standalone). Respects `BUG-013` cloud `Accept all data` trigger mode; uses `httpBearerAuth` (no built-in `resendApi` node in n8n `v3.4.1`). |
| **`WF-01`** — *Smart Registration, Role Track & Welcome Onboarding* | Sends role-specific welcome guidance once on first signup/login | Sub-workflow (`user.first_login`, `user.registered`) | `userId`, `role` | `GET /internal/automation/students/{id}/summary` -> call `WF-00b` (`8` nodes) | Welcome notification/email sent once (`welcome_sent_at` idempotency guard) | Triggered by new signup / first login (`AUTH-01` live new signup skipped in audit, so live cloud `WF-01` firing relies on first-user signup). |
| **`WF-02`** — *Career Passport Completeness & Onboarding Nudges* | Nudges incomplete profiles gently and congratulates 100% completion | Daily Cron (`10:00 IST` / `0 10 * * *`) + `onboarding.completed` / `career_passport.completed` | Outbox event or scheduled batch | `GET /internal/automation/incomplete-onboarding` (cursor `limit=50`) -> `WF-00b` (`7` nodes) | Verified live (`#164` `Success`, `3.06s`); surfaces onboarding reminders in `/notifications` & email | Automatic daily cron + profile completion event; respects user notification preferences. |
| **`WF-03a`** — *Opportunity Feed Discovery & Untrusted JD Normalization* | Periodically refreshes opportunity index & sanitizes external JDs | Schedule (`0 */4 * * *` — every 4h, trial-conserved) | Scheduled poll | Fetch feed -> wrap JDs in `<untrusted_opportunity_description>` -> `POST /internal/opportunities/ingest-batch` (`StrictCamelModel`, `4` nodes) | Stores normalized real Env A roles in `public.opportunities` (`accessible_verified`/`newly_discovered` statuses fixed in `BUG-012`) | Background schedule; HTML stripped & SSRF checked inside FastAPI. |
| **`WF-03b`** — *Nightly Dead Link & Opportunity Expiration Sweep* | Checks active URLs and expires dead `404`/`410` job links automatically | Nightly Schedule (`03:00 UTC` / `0 3 * * *`) | Scheduled batch | `GET /opportunities?limit=50` -> `HEAD` link check (`neverError: true`) -> `PATCH /internal/opportunities/{id}/expire` (`6` nodes) | Marks broken links `expired_or_removed` in DB; prevents students wasting time on closed roles | Background nightly cron; you can trigger immediate link check interactively via `/opportunities` -> **`Verify Link Freshness`**. |
| **`WF-04`** — *Deterministic Eligibility Matching & Consented Alerts* | Computes eligible candidates for newly verified jobs (no hallucinated alerts) | Sub-workflow (`opportunity.verified`, `opportunity.discovered`) | `opportunityId` | `POST /internal/automation/match-students` (`elig.status == "eligible"`) -> `WF-00b` (`5` nodes) | Verified live (`#157` `Success`, `4.35s`); alerts max `<= 2/day` per student | Fires automatically after new real/verified opportunities land. |
| **`WF-05`** — *Resume Analysis, Tailoring & Export Readiness Alerts* | Alerts student when upload parsing finishes, fails, or tailoring completes | Sub-workflow (`resume.uploaded`, `resume.processed`, `resume.processing_failed`, `resume.tailored`) | Resume lifecycle metadata (NO PDF bytes!) | Format status message -> dispatch via `WF-00b` (`4` nodes) | Verified live (`#162`, `#166`, `#173` `Success`, `3.72s–4.69s`) | Activated naturally whenever you click **Upload File** or **Tailor to Opportunity** in `/resume`. |
| **`WF-06a`** — *M11 Human Approval Escalation (Strictly Read-Only Alerting)* | Notifies student urgently that LangGraph paused at M11 waiting for review | Sub-workflow (`application.approval.requested`, `application.manual_required`) | `sessionId`, `opportunityId`, `approvalId` | Dispatches high-urgency alert linking to `/applications` & `/agent-control-center` via `WF-00b` (`4` nodes) | Verified live (`#175` `Success`, `3.62s`); **strictly read-only (cannot approve or submit)** | Activated automatically every time you click **`Run Sandbox Automation Agent`** or **`LAUNCH PIPELINE`**. |
| **`WF-06b`** — *Post-Submission Status Changes & 7-Day Follow-Up Check-In* | Sends receipt summary upon submission & polite 7-day follow-up check-in | Daily Schedule (`11:00 IST`) + `application.submitted` / `application.status.updated` | `applicationId` | `GET /internal/automation/due-deadlines-and-followups` or event -> `WF-00b` (`6` nodes) | Verified live (`#155`, `#169`, `#171`, `#177`, `#179` `Success`, `3.35s–4.30s`) | Fires automatically after **Approve & Resume Agent**, **Execute Approved Submit**, or **Submit Sandbox Application**. |
| **`WF-07`** — *Watchtower Deadline Escalation & RFC 5545 Calendar Reminders* | Polls `72h` / `24h` / `6h` approaching deadlines & attaches `.ics` calendar URLs | Schedule (`0 */2 * * *` — every 2h, trial-safe) | Scheduled poll | `GET /internal/automation/due-deadlines-and-followups` -> `WF-00b` (links `/opportunities/{id}/calendar.ics`, `5` nodes) | Verified live (`#158` `Success`, `5.06s`); surfaces deadline alerts respecting quiet hours (`22:00–07:00 IST`) | Background schedule; can also click **`Add to Calendar (.ics)`** directly on any opportunity detail page anytime. |
| **`WF-08`** — *Interview Preparation Dossier, Calendar Hold & Score Recap* | Sends prep links and score recaps after Mock Interview sessions | Sub-workflow (`interview.scheduled`, `interview.completed`) | `interviewSessionId` | Dispatches `/interview` & `/interview/sessions/{id}/calendar.ics` notice via `WF-00b` (`3` nodes) | Notification alert in bell/email (without exposing raw transcript); 2-way Google Calendar push (`googleCalendarOAuth2Api`) is `DEFERRED BY DESIGN` (`DEF-04`) | Fires cleanly after finishing/scheduling an interview session on `/interview`. |
| **`WF-09a`** — *Weekly Personalized Career Intelligence Digest* | Sends weekly summary once per week with unsubscribe link | Weekly Schedule (Monday `09:00 UTC`) | Weekly cron | `GET /internal/automation/weekly-career-digest` -> `WF-00b` with RFC 8058 footer (`5` nodes) | 1 weekly email digest per opted-in student | Background Monday schedule (`unsubscribed_all` or quiet hours respected). |
| **`WF-09b`** — *Voice Coaching Recap & University Cohort Digest* | Sends weekly university placement aggregate digest & voice session recap | Weekly Friday Schedule (`08:00 UTC`) + `voice_session.completed` | `voiceSessionId` / Cron | `GET /internal/automation/university-digests` (aggregates only) -> `WF-00b` (`6` nodes) | Aggregate university stats (never leaks cross-college individual PII) + post-voice recap | Triggered Fridays or after persisted voice session completion. |
| **`WF-10`** — *Global Error Trigger, Health Audit & DLQ Recovery* | Catches failures across `WF-00a`–`WF-09b` and runs 30-min outbox DLQ health audit | `Global n8n Error Trigger` + Schedule (`*/30 * * * *`) | Error context / Cron | `GET /internal/automation/ops-health-audit` + `POST /internal/automation/sentry-alert` (`6` nodes, `errorWorkflow: null` prevents recursion) | Verified live (`#159` `Success`, `5.49s`); monitors `dead_letter` & outbox queue lag | Runs automatically every 30m or on any n8n error; keep `errorWorkflow: null` untouched! |

### F.3 How to Safely Demonstrate n8n During a Hackathon (Without Spamming Yourself)
1. **Trigger naturally from NexteRaS UI:** Do one clean Sandbox action (e.g. submit/run Nalanda or upload a resume) -> wait up to `15` minutes (or mention ARQ outbox `dispatch_outbox_events` runs every 15m) -> open **n8n Cloud -> Executions** (once signed back into Tab 12!) to show real green **`Success`** entries across `WF-00a`, `WF-05`, `WF-06a`, and `WF-06b` with millisecond/second timings.
2. **Never click bulk test buttons or toggle active high-frequency schedules lower than `2h`/`4h` on the Trial plan** so you stay comfortably under the `1,000` monthly execution cap (`899` executions remaining as of audit).

---

## SECTION G — APPLICATION EXECUTION & SAFETY BOUNDARY (`ENVIRONMENT A` VS `ENVIRONMENT B` & `M11`)

Every industry expert and technical judge asks: *"Wait—does your autonomous AI agent spam real company job portals like LinkedIn/Indeed automatically?"* NexteRaS's answer is an emphatic **NO**, enforced at **4 independent layers**:

| Feature / Property | **Environment A — Real External Opportunities** (`Env A`) | **Environment B — Controlled Fictional Sandbox** (`Env B`) |
|---|---|---|
| **Where You See It** | `/opportunities` (`Real-World (Env A)` badge), Olostep live discoveries, Company Portal postings | `/sandbox/companies`, `/opportunities?environment=simulation` (`Sandbox (Env B)` badge) |
| **Database Locks** | `opportunity_environment = 'real'`, `is_simulated = FALSE`, `application_execution_mode = 'external_manual'` (PostgreSQL `CHECK` constraint enforced) | `opportunity_environment = 'simulation'`, `is_simulated = TRUE`, `application_execution_mode = 'sandbox_autonomous'` (`b0000000-...0101`–`0103`) |
| **What NexteRaS Can Do Automatically** | Research JDs (`M03`), deduplicate (`M04`), run Watchtower (`M05`), evaluate deterministic eligibility (`M06`), tailor ATS resume with NLI (`M08`/`M09`), save draft (`POST /applications`), download `.ics`, halt safely at `requires_manual_completion` (`approvalRequestId: null`) | Full LangGraph `M01`–`M14`: prepare form packet + attach resume -> launch headless Playwright Chromium in `nexteras-api` -> fill `/sandbox/apply/[slug]` fields -> capture **Playwright Pre-Submit Screenshot** -> **FREEZE at `M11` (`interrupt()`)** -> upon student click (`Approve & Resume Agent` / `Execute Approved Submit`) submit form & record **`NX-SBX-*`** receipt + post-submit PNG |
| **What Is Strictly Blocked** | Any `runPlaywright: true`, `/prepare-automation`, or `/execute-approved` fails closed with **`HTTP 403`** (`urn:problem:real_external_submission_forbidden`). Unpinned `LAUNCH PIPELINE` forces discovery strictly to `environment="simulation"`. Final application on real employer sites is **always a manual student click on `Apply Externally (Manual)` / `Apply on Official Portal`**. | Loopback (`localhost`/`127.0.0.1`) hosts in production, non-`/sandbox/` paths, expired/unapproved HMAC tokens (`300s` `X-Sandbox-Approval-Token`), and CAPTCHA/OTP gates (DOM detector halts immediately without solving/bypassing) |
| **M11 Approval & n8n Rule** | Even preparation cannot spoof approvals; no external submission occurs | **ONLY an authenticated student (`POST /api/v1/agents/approvals/{id}/decision`) can approve M11.** n8n webhooks calling `/internal/webhooks/n8n-callback` with approve/submit actions receive **`403 urn:problem:m11_boundary_violation`**. |

---

## SECTION H — DASHBOARDS & EXTERNAL SERVICES GUIDE

During a normal student journey, you only ever touch `https://nexteras.terrafluxapp.xyz`. All `10` external services below run behind the scenes. As the founder/operator, here is what each dashboard does and whether you should open it during a demo:

| Service | Role in Architecture | Background Activity | What to Check in Its Dashboard | Relevant in Live Student Demo? |
|---|---|---|---|---|
| **Vercel (`nexteras`)** | Hosts the Next.js 15 frontend web app (`nexteras.terrafluxapp.xyz`) | Builds SSR routes, runs Edge auth middleware, injects commit release tag (`SENTRY_RELEASE`) | Deployment commit matches HEAD (`a6b8b6a`), zero failed builds | **No** (your live website tab proves Vercel works) |
| **Railway (`nexteras-api`)** | Hosts the FastAPI backend + headless Playwright Chromium + LangGraph runtime (`api.nexteras.terrafluxapp.xyz`) | Handles REST/WS/SSE API calls, runs Playwright on Env B sandbox, exposes `/api/v1/health` (`200`) | Active deployment green (`de0cdf01...`), HTTP `/api/v1/health` `200`, deploy logs free of tracebacks | **No** (founder troubleshooting only) |
| **Railway (`nexteras-worker`)** | Hosts ARQ background worker (`Dockerfile.worker`) + CPU `torch` & fine-tuned `all-MiniLM-L6-v2` | Runs scheduled crons (`dispatch_outbox_events` every 15m, `purge_automation_logs` at `02:20`) and ML embedding generation | Active deployment (`19c83380...`), `Online`, healthcheck green | **No** (mention in Q&A for worker/API RAM split) |
| **Supabase (`bmaousfsdtqudvmbbhmb`)** | Hosts PostgreSQL 17 (`38` tables, `14` migrations, `pgvector` HNSW, LangGraph `checkpoints`), Auth (`Email`/`Google`/`GitHub`/`LinkedIn`), and Private `resumes` storage | Stores every student profile, opportunity, application, approval, and private `<= 5 MB` resume file | `Authentication -> Email Templates` (kept scanner-safe `TokenHash`/`Token` template), `Storage -> resumes` (Private), `Table Editor` | **Optional (`30s` technical Q&A)** — only if a judge asks where vector indexes & LangGraph checkpoints live |
| **Redis (Railway)** | Fast in-memory key-value broker | Backs ARQ job queue and stores single-use **`30`-second `POST /voice/tickets`** (`GETDEL`) so JWTs never stay in WebSocket URLs | Reflected live in `/api/v1/health/ready` (`"redis": "healthy"`) | **No** |
| **Google Gemini (`generativelanguage.googleapis.com`)** | Powers AI Copilot chat (`gemini-3-flash-preview` w/ `9` tools), Live Audio Voice (`gemini-2.5-flash-native-audio-preview-12-2025`), and Mock Interview grading (`M14`) | Handles reasoning/grading via HTTPX key-rotation/fallback or Live WS relay | API quota telemetry on Google AI Studio (external) | **No** (demonstrate directly inside NexteRaS Copilot & Interview) |
| **Sentry EU (`nexteras-frontend` & `nexteras-backend`)** | Real-time crash & exception tracking | Captures server/client tracebacks cleanly (`scrubIPAddresses: true`, `Authorization: "[Filtered]"`, `user.ip_address: null` on live backend events) | Unresolved issues queue (`0` new crashes after `b43d278`; optional archive of Dec-01 `NEXTERAS-FRONTEND-1` test event) | **Optional** (`10s` screenshot/mention when asked about reliability & PII scrubbing) |
| **PostHog US (`project/781302`)** | Privacy-scrubbed product telemetry (`6` custom dashboards) | Records `$pageview`, `sandbox_application_submitted`, `agent_workflow_*`, `human_approval_*` with `anonymize_ips: true` (`$ip: null`) and pseudonymous UUIDs | Live `Activity` stream & `6` NexteRaS dashboards | **Optional** (`10s` glance to prove telemetry without IP/PII leakage) |
| **n8n Cloud (`sanjusk.app.n8n.cloud`)** | Orchestrates scheduled & event-driven email/notification workflows (`WF-00a`–`WF-10`) | Processes signed outbox webhooks cleanly (`84` prod runs, `101/1000` trial quota, `#155`–`#179` `Success`) | `Executions` & `Workflows` tabs (**sign back in on Chrome Tab 12** first) | **Optional in 15-min demo** (if signed in on Tab 12 & showing `#155`–`#179` history cleanly) |
| **Resend (`mail.nexteras.terrafluxapp.xyz`)** | Delivers Auth OTPs, scanner-safe password resets, and n8n `WF-00b` career alert emails | Sends emails with `Idempotency-Key` & RFC 8058 `List-Unsubscribe` headers | Deliveries correlate visibly inside your Gmail/college inbox (`demo.student@example.com`) | **No** (mention Resend SMTP + show real OTP/notification if asked) |
| **Olostep & Crustdata** | Live external web discovery & company enrichment (`M03`/`M05`) | Powers `Discover Fresh Real Roles (Olostep)` & `Watchtower` career monitor checks | `Olostep Intelligence Telemetry` banner live on `/opportunities` | **Yes, right inside `/opportunities`** |

---

## SECTION I — COMPLETE HACKATHON DEMONSTRATION SCRIPTS

Stay strictly factual on stage. **Never claim anything that isn't live today** (do not claim DigiLocker pulls official transcripts yet, do not claim LightGBM learns from clicks yet, do not claim WhatsApp messages dispatch yet, and only run live microphone audio if you verified it works in the venue before presenting).

---

### Version 1: 5-Minute Live Hackathon Demonstration (High-Impact Core Proof)

*(Pre-condition: Chrome already signed in at `/overview`, `English` active, one non-submitted Sandbox role or fresh preparation planned, tab 1 on `/`, tab 2 on `/overview`.)*

1. **0:00–0:45 — Opening Hook & Multilingual Public Showcase (`/`):**
   - **On screen:** NexteRaS Landing (`https://nexteras.terrafluxapp.xyz/`).
   - **Action:** Click **Companies** -> **Students** -> **Reset Overview** on the 3D Campus HUD; toggle top-right globe **English -> Hindi** on `#voice-ai`, then back to **English** and click **Launch NexteRaS**.
   - **Say verbally:** *"I'm a first-year BTech student, and millions of students across India miss internships because opportunities are fragmented, eligibility rules are confusing, tools are English-only, and naive AI bots fabricate resumes or spam employers. NexteRaS unifies Career Intelligence across **9 Indian languages** inside one safety-first operating system."*
   - **Avoid claiming:** Full regional UI translation of every dashboard menu label (show honestly that landing Showcase, Voice/Text Copilot, prompts, and alert templates adapt across 9 languages).

2. **0:45–1:45 — Canonical Career Passport & NLI Anti-Hallucination Resume Studio (`/career-passport` -> `/resume`):**
   - **On screen:** `/career-passport` -> `/resume`.
   - **Action:** Glance briefly at **`Single Source of Truth`** (`/career-passport`: `9.20` CGPA, `my_resume.pdf` parsed skills), open **`ATS Resume Studio`** (`/resume`), pick an opportunity dropdown, click **`ATS Check`** (show percentage) -> **`Tailor to Opportunity`**, and click **`PDF`** download.
   - **Say verbally:** *"Everything starts from one Canonical Career Passport synced to 384-d embeddings. When you upload a PDF resume, skills sync automatically. Most AI resume builders hallucinate fake metrics—our **`M09` NLI verifier** cross-checks every bullet against the student's real Passport and visibly blocks unsupported claims before exporting verified PDF/DOCX."*
   - **Avoid claiming:** Claiming Pretrained DeBERTa runs synchronously in API (`DeBERTa` passes offline ML tests while live API runs our fast lexical/numeric NLI guardrail inside Railway RAM limits).

3. **1:45–2:45 — Hybrid Discovery, Deterministic Eligibility & Environment A Safety (`/opportunities` -> `/opportunities/[id]`):**
   - **On screen:** `/opportunities`.
   - **Action:** Enter `FastAPI Python` -> click **`Semantic Match (pgvector)`** -> open a real **Env A** job card -> click **`Evaluate My Eligibility`** -> point to the amber **`ENVIRONMENT A — REAL-WORLD VERIFIED INTELLIGENCE`** warning.
   - **Say verbally:** *"Why don't we just ask an LLM if I qualify? LLMs hallucinate CGPA math. NexteRaS pairs **fine-tuned MiniLM `pgvector` semantic search** with a **100% deterministic rule engine (`M06`)**—exact match %, exact matched vs missing skills, zero guesswork. And notice this amber banner: real employers are **Environment A**—autonomous bots are physically blocked (`HTTP 403`), so students review and click apply safely."*
   - **Avoid claiming:** Claiming ML trained on real clickstreams (`minilm-nexteras-v1` was CPU fine-tuned transparently on 48 curated synthetic triplets, lifting held-out Recall@1 from `0.7917` to `1.0000`).

4. **2:45–4:15 — Environment B Sandbox Autonomous LangGraph + `M11` Human Gate (`/sandbox/companies` -> `/applications`):**
   - **On screen:** Switch to **Sandbox Partners (`Env B`)** (`/opportunities?environment=simulation` or `/sandbox/companies`) -> open an unsubmitted Sandbox partner (or prepared pre-submit state) -> click **`Run Sandbox Automation Agent`** -> open **`/applications`**. *(Note: if all 3 partners already show `submitted` on your demo account, open `/applications` to show the captured **`Playwright Post-Submit Screenshot`** & **`NX-SBX-*`** receipts OR `/agent-control-center` + Nalanda's **`Browser Execution Logs`**, OR use a test draft state prepared beforehand.)*
   - **Action:** At **Human-in-the-Loop Gate**, highlight **`Prepared Form Packet Preview`** and **`Playwright Pre-Submit Screenshot`** halted cleanly *before* submit -> click **`Approve & Resume Agent`** -> reveal **`Receipt: NX-SBX-...`** + **`Playwright Post-Submit Screenshot`**.
   - **Say verbally:** *"To test true end-to-end headless browser execution ethically, we built **Environment B**—controlled Sandbox portals. Watch LangGraph run `M01`–`M10` via PostgreSQL checkpoints, drive Chromium to fill the portal form, capture a pre-submit screenshot, and **freeze at `M11`** via `langgraph.types.interrupt()`. Neither an LLM nor n8n can bypass `M11` (`403`). Only my authenticated click finishes the submission."*

5. **4:15–5:00 — Tool-Grounded Copilot (`M13`), Mock Interview (`M14`) & Closing (`VoiceDrawer` / `/interview`):**
   - **On screen:** Click bottom-right purple Mic button (`VoiceDrawer`), switch pill to **`Hindi`**, send a typed question in `#voice-drawer-text-input` (*"Which FastAPI backend roles fit me best?"*), and click `/interview` (`Strengths` & `Next Improvements` rubric).
   - **Say verbally:** *"Finally, our **Gemini Copilot** invokes real backend tools against PostgreSQL in 9 languages, and **`M14` Mock Interview** grades answers into structured strengths and next improvements. NexteRaS is live in production on Vercel, Railway, Supabase, and n8n—built cleanly with real safety guardrails and zero fake claims. Thank you!"*

---

### Version 2: 10–15-Minute Complete Founder Demonstration (Comprehensive Deep-Dive)

Use this extended sequence when judges want technical architecture depth, automation inspection, and security proof:

- **Minute 0:00–1:30 — Landing, 9 Indic Languages & Security Story (`/`, `/login` -> `/reset-password` note):** Show `/` 3D maquette, `Reset Overview`, mobile responsiveness if helpful, and briefly mention PKCE OAuth (`Google`, `GitHub`, `LinkedIn`), 6-digit Resend OTP, and how you fixed institutional email-scanner `otp_expired` issues using a scanner-safe `TokenHash` confirmation flow.
- **Minute 1:30–3:30 — Onboarding -> Career Passport -> Auto Skill-Sync Resume Studio (`/career-passport`, `/resume`):** Show single source of truth, explain `ensure_for_user`, upload/generate resume, highlight **ATS Check**, **NLI-Verified Tailored Highlights** (explicitly showing an unsupported claim blocked!), and real **PDF & DOCX** downloads.
- **Minute 3:30–5:30 — Hybrid Search, Live Olostep Research, Freshness & Watchtower (`/opportunities`, `/opportunities/[id]`, `/notifications`):**
  1. Run **`Semantic Match (pgvector)`** (`FastAPI Python` vs `React Tailwind`).
  2. Click **`Discover Fresh Real Roles (Olostep)`** (`AI Intern Hyderabad`) & **`Verify Link Freshness`**.
  3. Show **`Evaluate My Eligibility`**, **`Add to Calendar (.ics)`** (even on `Deadline TBD`), and add a public company monitor on **`/notifications`** (noting `.local` SSRF protection `422`).
- **Minute 5:30–8:30 — Agent Control Center (`M01`–`M14`), Env A Protection & Env B `M11` Playwright E2E (`/agent-control-center` -> `/applications`):**
  1. Show the 3-panel **`Agent Control Center`**: toggle **`Graph`** / **`Inventory`**, show **`Telemetry`** (real latency, real session success, real NLI claim score), show **`Integrations`** (`[M06]` honest `API ONLY (DEGRADED)` slim-API badge), click **`LAUNCH PIPELINE`** (proving unpinned pipeline picks Env B cleanly!).
  2. Show **`#agent-command-input`** natural-language **`QUERY`** (`M01`).
  3. Open **`/applications`**: show an Env A draft card (`Apply Externally (Manual)`) side-by-side with Env B **Human-in-the-Loop Gate** (`Prepared Form Packet Preview` + pre-submit PNG) -> click **`Approve & Resume Agent`** -> verify **`NX-SBX-*`** receipt & **`Playwright Post-Submit Screenshot`**.
- **Minute 8:30–10:30 — Copilot (`M13`) & Mock Interview Studio (`M14`) (`/voice-ai`, `/interview`):** Run Text Copilot (`VOI-02`) in **Hindi** or **English** showing persisted conversation history, then walk through Q1–Q3 scored rubric (**`Score`**, **`Summary`**, **`Strengths`**, **`Next Improvements`**) in `/interview`.
- **Minute 10:30–12:30 — RBAC Security, Preferences, Observability & n8n (`/company/create`, `/settings`, `/analytics`, PostHog/Sentry/n8n):**
  1. Open `/company/create` as Student -> show amber Company-role guard banner & disabled CTA (`403` defense in depth).
  2. Open `/settings` -> show `Quiet Hours` (`22`–`7 IST`), analytics opt-out, and explain RFC 8058 unsubscribe.
  3. Open `/analytics` -> live PostgreSQL counts (`200` opps, `3` sandbox submits, top skills/locations).
  4. *(If Tab 12 n8n is signed in beforehand)* Briefly show green `Executions` (`WF-00a`, `05`, `06a`, `06b`, `07`, `10`) and PostHog `$ip: null` dashboard (`781302`).
- **Minute 12:30–15:00 — Honest Roadmap & Judge Q&A:** Explicitly cite **what's next (`DEF-01` DigiLocker via API Setu, `DEF-02` LightGBM post 500–1,000 real sessions, `DEF-03` WhatsApp WABA, `DEF-04` Google Calendar OAuth, `DEF-05` async Worker DeBERTa)**. Judges deeply respect engineering honesty!

---

## SECTION J — PRE-PITCH DEMONSTRATION PREPARATION CHECKLIST

Complete this `10`-minute check **before walking up to present**:

| Check Item | Action to Take Before Pitch | Why It Matters |
|---|---|---|
| **1. URLs & Live Health** | Open `https://nexteras.terrafluxapp.xyz/` and check `https://api.nexteras.terrafluxapp.xyz/api/v1/health` (`200`) & `/health/ready` (`database: healthy`, `redis: healthy`). | Wakes cold tabs and confirms Vercel/Railway/DB/Redis are live before judges watch. |
| **2. Chrome Authentication State** | Sign into `demo.student@example.com` in your demo Chrome profile **before** going on stage (`Settings` visible on `/` navbar). | Avoids burning demo time waiting on inbox OTPs on stage. |
| **3. Language Set Cleanly** | Ensure header globe reads **`English`** (unless presenting in Hindi/regional language first). | Avoids surprising judges with translated labels before explaining the 9-language feature. |
| **4. Career Passport & Resume Hygiene** | Verify `/career-passport` has realistic academic details (CGPA `9.20`, clean project/skills) and `my_resume.pdf` (plus optional clean generated resume) sits intact on `/resume`. Delete any `[AUDIT-TEST]` rows. | Judges inspect real profile data across Passport, Eligibility, and NLI tailoring. |
| **5. Suitable Env A & Env B Roles Ready** | Verify `/opportunities` has real Env A roles (`RingTrunk`, `Rezifi`, etc.) and `/opportunities?environment=simulation` shows all `3` Sandbox partners (`Deccan`, `Kaveri`, `Nalanda`). | Smooth switching between Env A safety demo and Env B automation demo. |
| **6. Check `/applications` Before Demo** | Note whether `Deccan`, `Kaveri`, and `Nalanda` already sit in **`Submitted`** (from our audit). Know whether you are showing existing **`Browser Execution Logs` + `Playwright Post-Submit Screenshot`** (`517bfcea...`) **OR** preparing a pending approval / testing Sandbox direct submit cleanly. *(Remember `DEF-BR-020`: already-`submitted` rows suppress duplicate `Execute Approved Submit` CTA.)* | Prevents confusion on stage if a Sandbox card already displays `submitted` instead of `Prepare Sandbox Form`! |
| **7. Microphone Permission Decision** | **Test `Start Microphone` privately on your exact demo laptop** if you intend to use audio live; otherwise **rely cleanly on `VoiceDrawer` typed input (`VOI-02`)** (100% verified!). | Venue projector rooms + Chrome permission popups + Wi-Fi latency frequently break un-tested WebSocket audio demos. |
| **8. n8n Cloud Tab (`pageId: 12`)** | If showing n8n during 15-min pitch, sign back into `https://sanjusk.app.n8n.cloud/signin` before presenting and verify `Workflows` (`15/15`) & `Executions` (`#155`–`#179` green) are open. Keep `899` remaining trial budget intact. | Avoids landing on an unexpected `/signin` screen mid-demo (`AUT-01`). |
| **9. Internet Hotspot Backup** | Have mobile 4G/5G hotspot ready in case venue Wi-Fi blocks WebSockets (`WS /voice/stream`) or throttles Gemini API calls. | External APIs (Gemini, Olostep, Supabase) require clean outbound HTTPS/WSS. |
| **10. Offline Backup Assets Ready** | Keep `docs/qa/FINAL_BROWSER_AUDIT_REPORT.md` + local session screen recordings (`recording.mp4`–`recording_7.mp4` in your Antigravity conversation artifacts) ready as fallback proof. | Guarantees instant proof if venue Wi-Fi drops completely. |

### What NOT to Attempt Live on Stage
1. Do **NOT** click final submit buttons on **Environment A** real employer websites (`Indeed`, `RingTrunk`, etc.).
2. Do **NOT** attempt live **new account creation (`/register`)** with a college inbox on slow stage Wi-Fi—use pre-signed session or showcase validation.
3. Do **NOT** navigate into `/company/create` claiming *"Look at our working Company posting flow"* — show it ONLY as an **RBAC security demo** proving Student sessions fail closed (`403` + disabled CTA), since positive Company/University writes were not tested with verified non-student accounts (`PRT-01`/`PRT-02`).
4. Do **NOT** click **Start Microphone (`VOI-01`)** cold on stage unless you already verified Chrome mic access on that device before the pitch!

---

## SECTION K — KNOWN LIMITATIONS & FUTURE INTEGRATIONS

Use this honest engineering ledger whenever technical evaluators inspect deeper gaps:

| Category | Item | Honest Current Reality Today | Planned Future Path |
|---|---|---|---|
| **Deferred by Design (`DEF-01`)** | **DigiLocker / NAD Credential Pull (`M07`)** | **PLANNED / FUTURE INTEGRATION** — `M07` (`m07_credential_attestation`) currently checks internal `public.university_verifications` populated by college placement officers. | Post-hackathon OAuth2 API Setu / DigiLocker bridge for cryptographic academic XML/JSON transcripts. |
| **Deferred by Design (`DEF-02`)** | **Supervised GBDT Ranker (`LightGBM`/`XGBoost`)** | **PLANNED / FUTURE INTEGRATION** — Active ranking uses transparent `DeterministicOpportunityRanker` linear weights; trainer (`supervised_pipeline.py`) refuses to train on fabricated synthetic clicks. | Train LambdaRank GBDT once real usage accumulates `500–1,000` labeled student sessions. |
| **Deferred by Design (`DEF-03`)** | **WhatsApp Business Cloud Urgent Alerts** | **PARTIALLY IMPLEMENTED / DEFERRED** — Schema + `/settings` UI switches save consent flags; no Meta WABA token or approved templates exist (`Resend Email` + `In-App` active). | Provision verified Meta Business WABA ID & templates. |
| **Deferred by Design (`DEF-04`)** | **Two-Way Google Calendar OAuth (`WF-08`)** | **PARTIALLY IMPLEMENTED / DEFERRED** — RFC 5545 **`.ics` calendar file downloads** work cleanly (`200 text/calendar`) on opportunities and interviews without OAuth secrets. | Enable `googleCalendarOAuth2Api` sync after Google Cloud OAuth verification. |
| **Deferred by Design (`DEF-05`)** | **Pretrained DeBERTa NLI in Live API** | **DEFERRED BY DESIGN IN SLIM API** — `ENABLE_PRETRAINED_NLI=False` keeps API RAM low (`LexicalConsistencyFallbackBackend` handles live NLI guardrails reliably at `10.7 ms`). `DeBERTa-v3-small` passes offline benchmarks (`8/9` accuracy in `ml/tests`). | Run DeBERTa asynchronously inside `nexteras-worker` when worker RAM scales. |
| **Partially Verified (`VOI-01`)** | **Live Audio Microphone Turn (`WS /voice/stream`)** | **IMPLEMENTED — PARTIALLY VERIFIED** — Localized 9-lang drawer, `POST /voice/tickets` (`200`, `30s` Redis TTL), and Text Copilot (`VOI-02`) verified; live browser mic speech remains pending human mic test. Also `GeminiLiveRelay` uses primary `GEMINI_API_KEY` without multi-key rotation. | Interactive live microphone verification with user approval. |
| **Partially Verified (`SYS-03`/`AUT-01`)** | **n8n Cloud `Workflows` Tab & `BUG-013` Cloud Check (`DEF-BR-021`)** | **IMPLEMENTED — PARTIALLY VERIFIED** — Repo `WF-00a`–`WF-10` pass static tests (`BUG-013` `passthrough` fixed in repo) and live executions `#155`–`#179` succeeded (`101/1000` quota), while `/rest/workflows` `401` redirected Tab 12 to `/signin`. | Re-sign into Chrome Tab 12 to confirm Cloud drafts (`Accept all data`) and inspect `3` early failure logs (`3.6%`). |
| **Partially Verified (`AUTH-01`, `PRT-01`, `PRT-02`)** | **New-User Signup DB Creation & Positive Company/University Write Flows** | **IMPLEMENTED — PARTIALLY VERIFIED** — Client `<8`-char validation (`AUTH-01`) and Student `403` RBAC guards across all `7` `/company/*` & `/university/*` routes (`PRT-01` fixed in `a6b8b6a`) are verified; live write journeys for new accounts or verified Company/University roles require authorized accounts. | Execute verification runs when verified `company` / `university` demo accounts are provisioned. |
| **Minor Open Nuances (`DEF-BR-019`, `020`, `022`)** | **Container-Ephemeral PNGs, Reused `submitted` Card CTA, Analytics Secondary Counters, Dec-01 Sentry IP** | **P3 KNOWN NUANCES** — Playwright PNG files reside on Railway container disk (`8e21f2a4...` falls back cleanly after redeploy while `517bfcea...` renders `200`); already-`submitted` rows suppress duplicate `Execute Approved Submit` CTA; `/analytics` omits `recentEventsCount`; old Dec-01 `NEXTERAS-FRONTEND-1` verification event retains pre-scrub IP (`0` post-deploy Sentry issues). | Move Playwright PNGs to Supabase Storage (`signedUrl`), expose extra `/analytics` counters, archive Dec-01 `NEXTERAS-FRONTEND-1`. |
| **Runtime Split Note** | **Slim `nexteras-api` vs Full `nexteras-worker` (`OPP-06`)** | `nexteras-api` intentionally excludes `torch` (`/ml/health` returns `200 degraded_api_only`, `/extract-resume` clean `503` w/ CORS; local `apps/api/.venv` fails 2 `torch` cache tests while `ml/.venv` passes **`25/25`**). | Intentional architecture optimization (`Dockerfile.worker` shrunk from `8.68 GB` to `3.6 GB`). |

---

## SECTION L — QUICK REFERENCE CHEAT SHEET

### L.1 Compact Action Lookup Table

| I want to... | Where should I go? | What should I click / enter? | What happens? |
|---|---|---|---|
| Switch platform language (9 Indian langs) | `/` top-right **Globe** OR Dashboard top header **Globe** (`Select Spoken Language`) | Pick `Hindi`, `Telugu`, `Tamil`, `Kannada`, `Malayalam`, `Bengali`, `Marathi`, `Gujarati`, or `English` | Updates `<html lang>`, `#voice-ai`, `VoiceDrawer`, Gemini system prompt, and saves to profile |
| Inspect 3D Campus Ecosystem perspectives | `/` Hero (`#ecosystem`) | Click `Students`, `Companies`, `Universities`, `Opportunities`, or **`Reset Overview`** | Highlights campus sector & updates HUD; **`Reset Overview`** resets cleanly |
| Log in securely | `/login` | Click **`Continue with Google`** / **`GitHub`** / **`LinkedIn`**, OR **`Email Link / OTP`** (`6`-digit code), OR **`Password`** | Enters `/overview` via Supabase SSR session |
| Reset a forgotten password behind college email filters | `/forgot-password` -> `/reset-password` | Click **`Send Recovery Instructions`** -> click **`Verify Recovery Link & Continue`** (or enter 6-digit code) -> **`Save New Password`** | Resets password safely without link-scanner pre-consumption |
| Add projects, certs & fix profile CGPA | Sidebar -> **`Career Passport`** (`/career-passport`) | Pick `#passport-category`, type title/impact -> **`Save Record`**, OR edit profile -> **`Save Canonical Passport`** | Updates PostgreSQL, completeness %, and 384-d embeddings cleanly |
| Upload resume & auto-sync skills | Sidebar -> **`ATS Resume Studio`** (`/resume`) | Click **`Upload File`** -> pick `.pdf`/`.docx`/`.txt` (`<= 5 MB`) | Validates magic bytes, stores privately, parses & auto-syncs skills into Career Passport |
| Generate, ATS-check, NLI-tailor & download PDF/DOCX | Sidebar -> **`ATS Resume Studio`** (`/resume`) | Click **`Generate from Career Passport`** -> choose target job -> **`ATS Check`** / **`Tailor to Opportunity`** -> **`PDF`** / **`DOCX`** | Checks ATS score, blocks unsupported claims via NLI (`M09`), downloads real PDF & DOCX |
| Search jobs semantically or scrape fresh roles | Sidebar -> **`Opportunities`** (`/opportunities`) | Type query -> **`Semantic Match (pgvector)`** OR **`Discover Fresh Real Roles (Olostep)`** OR **`Verify Link Freshness`** | Returns MiniLM `pgvector` matches or ingests live Env A jobs & tests live URLs |
| Check exact eligibility & export deadline | Click any opportunity card (`/opportunities/[id]`) | Click **`Evaluate My Eligibility`** & **`Add to Calendar (.ics)`** | Runs deterministic rule math (`0%` hallucination) & downloads `.ics` (even on `Deadline TBD`) |
| Monitor target company careers page | Header **Bell** -> **`Notifications`** (`/notifications`) | Type Organization & `https://...` URL -> **`Add Monitor`** | Persists Olostep Watchtower schedule (`422` SSRF block on `.local` URLs) |
| Ask AI Copilot across 9 languages | Bottom-right purple **Mic button** (`VoiceDrawer`) or `/voice-ai` | Pick language -> type query in `#voice-drawer-text-input` -> **`Send`** | Invokes `gemini-3-flash-preview` + live DB tools & saves conversation history |
| Practice technical Mock Interview | Sidebar -> **`Mock Interview AI`** (`/interview`) | Enter target role -> **`Start Interview Session`** -> answer -> **`Submit & Evaluate Answer`** | Grades Q1–Q3 with `Score`, `Summary`, `Strengths`, and `Next Improvements` |
| Run autonomous agent cleanly on Sandbox | `/opportunities?environment=simulation` -> card OR `/agent-control-center` | Click **`Run Sandbox Automation Agent`** (card) OR **`LAUNCH PIPELINE`** (Control Center) | Runs LangGraph `M01`–`M10` (`Env B` only), fills Chromium sandbox form, freezes at `M11` |
| Review & approve `M11` human gate | Sidebar -> **`Applications`** (`/applications`) | Inspect **`Prepared Form Packet Preview`** + PNG -> click **`Approve & Resume Agent`** (or **`Execute Approved Submit`**) | Completes Chromium submit on Env B, records **`NX-SBX-*`** receipt + post-submit PNG |
| Submit Sandbox form manually | Sidebar -> **`Sandbox Partners Env B`** (`/sandbox/companies`) -> `/sandbox/apply/[slug]` | Verify `9.20` prefilled CGPA, select resume, answer question -> **`Submit Sandbox Application`** | Issues immediate **`NX-SBX-*`** confirmation receipt |
| Check real DB stats or change quiet hours | Sidebar -> **`Market Analytics`** (`/analytics`) or **`Settings`** (`/settings`) | View analytics / set `Quiet Hours` (`22`–`7`) & click **`Save Changes`** | Confirms PostgreSQL counts (`200` opps, app counts) & persists alert/privacy prefs |

### L.2 Top Cheat-Sheet Callouts for Demo Day
- **Top 5 Pages to Keep Open in Tabs:**
  1. `https://nexteras.terrafluxapp.xyz/` (Landing showcase + 3D Campus + 9 languages)
  2. `https://nexteras.terrafluxapp.xyz/resume` (NLI-verified Resume Studio + PDF/DOCX export)
  3. `https://nexteras.terrafluxapp.xyz/opportunities` (Semantic `pgvector` + Olostep + Env A/B isolation)
  4. `https://nexteras.terrafluxapp.xyz/agent-control-center` (`M01`–`M14` Graph + Live Telemetry + `QUERY`)
  5. `https://nexteras.terrafluxapp.xyz/applications` (`M11` Human Gate + Pre/Post Playwright PNGs + `NX-SBX-*` receipts)
- **Top Most Impressive Working Features:** `M11` Human Approval Interrupt w/ real Chromium Pre/Post PNGs; NLI Tailoring rejecting hallucinated resume bullets (`M09`); `pgvector` + Olostep live ingestion; Deterministic Eligibility + `9` Indic languages Copilot w/ real backend tool calling; Student `403` RBAC guards (`Env A` & `/company/create`).
- **Features Requiring Pre-Demo Preparation:** Chrome already signed in; non-submitted Sandbox role/draft ready if executing `Approve & Resume Agent` live on stage; pre-tested venue microphone if attempting `VOI-01` live voice; n8n Tab 12 signed back in if displaying `Executions`.
- **Avoid Live on Stage:** Live `/register` OTP inbox flow on stage Wi-Fi; claiming DigiLocker/WhatsApp/LightGBM are live; claiming positive Company/University portal CRUD works beyond student RBAC (`403`); cold live mic click without venue check.
- **Non-Negotiable Safety Rules (Never Bypass):**
  - **Environment A** real employer portals NEVER get auto-submitted (`403`).
  - **Environment B** Sandbox alone runs Playwright submissions.
  - **M11** approval is strictly human-authenticated (n8n gets `403`).
  - Zero synthetic click fabrication (`DEF-02`), zero credential leaks, zero CAPTCHA bypass.
