# Experiment No. 1

# Development of Problem Statement

**System:** NexteRaS (*"The Upcoming Era."* — AI Career Intelligence & Autonomous Application Operating System; Monorepo: `opportunity-os`)  
**Team:** `SyNtRax` (`Sanjay [Leader]`, `Nikhil`, `Ramaraju`, `Ravi`, `Akshaya`)  
**Institution:** B.V. Raju Institute of Technology (BVRIT), Narsapur  
**Live Deployment:** `https://nexteras.terrafluxapp.xyz` (Web) | `https://api.nexteras.terrafluxapp.xyz` (API)  
**Version / Date:** 1.0 | 04-Dec-2026

---

## 1. Introduction

**NexteRaS** (*The Upcoming Era.*, internal workspace slug `opportunity-os`) is a multi-tenant, multilingual, voice-first AI Career Operating System developed to transform how Indian college students discover verified career opportunities, construct structured professional identities, tailor grounded application artifacts, practice technical interviews, and safely manage portal submissions through supervised multi-agent automation.

Across Indian higher-education campuses—particularly non-metropolitan institutions, first-year undergraduates, and students more fluent in regional Indian languages than formal corporate English—the transition from academic coursework to internships, research fellowships, hackathons, and entry-level roles remains fragmented and inequitable. Opportunities are scattered across company websites, university circulars, messaging groups, and third-party aggregators without unified eligibility filtering, authentic link verification, or accessible guidance for students who have never written an ATS-compliant resume.

The implemented NexteRaS platform provides an integrated digital operating ecosystem uniting:
- A **Student Career OS** (`apps/web`, Next.js 15 / React 19 with an interactive 3D Three.js architectural campus maquette and 9-language selector supporting English, Hindi, Telugu, Tamil, Kannada, Malayalam, Bengali, Marathi, and Gujarati).
- A **Multilingual Gemini Voice & Tool-Calling Copilot** (`M13` WebSocket live PCM audio relay + 9-tool grounded REST chat).
- A **Canonical Career Passport & ATS Resume Studio** backed by private object storage, automated PDF/DOCX extraction and skill synchronization, deterministic ATS scoring, NLI-verified opportunity tailoring, and binary PDF/DOCX export.
- An **Autonomous Discovery & Intelligence Pipeline** combining live web search/crawl/monitoring (`Olostep`), corporate firmographics (`Crustdata`), semantic `384-d` `pgvector` matching (`minilm-nexteras-v1` / `paraphrase-multilingual-MiniLM-L12-v2`), and zero-hallucination deterministic eligibility verification (`M06`).
- A **LangGraph Multi-Agent Orchestrator (`M01`–`M14`)** with PostgreSQL checkpointing (`PostgresSaver`), live **Agent Control Center** telemetry, strict **`M11` Human-in-the-Loop approval interrupts**, strict isolation blocking automated submission on real external sites (**Environment A**), and controlled Chromium Playwright portal execution on allowlisted **Environment B Sandbox** simulation portals (`Deccan Robotics & Edge Systems`, `Nalanda AI & FinOps Labs`, `Kaveri Cloud Labs`).
- **Role-Isolated Recruiter, Institutional & Admin Portals** providing corporate verification with Indian statutory format checks (`MCA21 CIN`, `GSTIN`, `MSME Udyam`), an Admin Verification Review Desk (`/admin/verifications`), and a tenant-isolated **University Placement Cell Portal** (seeded for B.V. Raju Institute of Technology) governed by explicit opt-in student data-sharing consent and audit logs.
- **Event-Driven Background Automation** built on Redis + ARQ workers, a transactional PostgreSQL outbox with HMAC-SHA256 webhook signatures, `15` published **n8n Cloud** workflows (`WF-00a`–`WF-10`), and custom-domain **Resend** email + RFC 5545 `.ics` calendar notifications respecting DPDP quiet hours and RFC 8058 one-click unsubscribe.

---

## 2. Existing System

In the prevailing campus placement and student job-search environment, opportunity management and career preparation rely on disconnected manual tools and ad-hoc communication channels:

