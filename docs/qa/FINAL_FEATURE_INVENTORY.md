# NexteRaS (Opportunity OS) — Final Comprehensive Feature Inventory

**Audit Baseline Commit:** `f387c6977a5a24fed3b2989aea9fff6b94a30469` -> **Final Audited & Verified HEAD:** `a6b8b6aaaa3de32b8edabaff3e4982c4fdb463c0` (`a6b8b6a` across all 7 permanent branches)  
**Production URLs:** `https://nexteras.terrafluxapp.xyz` (Vercel) | `https://api.nexteras.terrafluxapp.xyz` (Railway)  
**Audit Method:** Live authenticated Chrome browser testing (`demo.student@example.com`) + API/PostgreSQL/Supabase/Railway/Sentry/PostHog/n8n cross-verification + Immediate root-cause fixing + Automated monorepo/backend/ML regression suites.

---

## 1. Incomplete Functionality, Placeholder & Mock Data Code Scan

Codebase scan across `apps/web/src/`, `apps/api/app/`, `ml/src/`, and `infra/n8n/` (`TODO`, `FIXME`, `NotImplementedError`, `mockStore`, hardcoded metrics, copy drift):

| Location | Finding | Final Resolution / Classification | Rationale & Evidence |
|---|---|---|---|
| `apps/web/src/lib/mock-data/mockStore.ts` | Legacy filename; runtime holds only Zustand UI preferences (`userRole`, `activeLanguage`, `isVoiceAssistantOpen`, `isVoiceListening`) | Acceptable (legacy filename only) | `DashboardLayout.tsx` hydrates role/language from live PostgreSQL `GET /api/v1/users/me`. |
| `apps/web/src/lib/mock-data/{opportunities,students}.ts` | Static sample arrays | Deprecated (unused at runtime) | Only referenced in unit test `apps/web/tests/routes-and-adapters.test.js`. |
| `apps/web/src/components/agent-control/AgentEventStream.tsx` | Static `64 ms` latency, `100.0%` NLI score, `100.0%` readiness, static `IN PROGRESS` badge | **FIXED (`8e057ec` -> `b43d278`)** | Replaced with measured event-span latency (`10883 ms`), real `NLI Fact Grounding Score` (`0.0%`), real `Live Session Success` (`66.7%`), and dynamic workflow state (`COMPLETED`/`STANDBY`/`IDLE`). |
| `apps/web/src/components/agent-control/agentData.ts` & `AgentInspector.tsx` | Copy referenced `BGE Embeddings` & `LaTeX PDF generation`; idle cards showed `100%` success | **FIXED (`8e057ec` -> `b43d278`)** | Updated copy to `MiniLM Embeddings` & `ATS PDF & DOCX synthesis` (`format_ats_pdf_docx()`); idle 0-run agents show `—`. |
| `apps/web/src/components/landing/hero/{CampusHUD,RoleSwitcher}.tsx` | Stale `"7 Native Languages"` / `"7 regional languages"` copy | **FIXED (`768caf9` -> `a119bbc`)** | Updated copy to `9 Native Languages` / `9 regional languages`; verified in Chrome (`PUB-01`/`PUB-02`/`PUB-03`). |
| `apps/web/src/app/forgot-password/page.tsx` -> `/reset-password` | Recovery lacked in-app password form, `/reset-password`, scanner safety, and 6-digit OTP fallback | **FIXED (`ad30a3c`->`f5eba6d` / `031e78f`)** | Added `/settings#password-security`, `/reset-password`, inline 6-digit OTP, and Supabase `token_hash` template. |
| `apps/api/app/api/v1/router.py` (`X-Olostep-Secret`) | Header secret compared with `!=` instead of constant-time compare | **FIXED (`21d5573` -> `b43d278`)** | Updated to `hmac.compare_digest` constant-time comparison (`apps/api/app/api/v1/router.py`). |
| `apps/api/app/core/observability.py` | `capture_exception_safe(..., extra=...)` raised `TypeError` (`NEXTERAS-BACKEND-A`) | **FIXED (`21d5573` -> `b43d278`)** | Added safe optional `extra: dict[str, Any] | None = None` forwarding to Sentry scope; `0` new post-deploy Sentry crashes. |
| `apps/web/src/app/company/create/page.tsx` | Missing Student-role restriction banner / disabled button unlike `/company/{dashboard,candidates,applicants}` | **FIXED (`79bdd23` -> `a6b8b6a`)** | Added `useUserProfile().userRole !== "company"` banner, `Switch Workspace Role` link, and disabled `Publish to Ecosystem` button; verified `0` errors live. |
| `apps/api/app/agents/orchestrator.py` (`m07_credential_attestation`) | External DigiLocker/NAD bridge deferred (`university_verifications` active) | **DEFERRED BY DESIGN (`DEF-01`)** | Documented in `13_FUTURE_INTEGRATIONS.md` & `career-passport/page.tsx:604`. |
| `ml/src/ranking/supervised_pipeline.py` | GBDT ranker awaits `>= 500-1000` labeled real sessions; deterministic ranker active | **DEFERRED BY DESIGN (`DEF-02`)** | Refuses synthetic click fabrication (`ml/tests/test_ranking.py` `2/2`). |
| `apps/api/app/services/automation_outbox.py` (`whatsapp_urgent`) | Meta WABA token & templates not provisioned | **DEFERRED BY DESIGN (`DEF-03`)** | Email via Resend + In-App active channels. |
| `infra/n8n/workflows/WF-08` | Two-way Google Calendar OAuth sync deferred | **DEFERRED BY DESIGN (`DEF-04`)** | RFC 5545 `.ics` export active (`200 text/calendar`). |
| `apps/api/app/core/config.py` (`ENABLE_PRETRAINED_NLI`) | Pretrained DeBERTa disabled in live RAM-constrained API | **DEFERRED BY DESIGN (`DEF-05`)** | Fast lexical NLI fallback active (`50%` grounded / `1` rejected claim verified live). |

