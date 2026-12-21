# NexteRaS — Final Live Chrome DevTools E2E Verification Report

**Audit Date:** 2026-11-29  
**Browser Attachment:** Chrome Remote Debugging (`127.0.0.1:9222`) via isolated browser contexts (`e2e-student`, `e2e-student-p2`, `e2e-company-final`, `e2e-university-final`), keeping the project owner's real Chrome tabs completely untouched.

---

## 1. End-to-End Scenario Matrix (`S01`–`S15` + Portals)

| Stage | Scope | Status | Exact Verified Evidence & Observations |
| :--- | :--- | :--- | :--- |
| **S01** | Registration & Email OTP | **PARTIAL** (`PASS` UI error hygiene / `BLOCKED` SMTP delivery) | `/register` rendered Google, GitHub, LinkedIn OAuth buttons. Email + Password & Magic Link probes both triggered Hosted Supabase `500` SMTP rejection and surfaced the exact honest error banner with zero dev token or fallback banner exposed. |
| **S02** | Login & Invalid Credentials | **PASS** | Wrong password displayed `"Invalid login credentials"`; valid synthetic student sign-in returned `200` and landed cleanly at `/overview`. |
| **S03** | 5-Step Onboarding (`/onboarding`) | **PASS** | Completed Steps 1–5 (Language -> Academics -> Skills -> Preferences -> Summary), submitted `PATCH /api/v1/career-passport/canonical` (`200`), redirected to `/overview` showing `"Welcome, Rohan"`, `VERIFIED CGPA 8.90`, Passport `4d06ec8f`. Onboarding lacks optional `State` and `Preferred Industries` fields (available on Career Passport/Settings). |
| **S04** | Career Passport <-> Settings Bidirectional Sync | **PASS** | Edited CGPA (`8.95`), added `Docker`, languages, and domains on `/career-passport`; verified matching canonical values on `/settings`; updated phone (`+91 90000 00000`) and `Pune` on `/settings`; confirmed `/career-passport` persisted changes across reload. |
| **S05** | Environment A Discovery & Eligibility | **PASS** | Filtered Python + Bengaluru (`33`), ran `Semantic Match (pgvector)` (`16` matches, up to `83%`), evaluated eligibility (`78%`), inspected `/opportunities/[id]` verifying official external portal link and policy banner strictly disabling autonomous submit. |
| **S06** | Resume Studio Generate, Tailor, ATS & Export | **PARTIAL** (`PASS` Generate/Tailor/Analyze/PDF/DOCX; `BLOCKED` DevTools MCP file upload path) | Generated `v1` (`201`), ran ATS Check (`80%`), tailored `v2` (`200`, `1` unsupported claim rejected by NLI), exported binary `PDF` (`1632` B, `200`) and `DOCX` (`36974` B, `200`). Chrome DevTools `upload_file` failed at MCP `workspaceRoots` layer; live API multipart upload (`201` `.txt` / `422` `.exe`) verified separately in Phase 3. |
| **S07** | Agent Control Center (`M01`–`M14`) & `M11` Gate | **PASS** | Watched SSE telemetry pause at `M11`. Run 1 (`1891a4ed...`) tested **Reject** -> halted cleanly as `rejected`. Run 2 (`f37d9ee3...`) paused at `M11`, approved via **Approve & Resume** -> headless Playwright submitted Kaveri Cloud Sandbox (`NX-SBX-3EECDC4A`), logged all `12` steps + pre/post screenshots, and updated `/applications` to `submitted`. |
| **S08** | Direct Sandbox Company Portal (`/sandbox/apply/deccan-fullstack-intern`) | **PASS** | Confirmed `CONTROLLED SANDBOX SIMULATION` badges across 3 partners, verified fixed schedule checkbox copy (`Pune, Maharashtra / Remote schedule.` with no duplicate), checked `12/12` inputs had `id`/`name`/labels, submitted manually for receipt `NX-SBX-81F76106`, and confirmed `/applications` showed both submitted Sandbox applications. |
| **S09** | Notifications & Watchtower CRUD + Inline Edit | **PASS** | Marked notification read (`200`), created `Stripe India Careers` monitor (`201`), edited frequency to `Hourly` and `Paused` (`200`), verified persistence across reload, tested `Resume` (`200`), and deleted cleanly (`204`). |
| **S10** | Voice Copilot Drawer & `/voice-ai` History | **PARTIAL** | Drawer chat (`POST /api/v1/ai/chat` -> `200`) returned grounded Career Passport + top opportunities; `/voice-ai` rendered `Recent AI Copilot Conversations (1)` across reload; `Open Live Voice Copilot` -> `Start Microphone` connected `POST /api/v1/voice/tickets` (`200`) -> `"Gemini Live Connected"` before Chrome native `getUserMedia` mic modal blocked the DevTools page. |
| **S11** | Mock Interview AI (`/interview`) | **PASS** | Started `Backend Engineering Intern` interview, submitted `874`-char answer (`POST .../respond` -> `200`), received grounded evaluation **Score: `92/100`**, and verified persistence across reload. |
| **S12** | Market Analytics (`/analytics`) | **PASS** | `GET /api/v1/analytics/overview` (`200`) rendered `133` active opportunities, `4` tracked applications, `Python` (`110`), `Hyderabad, Telangana` (`54`), `Bengaluru, Karnataka` (`41`), `0` console errors. |
| **S13** | Public Routes & Accessibility Sweep | **PASS** | Verified `/`, `/about`, `/features`, `/how-it-works`, `/ai-agents` (`hasErrorOverlay: false`, `0` desktop overflow). Noted third-party `@splinetool/runtime` `Missing property` console error on `/` and `<textarea>` `id`/`name` gaps on `/interview` and `/company/create`. |
| **S14** | Company & University Role Portals | **PASS** | **Company:** verified `/company/dashboard`, `/company/candidates`, `/company/create` (`POST /api/v1/company/opportunities` -> `201`), `/company/applicants` (`200`, `6` records). **University:** verified `/university/dashboard` (`200`), `/university/students` (`200`), `/university/verification` -> **Approve Credential** (`POST .../verify` -> `200`, UI badge updated to `Verified`). |
| **S15** | Mobile Responsiveness (`375x812`) | **PARTIAL** | Zero horizontal overflow (`scrollWidth: 375 === clientWidth: 375`) on `/overview`, `/opportunities`, `/sandbox/apply/kaveri-cloud-backend-intern`, and `/voice-ai`; caught `/agent-control-center` SVG `<g>` node graph extending `scrollWidth` to `514px` vs `375px` `clientWidth`. |

---

## 2. Observed Transient / Expected HTTP `>= 400` Events During Chrome Runs

1. **Expected Negative Probes:** Supabase `/signup` & `/otp` `500` in **S01**; Supabase `/token` `400` for wrong password in **S02**.
2. **Pre-Onboarding / Non-Student Probe (`GET /api/v1/users/me/student-profile` `[404]`):** Fired once before student onboarding in **S02** and in shared layout hook inside **Company** (`4` occurrences) and **University** (`4` occurrences) portals.
3. **Transient Auth Token Refresh (`GET /api/v1/users/me` `[401]`):** Observed once on `/voice-ai` and once on `/university/dashboard` login transition immediately followed by `POST .../token?grant_type=refresh_token [200]` and retry `GET /api/v1/users/me [200]`.
4. **Zero HTTP 5xx Backend FastAPI Errors:** Every FastAPI API request across `S01`–`S15` and Portals returned `2xx` or expected `4xx`.
