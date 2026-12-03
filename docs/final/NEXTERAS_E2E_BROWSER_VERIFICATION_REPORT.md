# NexteRaS — Live Chromium End-to-End Verification Report

**Run Window:** `2026-11-28T19:15:25Z` -> `2026-11-28T19:17:52Z` (`e2e_trace_report.json`)
**Runtime Under Test:** Production `next start` (`127.0.0.1:3000`), FastAPI `uvicorn` (`127.0.0.1:8000`), ARQ Worker, Redis (`127.0.0.1:6379`), PostgreSQL 17 (`127.0.0.1:15432`), Headless Chromium (Playwright)

---

## 1. Execution Summary

| Metric | Observed Value | Requirement |
| :--- | :---: | :--- |
| **Student Journey Stages (`S01`–`S15`)** | **`15 / 15 PASS`** | End-to-end student journey verified in real browser |
| **Negative, RBAC, IDOR & Voice WS Paths** | **`10 / 10 PASS`** | Auth failure, IDOR `404`, RBAC `403`, Env A `403`, M11 reject, `422`, Hindi WS |
| **Browser Console Errors** | **`0`** | Zero uncaught console errors allowed |
| **Browser Uncaught Page Errors** | **`0`** | Zero unhandled runtime exceptions allowed |
| **Unexpected HTTP `>=400` Responses** | **`0`** | Excluding expected negative-path assertions |
| **Residual Synthetic Users After Teardown** | **`0`** | Verified in both Local PG17 & Hosted Supabase Auth |

---

## 2. Verified Browser Student Journey (`15 / 15 PASS`)

| Step | Stage Description | Verified Route / Detail | Outcome |
| :--- | :--- | :--- | :---: |
| **S01** | SSR Public/Protected Route Guards & 404 Dev Fallback | `http://localhost:3000/` (`9` public `200`, `11` protected `307`, `/dev-email-fallback` `404`) | **PASS** |
| **S02** | `/register` OAuth Buttons & Honest SMTP Error | `http://localhost:3000/register` (`Google`, `GitHub`, `LinkedIn`; zero OTP leak) | **PASS** |
| **S03** | Real Supabase Password Login -> Redirect to Onboarding | `http://localhost:3000/onboarding` (also verified invalid password banner) | **PASS** |
| **S04** | Completed 5-Step Onboarding -> Overview Display | `http://localhost:3000/overview` | **PASS** |
| **S05** | Career Passport Updated (Profile, Project, Education) | `http://localhost:3000/career-passport` | **PASS** |
| **S06** | Settings <-> Career Passport Canonical Sync | `http://localhost:3000/career-passport` <-> `/settings` | **PASS** |
| **S07** | Environment A Discovery & Eligibility Detail | `http://localhost:3000/opportunities/4ab41b03-9dee-4605-b105-c9e7814d209a` | **PASS** |
| **S08** | Resume Auto-Gen, Edit v2, NLI Tailor & Exports | `http://localhost:3000/resume` (PDF `1,783` bytes; DOCX `37,081` bytes) | **PASS** |
| **S09** | Sandbox M01–M13 LangGraph + Playwright Pause at M11 | `http://localhost:3000/opportunities/a0000000-0000-0000-0000-000000000103` | **PASS** |
| **S10** | M11 Approval Decision -> Resumed Submit + M14 | `http://localhost:3000/applications` (`NX-*` confirmation receipt) | **PASS** |
| **S11** | Direct Env B Sandbox Form, File Upload & Receipt | `http://localhost:3000/sandbox/apply/kaveri-cloud-backend-intern` | **PASS** |
| **S12** | Voice Copilot Drawer Career Tool Turn | `http://localhost:3000/voice-ai` (`POST /api/v1/ai/chat` `200 OK`, clean UI) | **PASS** |
| **S13** | Notifications & Opportunity Watchtower Monitor | `http://localhost:3000/notifications` (`Razorpay` monitor created) | **PASS** |
| **S14** | Interview Practice AI Session & Evaluation | `http://localhost:3000/interview` | **PASS** |
| **S15** | Analytics Live Metrics Verification | `http://localhost:3000/analytics` | **PASS** |

---

## 3. Database & Agent Traceability Evidence (Measured Before Cleanup)

- **User A Row Counts (`db_verification.user_a_counts`):**
  - `student_profiles`: `1`
  - `resumes`: `1`
  - `applications`: `2` (`user_a_submitted_with_confirmation_code: 2`)
  - `agent_sessions`: `1` (`total_agent_events_user_a: 15`)
  - `approval_requests`: `1`
  - `opportunity_monitors`: `1`
  - `interview_sessions`: `2` (initial M14 + explicit Interview Lab run)
  - `analytics_events`: `3`
  - `voice_sessions`: `0` (as noted in [NEXTERAS_VOICE_MULTILINGUAL_REPORT.md](file:///d:/ai%20career%20intelligence%20autonomous%20system/docs/final/NEXTERAS_VOICE_MULTILINGUAL_REPORT.md), `S12` persisted via `conversations`/`conversation_messages`, while `N09` WebSocket `253`-char Hindi turn exited near test user cleanup)
- **User B Post-Rejection Safety (`user_b_submitted_after_m11_reject`):** `0`
- **Observed Distinct LangGraph `agent_events.node_name` Values (`14`):** `agent-approval-gate`, `agent-dedup-vector`, `agent-digilocker`, `agent-discovery`, `agent-eligibility`, `agent-interview-ai`, `agent-monitor`, `agent-nli-verifier`, `agent-playwright`, `agent-resume`, `agent-supervisor`, `agent-workflow-engine`, `human_approval_gate`, `playwright_runner`.
- **Visual Artifact Set (`16` Chromium screenshots):** Captured under `scratch/e2e_shots/01_register_honest_error.png` through `16_analytics_dashboard.png`.