---

## 2. Complete Feature Inventory Table (`55` Checks)

### SYS. Production Infrastructure & Observability (`SYS-01`..`SYS-04`)
| ID | Feature | Platform / Service | Expected Behavior | Final Status | Actual Evidence |
|---|---|---|---|---|---|
| `SYS-01` | Vercel & Railway Deployments + `/health` & `/health/ready` | Vercel (`nexteras`), Railway (`nexteras-api`, `nexteras-worker`), FastAPI | Live on `a6b8b6a`; PostgreSQL & Redis healthy | `PASS` | `SENTRY_RELEASE="a6b8b6aaaa3de32b8edabaff3e4982c4fdb463c0"`; Railway `nexteras-api` (`de0cdf01...`) & `nexteras-worker` (`19c83380...`) `ACTIVE`; `/health` `200` & `/health/ready` `200` (`database: healthy`, `redis: healthy`) at `13:43:57Z` |
| `SYS-02` | Supabase Schema, Auth Providers, Redirects & Private Storage | Supabase (`bmaousfsdtqudvmbbhmb`) | `14` migrations, `38` tables, 4 OAuth/Email providers, private `5 MB` bucket | `PASS` | Verified `14` migrations (`20261123000001`–`20261201000001`), `38` tables (`200` opps), 4 providers, Site URL & `7` redirects, `resumes` Private (`5 MB`, `4` policies) |
| `SYS-03` | n8n Cloud Platform & Executions Health | `https://sanjusk.app.n8n.cloud` | Published workflows & healthy production executions | `PARTIAL` | Baseline `15/15` published; Phase 12 `101/1000` quota (`13` days), `#155`–`#179` `Success` (`84` prod, `3` early failures `3.6%`); Tab 12 redirected to `/signin` before checking current Workflows tab |
| `SYS-04` | Sentry & PostHog Observability Configuration | Sentry EU (`nexteras-frontend`/`backend`), PostHog (`781302`) | Events ingest cleanly with IP/PII scrubbing | `PASS` | `6` PostHog dashboards & live events (`$ip: null`); `0` new post-`b43d278` Sentry issues (`Authorization: "[Filtered]"`, `user.ip_address: null` on latest backend event) |