1. **Fragmented Opportunity Dissemination:** Placement cells circulate internship and drive notices via WhatsApp groups, email forwards, spreadsheets, noticeboards, and disparate external URLs, forcing students to manually check dozens of websites each week.
2. **Static English-Only Resume Preparation:** Students create resumes manually in word processors or static templates without structured skill taxonomies, quantitative impact framing, or systematic validation against target job descriptions.
3. **Manual Eligibility Checking:** Students and placement coordinators inspect eligibility criteria (CGPA/percentage conversion, graduation batch, branch/degree aliases, active backlogs, location preferences) by hand from PDFs and external web pages.
4. **Repetitive Unassisted Portal Forms:** For every internship or campus drive, students re-enter identical academic, contact, project, and questionnaire data across third-party ATS forms without persistent application memory, deadline escalation alerts, or audit logs.
5. **Unstructured Recruiter & Campus Tracking:** Companies post opportunities on siloed forms without unified statutory verification metadata or evidence custody, while university placement coordinators maintain placement rosters manually in spreadsheets lacking student-controlled privacy consent boundaries or tamper-evident audit logs.

---

## 3. Problems in the Existing System

An end-to-end technical and user-journey audit of current student, recruiter, and campus placement workflows identifies the following major problems:

- **Information Fragmentation and Missed Deadlines:** Important internship, fellowship, hackathon, and placement deadlines buried across messaging threads and external pages are frequently missed without centralized calendars or deadline escalations.
- **Exclusion of Regional-Language and Early-Year Students:** Students without pre-existing English resumes or technical writing fluency—especially first-year learners and rural/semi-urban cohorts—struggle to articulate projects and navigate English-only career portals.
- **Expired, Duplicated, and Unverified Listings:** Third-party aggregators accumulate stale `404`/`410` postings, scraped duplicates, and unverified recruiters with no live link-freshness sweeps or firmographic context.
- **Opaque Eligibility Rejections:** Students apply blindly to roles whose batch, CGPA, branch, or active-backlog constraints disqualify them, wasting effort without actionable skill-gap explanations.
- **Resume Hallucination and Generic Un-Tailored Applications:** Sending one static resume hurts ATS alignment, whereas naive generative AI prompts risk fabricating unverified experience or metrics not backed by student records.
- **Manual Repetitive Form Entry and Unsafe Automation Risks:** Filling recurring application forms is tedious, yet naive autonomous bots risk submitting unapproved applications, leaking portal passwords, triggering CAPTCHA/anti-bot violations, or losing student consent.
- **Insecure Recovery & Notification Gaps:** Institutional email link scanners (such as `@bvrit.ac.in` security prefetchers) can inadvertently consume single-use password-reset URLs during `GET` prefetching; furthermore, automated alerts often lack DPDP opt-out controls and late-night quiet hours.
- **Lack of Institutional Consent Governance & Recruiter Trust Verification:** Placement cells need cohort readiness visibility without indiscriminate bulk access to private student resumes/contact details, and campuses require structured corporate verification (`CIN`, `GSTIN`, `Udyam`, domain ownership, supporting documents) before untrusted external organizations publish roles.

---

## 4. Proposed System

The proposed **NexteRaS (Opportunity OS)** platform replaces fragmented manual career workflows with a centralized, multi-tenant, safety-first AI operating system structured around a continuous 9-stage student lifecycle (**Discover → Understand → Match → Prepare → Approve → Apply → Verify → Monitor → Improve**):