### A. Public Website & Landing (`PUB-01`..`PUB-09`)
| ID | Feature | Route / Component | Implemented? | Final Status | Actual Evidence |
|---|---|---|---|---|---|
| `PUB-01` | Landing Page & Narrative Chapters (`01`-`08`) | `/` (`HeroSection`, `UnifiedPlatformSection`, etc.) | Yes | `RETEST PASSED` | `a119bbc`: `#unified-platform`, lazy Spline iframe, `9 Native Languages`, `1434 <= 1440` width, `0` NexteRaS console/API errors |
| `PUB-02` | Landing Navbar Auth State, Persisted Language Selector & Mobile Drawer | `LandingNavbar.tsx`, `VoiceAISection.tsx` | Yes | `RETEST PASSED` | Shows `Settings` when authed; `en->hi->te` persisted across reload + VoiceAI i18n; `390x844` drawer (`7` chapters + `9` languages) `0` overflow |
| `PUB-03` | 3D Architectural Maquette, Perspective Switcher & Reset | `EcosystemCampus.tsx`, `CampusHUD.tsx` | Yes | `RETEST PASSED` | `Companies`, `Students`, and `Reset Overview` reset selection to `Central AI Intelligence Core` / `9 Native Languages`; `webglcontextlost` wired |
| `PUB-04`..`PUB-07` | Secondary Public Marketing Pages | `/about`, `/features`, `/how-it-works`, `/ai-agents` | Yes | `PASS` | Clean render, working CTAs, `<nav aria-label="Footer navigation">`, HTTP `200`, `0` console errors |
| `PUB-08` | Custom Branded 404 Route | `/audit-nonexistent-page` (`not-found.tsx`) | Yes | `RETEST PASSED` | HTTP `404` renders branded `not-found.tsx` with `LandingNavbar` and `/`, `/opportunities`, `/overview` links |
| `PUB-09` | Policy / Pricing Footer Scope | Footer nav (`Apache-2.0`) | N/A | `PASS` | Intentionally omits pricing/SaaS billing pages; Apache-2.0 footer navigation clean |

### B. Authentication & Session Security (`AUTH-01`..`AUTH-08`)
| ID | Feature | Route / Backend | Implemented? | Final Status | Actual Evidence |
|---|---|---|---|---|---|
| `AUTH-01` | Email Registration UI & Client Guard | `/register`, Supabase `signUp` | Yes | `PARTIAL` | Role tabs, toggle, 9 languages, `<8` char password block verified (`0` network calls); live new-user registration skipped per user preference |
| `AUTH-02` | Email OTP Sign-In & Replay Protection | `/login`, Supabase `signInWithOtp` / `verifyOtp` | Yes | `PASS` | `POST /otp` `200`, 60s cooldown, user OTP `000000` -> `/verify` `200` -> `/overview`, replay `403 otp_expired`, reload persisted |
| `AUTH-03` | Email + Password Sign-In & Logout | `/login`, `/settings`, Supabase `signOut` | Yes | `PASS` | Wrong password `400 invalid_credentials`, `POST /logout` `204`, user verified live password login into `/overview` |
| `AUTH-04` | Forgot Password, `/reset-password` & Recovery OTP | `/forgot-password`, `/reset-password`, `/auth/callback`, `/settings#password-security` | Yes | `RETEST PASSED` | `031e78f` + scanner-safe Supabase `TokenHash`/`Token` template; zero GET auto-verify; user confirmed end-to-end recovery |
| `AUTH-05`..`AUTH-07` | Google, GitHub & LinkedIn OIDC OAuth + Profile Linking | `/login`, `/auth/callback`, `GET /users/me` | Yes | `PASS` | All 3 real PKCE OAuth flows redirected `307->/overview`, linked to canonical user `00000000...` (`["email","google","github","linkedin_oidc"]`) |
| `AUTH-08` | Edge Route Protection, Open-Redirect Guard, CORS & API `401`/`403` | `middleware.ts`, `route-guard.ts`, `security.py`, `portals.py` | Yes | `PASS` | `15/15` SSR routes `307->/login`, `/login?next=//evil.com` safe, `3/3` callback errors safe, evil CORS `400`, `8/8` APIs `401`, student->company/university `403` |

### C. Authenticated Student Workspace, Resumes & Career Passport (`STU-01`..`STU-09`)
| ID | Feature | Route / API | Implemented? | Final Status | Actual Evidence |
|---|---|---|---|---|---|
| `STU-01` | Student Overview Dashboard | `/overview`, `GET /analytics/overview` | Yes | `PASS` | Live DB KPIs (`Welcome, sanjay`, `185->200` opps), `users/me` `200`, `canonical` `200`, `0` console errors |
| `STU-02` | Onboarding Wizard & Decimal CGPA Step 2 Guard | `/onboarding` | Yes | `RETEST PASSED` | `d24fb9e`: blank College blocked on Step 2; prefilled `"8.50"` + `"BVRIT"` advanced cleanly to Step 3 |
| `STU-03` | Career Passport CRUD, Auto-Provisioning & A11y | `/career-passport`, `StudentProfileRepository.ensure_for_user` | Yes | `PASS` | Fixed pre-profile `404` (`f3fe1c8`); `[AUDIT-TEST]` item persisted (`35%->50%`) & deleted (`50%->35%`); `#passport-category` a11y `0` issues (`5a8e981`) |
| `STU-04` | Resume Upload Validation, Private Storage & Auto Skill Sync | `/resume`, `POST /resumes/upload` | Yes | `RETEST PASSED` | `.exe` rejected (`422`); user `my_resume.pdf` (`1d4fc29f...`, `28422 B`, `0.819`) intact (`signedUrl` `200`); `b43d278` default `sync_to_profile=True` synced skills `45->60` without flag & cleaned up `204` |
| `STU-05` | Resume Generation from Career Passport | `/resume`, `POST /resumes/generate` | Yes | `PASS` | `POST /resumes/generate` `201` generated Master Resume directly from Canonical Career Passport (`B.Tech`, `8.50 CGPA`) |
| `STU-06` | Resume Editing, Versions, ATS Analysis, NLI Tailoring & Delete | `/resume`, `/analyze`, `/tailor`, `DELETE /resumes/{id}` | Yes | `RETEST PASSED` | `d24fb9e`: summary edit persisted across reload; ATS `80%`; NLI tailor `50%` rejected 1 unsupported claim; Delete `204` cleaned left `[]` |
| `STU-07` | Resume PDF & DOCX Binary Exports | `/resume`, `/pdf`, `/docx` | Yes | `RETEST PASSED` | PDF (`200`, `application/pdf`, `%PDF-1.3`, `1522 B`) and DOCX (`200`, `.docx`, `PK`, `36862 B`) verified cleanly |
| `STU-08` | Settings, Preferences, Language & Quiet Hours | `/settings`, `PUT /users/me/preferences` | Yes | `PASS` | `PATCH /canonical` `200`; `PUT /preferences` `200`; `quietHoursEnd` `7->8->7` persisted cleanly across hard reload |
| `STU-09` | Role Selection Status Badge, Verification Forms & Request History | `/role-selection`, `GET /users/me/role-requests` | Yes | `RETEST PASSED` | `f3fe1c8`: `Active Role: Student (verified)` badge + `/role-requests` `200`; Company & University verification modals accessible (`0` a11y/console errors) |

### D. Opportunities, ML Matching, Research & Watchtower (`OPP-01`..`OPP-06`)
| ID | Feature | Route / API | Implemented? | Final Status | Actual Evidence |
|---|---|---|---|---|---|
| `OPP-01` | Opportunities Catalog, Filter A11y, Env Query Init & Cursor Pagination | `/opportunities`, `GET /opportunities` | Yes | `RETEST PASSED` | `#filter-*` IDs (`0` a11y warnings), `Load More` (`60->120->180`, 0 dupes), Mumbai filter (`6`), `/opportunities?environment=simulation` shows `3` Sandbox cards |
| `OPP-02` | Semantic / Hybrid Discovery & Personalized Ranking | `/opportunities`, `POST /opportunities/discover` | Yes | `PASS` | Distinct semantic queries (`FastAPI Python` vs `React UI Tailwind`) returned distinctly ranked sets (`200`) |
| `OPP-03` | Live Web Research (`Olostep` + `Crustdata`) & Freshness Verification | `/opportunities`, `/research/discover`, `/verify-freshness` | Yes | `PASS` | `"AI Intern Hyderabad"` ingested `12` results/`9` new (`totalAccepted: 800->804`); freshness verified `15` checked/`10` active/`0` expired |
| `OPP-04` | Opportunity Detail, Eligibility, Save & `.ics` Calendar | `/opportunities/[id]`, `/eligibility/evaluate`, `/calendar.ics` | Yes | `RETEST PASSED` | `19bdda09...` explained eligibility (`32.5` for `2029` batch), Save toggled across reload, `Deadline TBD` still exported `.ics` (`200 text/calendar`) |
| `OPP-05` | Notifications Center & Olostep Watchtower Monitors | `/notifications`, `/watchtower/monitors` | Yes | `PASS` | Bell count (`2`), `.local` SSRF blocked (`422`), `[AUDIT-TEST]` monitor created (`201`), paused (`200`), deleted (`204`) cleanly |
| `OPP-06` | ML Health, Slim-API Degradation, Worker Runtime & Local ML Suite | `/api/v1/ml/*`, Railway `nexteras-worker`, `ml/` | Yes | `RETEST PASSED` | `5a8e981` + `a6b8b6a`: authed `/ml/health` `200 degraded_api_only`, `/extract-resume` `503` w/ CORS, unauthed `401`, worker `a6b8b6a` `ACTIVE`, `ml/.venv` `25/25 passed` |