- **Multilingual Voice & Conversational Career Onboarding:** Students interact via voice (`Gemini 2.5 Flash Native Audio` WebSocket stream over single-use 30-second Redis tickets) or text copilot (`Gemini 3 Flash Preview` with 9 grounded tool declarations) across `9` Indian languages (`en`, `hi`, `te`, `ta`, `kn`, `ml`, `bn`, `mr`, `gu`) to build a structured Canonical Career Passport directly from dialogue or resume upload.
- **Database-Enforced Student Readiness & Resume Intelligence:** A 5-step server-enforced onboarding wizard populates student academics and optional institutional placement consent. Uploaded `.pdf`/`.docx`/`.txt` resumes are stored in a private Supabase `resumes` bucket (`5 MB` limit, SHA-256 deduplication, RLS-protected signed URLs), parsed cleanly via PyMuPDF/`python-docx`/rule extraction, automatically merged into canonical profile skills, scored for ATS fit, tailored with NLI verification (`LexicalConsistencyFallbackBackend` in live slim API; `cross-encoder/nli-deberta-v3-small` verified offline in `ml/`), and exported as valid `.pdf` and `.docx` documents.
- **Autonomous Discovery & Deterministic Matching Engine:** Olostep search/scrape/freshness checks and Crustdata firmographics populate PostgreSQL 17 with `384-d` HNSW `pgvector` embeddings computed asynchronously by the `nexteras-worker` ARQ service (`minilm-nexteras-v1` / `all-MiniLM-L6-v2` + `paraphrase-multilingual-MiniLM-L12-v2`). A deterministic rule engine evaluates hard eligibility (`exact_outcome_accuracy = 1.0`, `false_eligible_rate = 0.0` on offline tests) alongside a 6-factor constrained ranker before displaying matched skills and skill gaps.
- **LangGraph Orchestration & Strict Human-in-the-Loop Isolation:** An `11`-node LangGraph `StateGraph` (`M01`–`M14`) backed by PostgreSQL `PostgresSaver` executes discovery, passport hydration, eligibility, NLI resume tailoring, and Playwright DOM preparation. Execution strictly enforces a two-environment safety model: **Environment A** (real external portals) prohibits automated submission (`HTTP 403 real_external_submission_forbidden` and manual handoff), whereas **Environment B** (allowlisted Sandbox partners `Deccan Robotics`, `Nalanda AI`, and `Kaveri Cloud`) captures pre-submit DOM screenshots and freezes at node **`M11` (`langgraph.types.interrupt()`)** until an authenticated human student explicitly clicks **Approve**, **Approve & Resume Agent**, or **Reject**—generating `NX-SBX-*` confirmation receipts and post-submit screenshots without ever bypassing CAPTCHAs or storing third-party passwords.
- **AI Mock Interview & Interactive Analytics:** Agent `M14` runs role-tailored multilingual mock interview sessions returning structured rubrics (`Score`, `Summary`, `Strengths`, `Next Improvements`) while Three.js 3D campus views and `/analytics` chart application funnels, top locations, and skill demand.
- **Verified Company, University Governance & n8n Outbox Automation:** Post-audit extensions (`30321c2`, `04f4013`) add Company Entity Verification (`/company/verification`) with Indian legal identifier format validation and private `company-documents` uploads reviewed at `/admin/verifications`, plus BVRIT tenant-isolated University Placement dashboards (`/university/*`) gated by student `consent_scope`. Background ARQ crons (`6` schedules) dispatch HMAC-SHA256 signed events through a PostgreSQL transactional outbox to `15` published **n8n Cloud** workflows (`WF-00a`–`WF-10`) and **Resend** SMTP (`notifications@mail.nexteras.terrafluxapp.xyz`), enforcing `22:00–07:00 IST` quiet hours and RFC 8058 unsubscribe.

---

## 5. Objectives

The primary objectives of NexteRaS are:

- To empower Indian students—especially early-year undergraduates and regional-language speakers—to build structured Career Passports and ATS-ready resumes through multilingual voice or text interaction.
- To automate continuous opportunity discovery, deduplication, link-freshness validation, and company firmographic enrichment while preserving full source URL provenance.
- To provide explainable, zero-hallucination eligibility evaluation and semantic matching that clearly communicate matched criteria and missing skill gaps before application.
- To synthesize tailored, NLI-checked resumes in downloadable `.pdf` and `.docx` formats grounded strictly in verified Career Passport facts.
- To orchestrate complex multi-agent research, preparation, and form-mapping pipelines safely under mandatory `M11` human-in-the-loop approval and strict Environment A vs. Environment B safety boundaries.
- To eliminate missed placement and internship deadlines through SSRF-guarded company Watchtower monitors, downloadable `.ics` calendar files, and consent-aware n8n + Resend email/in-app notifications.
- To enable AI-driven multilingual mock interview practice with rubric scoring (`Score`, `Summary`, `Strengths`, `Next Improvements`) for continuous skill improvement.
- To establish auditable corporate verification workflows (with MCA21 CIN, GSTIN, Udyam format checks and admin review) and consent-scoped university placement governance (`BVRIT`) without exposing sensitive personal student data.

---

## 6. Scope of the Project

The NexteRaS platform is designed for Indian higher-education students, college placement departments (configured initially for B.V. Raju Institute of Technology), hiring organizations, and platform verification administrators requiring an auditable end-to-end career execution platform. The implemented project encompasses `38` built Next.js App Router frontend routes (`apps/web`, plus `not-found.tsx`), `132` FastAPI HTTP/WebSocket endpoint handlers (`apps/api`), `15` PostgreSQL/pgvector migrations (`40` public SQL tables across the `a6b8b6a` baseline and `04f4013` governance additions, plus `3` RLS-hardened LangGraph checkpoint tables and `2` private Supabase Storage buckets), `6` registered ML/deterministic engines (`ml/`), `11` compiled LangGraph nodes (`M01`–`M14`), `10` ARQ background tasks with `6` cron schedules, `15` n8n Cloud workflow blueprints, custom Resend SMTP delivery (`mail.nexteras.terrafluxapp.xyz`), and PII-scrubbed observability across Sentry EU and PostHog US.