### E. Gemini Voice AI, Copilot & Mock Interviews (`VOI-01`..`VOI-03`)
| ID | Feature | Route / API | Implemented? | Final Status | Actual Evidence |
|---|---|---|---|---|---|
| `VOI-01` | Voice Drawer, 9-Lang Localization & WS Ticket | `VoiceDrawer.tsx`, `/voice-ai`, `POST /voice/tickets` | Yes | `PARTIAL` | Hindi localization (`"इंडिक वॉइस कोपायलट"`) & `POST /voice/tickets` `200` (`ttlSeconds: 30`) passed; live mic `getUserMedia` + `WS /voice/stream` turn awaits user permission |
| `VOI-02` | Text AI Copilot Chat & Grounded Tool Calling (`M13`) | `/voice-ai`, `POST /ai/chat`, `GET /conversations` | Yes | `PASS` | `POST /ai/chat` `200` (`gemini-3-flash-preview`), invoked `3` tools (`get_career_passport`, `search_opportunities`, `check_eligibility`), persisted across reload |
| `VOI-03` | Mock Interview Studio & Rubric Feedback UI | `/interview`, `/interview/sessions` | Yes | `RETEST PASSED` | `5a8e981`: session `eebaf46c...` (`98.33/100`) persists & renders `Score`, `Summary`, `Strengths`, and `Next Improvements` cleanly with `0` console errors |

### F. Applications, Environment A/B, M11 Gate & Agent Control Center (`APP-01`..`APP-05`)
| ID | Feature | Route / API | Implemented? | Final Status | Actual Evidence |
|---|---|---|---|---|---|
| `APP-01` | Applications Tracker, Hydration, Packet Preview & Screenshot Labels | `/applications`, `GET /applications`, `GET /browser-logs` | Yes | `RETEST PASSED` | Fixed `limit=50` hydration bug (`b43d278`), added `Prepared Form Packet Preview`, `Execute Approved Submit`, and `Playwright Post-Submit Screenshot` label (`a6b8b6a`) |
| `APP-02` | Environment A Real Application Safety Boundary | `/opportunities/[id]`, `/agent-control-center`, `/applications` | Yes | `RETEST PASSED` | `403 real_external_submission_forbidden`, unpinned `full_pipeline` restricted to Env B, pinned Env A halts at `requires_manual_completion` (`approvalRequestId: null`) |
| `APP-03` | Environment B Fictional Sandbox Portals & Direct Submit | `/sandbox/companies`, `/sandbox/companies/[slug]`, `/sandbox/apply/[slug]` | Yes | `RETEST PASSED` | Fixed CGPA `9.20` prefill, `FormData` fallback, `#resume_id`/`#relocation_ok` (`b43d278`); submitted across all 3 partners (`NX-SBX-2E1A39BE`, `NX-SBX-2B2BB338`, `NX-SBX-9755FC7C`) |
| `APP-04` | Full Autonomous LangGraph `M01`–`M14` + `M11` Interrupt + Headless Playwright | `/agents/runs`, `/approvals/{id}/decision`, `/execute-approved`, Chromium | Yes | `RETEST PASSED` | `Dockerfile.api` Chromium (`b43d278`) + fallback field fill (`a6b8b6a`); Nalanda `af0df781...` pre-submit -> `Approve & Resume Agent` -> `8e21f2a4...` (`NX-SBX-2B2BB338`); Kaveri `517bfcea...` (`NX-SBX-9755FC7C`, `1280x720`) |
| `APP-05` | Agent Control Center UI, A11y & Live Telemetry Integrity | `/agent-control-center` (`AgentEventStream`, `AgentInspector`, `AgentCommandBar`) | Yes | `RETEST PASSED` | Fixed `#agent-search-input`/`#agent-command-input`, `MiniLM`/`ATS PDF & DOCX` copy, amber `API ONLY (DEGRADED)`, real latency/success/NLI metrics, dynamic workflows, idle `—` (`b43d278`) |