The following external integrations and high-volume capabilities remain outside the automated execution scope of the current v1.0 production version and are explicitly tracked as deferred or planned integrations:
- **Real External Portal Auto-Submission (Environment A):** Autonomous form submission on live third-party company portals, CAPTCHA/Turnstile solving, MFA bypass, and storing third-party portal credentials are strictly excluded by design.
- **External Academic Registry Pull (`DEF-01`):** Direct OAuth2 integration with DigiLocker / National Academic Depository (NAD) / API Setu is deferred; institutional attestation uses internal `university_verifications`.
- **Supervised Clickstream GBDT Ranking (`DEF-02`):** Supervised `LightGBM`/`XGBoost` ranking awaits `500–1,000` real labeled student sessions rather than synthetic click fabrication.
- **WhatsApp Business Cloud Delivery (`DEF-03`):** User preference toggles exist, while Meta WABA provisioning and approved templates are deferred; notifications deliver via Resend Email and In-App alerts.
- **Two-Way Google Calendar OAuth Sync (`DEF-04`):** Calendar scheduling uses downloadable RFC 5545 `.ics` files rather than bidirectional Google Calendar OAuth sync.
- **Synchronous Live API DeBERTa Inference (`DEF-05`) & External Corporate Registries:** Pretrained DeBERTa runs offline while the slim Railway API executes fast lexical NLI checks; automated external lookups against live MCA21, GSTN, MSME Udyam, corporate DNS KYC, and dynamic company trust scoring remain planned future integrations behind manual Admin review (`/admin/verifications`).

---

## 7. Stakeholders

The stakeholders involved in the NexteRaS ecosystem are:

- **Students (Primary End Users):** Undergraduate and graduate learners (including regional-language speakers and early-year students) who create Career Passports, manage resumes, evaluate opportunities, approve or trigger Sandbox/manual applications, practice interviews, and configure notification and university-sharing consent.
- **University Placement Officers & Institutional Administrators (e.g., BVRIT):** Authorized campus placement coordinators who monitor consented student readiness, oversee branch/batch application funnels, attest internal academic credentials, and review access audit logs.
- **Company Recruiters & Hiring Representatives:** Employer users who register organizations, submit corporate legal identifiers (`CIN`, `GSTIN`, `Udyam`) and supporting evidence documents for verification, publish vetted opportunities once `VERIFIED`, inspect anonymized/consented candidates, and advance applicant statuses.
- **Platform Administrators (Verification Desk):** Trusted administrators who audit corporate verification dossiers, inspect private evidence via signed URLs, and issue status decisions (`UNDER_REVIEW`, `VERIFIED`, `REJECTED`, `NEEDS_MORE_INFORMATION`) logged in `company_verification_audit_logs`.
- **Software Development, ML & QA Team (`Team SyNtRax`):** Student engineering team (`Sanjay [Leader]`, `Nikhil`, `Ramaraju`, `Ravi`, `Akshaya`) responsible for frontend, backend, database, ML modeling, LangGraph/Playwright automation, n8n workflows, deployment, and continuous QA auditing.
- **External Intelligence, Cloud & Communication Providers:** Managed platform providers powering runtime execution (`Vercel`, `Railway`, `Supabase`, `Google Gemini`, `Olostep`, `Crustdata`, `n8n Cloud`, `Resend`, `Sentry`, `PostHog`, `Gen.xyz`).

---

## 8. Assumptions

The architecture, operation, and verification of NexteRaS rely on the following assumptions:

- Users possess internet connectivity and a modern standards-compliant web browser (Chrome, Edge, Safari, or Firefox on desktop, tablet, or mobile viewports `360px`–`1440px`).
- Live voice streaming (`VOI-01`) requires user-granted browser microphone permission (`getUserMedia`) and WebGL hardware/software support for the optional desktop 3D campus canvas (`< 1024px` falls back cleanly without blocking navigation).
- Third-party cloud platforms (`Supabase Auth/PostgreSQL/Storage`, `Google Gemini`, `Olostep`, `Crustdata`, `Resend`, `n8n Cloud`) operate within provisioned API quotas and trial/tier limits; temporary upstream unavailability triggers deterministic fallback paths where designed.
- Students supply truthful academic records, skills, and project histories in their Career Passport and upload valid non-malicious files (`<= 5 MB`) within allowed MIME types.
- Company and University representatives use valid institutional/corporate domains and authentic registration documentation when requesting elevated workspace access.

---

## 9. Constraints

The design, deployment, and execution of NexteRaS operate under the following strict constraints:

- **Ethical Automation & Anti-Bypass Boundary:** The autonomous system shall never bypass CAPTCHAs, Cloudflare Turnstile, MFA challenges, or anti-bot walls, shall never store plaintext third-party portal credentials, and shall strictly block (`HTTP 403`) autonomous submissions on real external Environment A URLs.
- **Mandatory Human-in-the-Loop Gate (`M11`):** Every autonomous Sandbox application workflow must freeze via `langgraph.types.interrupt()` until an authenticated human student explicitly approves submission; internal webhook/n8n callbacks attempting approval are strictly rejected (`HTTP 403 urn:problem:m11_boundary_violation`).
- **Compute & Memory Separation Constraints:** The live API container (`nexteras-api`) runs without heavy `torch`/`DeBERTa` dependencies (`ENABLE_PRETRAINED_NLI=False`) to remain within Railway container RAM budgets, offloading full PyTorch vector encoding (`minilm-nexteras-v1`) to `nexteras-worker` and local offline ML evaluation (`ml/.venv`).
- **Database, Security & Tenant Isolation Constraints:** All data access enforces PostgreSQL Row-Level Security (`RLS`), column-level update revocations, private Storage buckets with signed URLs, SSRF public-URL validation, constant-time secret comparison (`hmac.compare_digest`), and DPDP consent/quiet-hours filtering (`22:00–07:00 IST`). Because hosted Supabase runs on the Free Plan without automatic platform backups, logical `pg_dump` backups are mandatory prior to production schema migrations.
- **Browser Scan & Privacy Constraints:** Email recovery links must resist pre-consumption by institutional `GET` link scanners via `token_hash` confirmation (`POST`) + 6-digit OTP fallback, and Sentry/PostHog telemetry must strip user IPs, auth tokens, and inline email addresses.
- **Verification & Operational Boundaries:** Post-`a6b8b6a` modules (`30321c2` onboarding enforcement; `04f4013` Company verification, Admin review desk, and BVRIT University consent isolation), live user microphone turnaround (`VOI-01`), live new-user registration (`AUTH-01`), positive multi-role portal writes (`PRT-01`/`PRT-02`), and n8n Tab 12 cloud re-sync verification remain constrained to pending manual/role-account verification.

---

## 10. Expected Outcome

Following implementation, multi-layer integration testing, and live production deployment, NexteRaS achieves and supports the following verified and expected outcomes:

- **End-to-End Student Career Execution:** Students can sign in via Email OTP, Password, or PKCE Google/GitHub/LinkedIn OAuth, complete 5-step server-backed onboarding, maintain a Canonical Career Passport, sync skills automatically from uploaded PDF/DOCX resumes (`0.819` extraction confidence verified on `my_resume.pdf`), generate ATS resumes (`80%` ATS score observed), tailor NLI-checked content rejecting unsupported claims, and download valid `.pdf` and `.docx` resumes.
- **Explainable Matching & Research Intelligence:** Indexed listings (`200` active opportunities across Env A & Env B in audited DB), live Olostep discovery + freshness checks (`9` new jobs ingested live; `15` checked with `0` stale), Crustdata enrichment, and `384-d` MiniLM semantic matching (`Recall@1` improved from `0.7917` pretrained to `1.0000` on 24 synthetic test queries in `ml/.venv`) pair with `100%`-traceable deterministic eligibility evaluation.
- **Supervised Autonomous Portal Execution & Safety:** LangGraph `M01`–`M14` workflows pause deterministically at the `M11` approval gate with `Prepared Form Packet Preview` and pre-submit Playwright Chromium screenshots, while approved Sandbox submissions across all `3` allowlisted Environment B partners (`Deccan Robotics` `NX-SBX-2E1A39BE`, `Nalanda AI` `NX-SBX-2B2BB338`, `Kaveri Cloud` `NX-SBX-9755FC7C`) persist confirmation receipts and post-submit screenshots alongside zero automated Env A submissions.
- **Multilingual Assistance & Interview Readiness:** The `VoiceDrawer` renders across `9` Indian languages with `30s` Redis WebSocket tickets, Gemini `3-flash-preview` executes live multi-tool queries (`/ai/chat`), and Mock Interview `M14` persists multi-turn rubrics (`Score`, `Summary`, `Strengths`, `Next Improvements`, `98.33/100` observed).
- **Reliable Event Automation, Institutional Governance & Production Quality:** ARQ crons dispatch HMAC-SHA256 webhooks cleanly (`0` dead-letter events on `ops-health-audit`), `15` n8n Cloud workflows drive Resend emails and `.ics` calendar exports (`#155`–`#179` observed succeeding live), Sentry EU/PostHog US enforce PII & IP scrubbing with `0` post-fix production crashes, and Company/Admin/BVRIT governance modules (`04f4013`) provide structured organizational accountability across the campus ecosystem.

— End of Document —