### G. n8n Cloud Automation, Email & Observability (`AUT-01`, `AUT-02`, `OBS-01`, `OBS-02`)
| ID | Feature | Route / System | Implemented? | Final Status | Actual Evidence |
|---|---|---|---|---|---|
| `AUT-01` | n8n Cloud Workflows (`WF-00a`–`WF-10`, 15 workflows) & Outbox Dispatch | `sanjusk.app.n8n.cloud`, `infra/n8n/workflows/*.json`, ARQ outbox | Yes | `PARTIAL` | `#155`–`#179` (`WF-00a`, `02`, `04`, `05`, `06a`, `06b`, `07`, `10`) `Success` (`84` prod, `3` early failures `3.6%`, `101/1000` quota); Tab 12 `/signin` redirect blocked viewing `Workflows` tab / `BUG-013` cloud re-sync |
| `AUT-02` | Email Delivery (Resend), Unsubscribe & Quiet Hours | Resend, `/preferences/unsubscribe`, `/settings` | Yes | `PASS` | Resend OTP/recovery emails delivered & confirmed; `/preferences/unsubscribe` invalid `400` / missing `422`; `quietHoursEnd` `7->8->7` persisted `200` + reload |
| `OBS-01` | Analytics Dashboard & PostHog Event Ingestion | `/analytics`, `https://us.posthog.com/project/781302` | Yes | `PASS` | `/analytics` `200` (`totalOpportunities: 200`, `totalApplications: 3`, `0` errors); PostHog `6` dashboards + live workflow/sandbox events with `$ip: null` & zero PII |
| `OBS-02` | Sentry Error Monitoring & PII Scrubbing | Sentry (`nexteras-frontend`, `nexteras-backend`) | Yes | `PASS` | `0` new post-`b43d278` Sentry issues across both projects; `Authorization: "[Filtered]"` & `user.ip_address: null` on latest backend event (`1` Dec-01 historical IP event) |

### H. Company & University Portals (`PRT-01`, `PRT-02`)
| ID | Feature | Route / API | Implemented? | Final Status | Actual Evidence |
|---|---|---|---|---|---|
| `PRT-01` | Company Portal RBAC & Creation Guard (`/company/*`) | `/company/{dashboard,create,candidates,applicants}` | Yes | `PARTIAL` (Student guard `RETEST PASSED` on `a6b8b6a`; Company-role write untested) | All 4 routes block students (`403` + UI role banner; `/company/create` CTA disabled on `a6b8b6a` w/ `0` errors); positive Company CRUD requires verified Company account |
| `PRT-02` | University Portal RBAC & Verification Guard (`/university/*`) | `/university/{dashboard,students,verification}` | Yes | `PARTIAL` (Student guard `PASS`; University-role write untested) | All 3 routes return `403` + role banners (`0` uncaught errors, `0` a11y issues); positive verification mutations require verified University account |

### I. Intentionally Deferred Features (`DEF-01`..`DEF-05`)
| ID | Feature | Location | Reason Deferred |
|---|---|---|---|
| `DEF-01` | DigiLocker / NAD Cryptographic Credential Pull (`M07`) | `apps/api/app/agents/orchestrator.py`, `career-passport/page.tsx:604` | Institutional `university_verifications` active for v1; external DigiLocker bridge deferred. |
| `DEF-02` | Supervised GBDT Opportunity Ranker (`LightGBM`/`XGBoost`) | `ml/src/ranking/supervised_pipeline.py` | Requires `500-1000` labeled real student sessions; active `DeterministicOpportunityRanker` avoids synthetic click bias. |
| `DEF-03` | WhatsApp Business Cloud Urgent Alerts | `apps/api/app/services/automation_outbox.py`, `/settings` | Meta WABA token & approved templates not provisioned; Resend Email + In-App active channels. |
| `DEF-04` | Two-Way Google Calendar OAuth Sync (`WF-08`) | `infra/n8n/workflows/WF-08` | RFC 5545 `.ics` download active (`200 text/calendar`) without Google OAuth verification. |
| `DEF-05` | Production Pretrained DeBERTa NLI (`ENABLE_PRETRAINED_NLI=False`) | `apps/api/app/core/config.py`, `ml/src/verification` | Active API uses fast `LexicalConsistencyFallbackBackend` inside Railway RAM budget. |
