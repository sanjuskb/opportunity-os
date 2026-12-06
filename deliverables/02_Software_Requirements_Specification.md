# Software Requirements Specification
## (SRS Document)
### NexteRaS (*Opportunity OS*) — AI Career Intelligence & Autonomous Employability System
**Version 1.0**  
*Prepared for Engineering, Verification & B.Tech Software Engineering / 41st IEC Evaluation*  
**Team `SyNtRax`** (`Sanjay [Leader]`, `Nikhil`, `Ramaraju`, `Ravi`, `Akshaya`) — B.V. Raju Institute of Technology (BVRIT)

---

## Document Control

| Version | Date | Description |
| :--- | :--- | :--- |
| 1.0 | 04-Dec-2026 | Comprehensive SRS synthesized from all 46 audited files in `docs/qa/`, 15 Supabase migrations, 38 built Next.js routes, and 132 FastAPI handlers (`a6b8b6a` verified baseline through `04f4013` HEAD). |

---

## Table of Contents

- [Document Control](#document-control)
- [1. Introduction](#1-introduction)
  - [1.1 Purpose](#11-purpose)
  - [1.2 Scope](#12-scope)
  - [1.3 Definitions, Acronyms, and Abbreviations](#13-definitions-acronyms-and-abbreviations)
  - [1.4 References](#14-references)
  - [1.5 Overview](#15-overview)
- [2. Overall Description](#2-overall-description)
  - [2.1 Product Perspective](#21-product-perspective)
  - [2.2 Product Functions](#22-product-functions)
  - [2.3 User Classes and Characteristics](#23-user-classes-and-characteristics)
  - [2.4 Operating Environment](#24-operating-environment)
  - [2.5 Design and Implementation Constraints](#25-design-and-implementation-constraints)
  - [2.6 Assumptions and Dependencies](#26-assumptions-and-dependencies)
- [3. Specific Requirements](#3-specific-requirements)
  - [3.1 Functional Requirements (`FR-1` to `FR-20`)](#31-functional-requirements)
  - [3.2 Non-Functional Requirements (`NFR-1` to `NFR-7`)](#32-non-functional-requirements)
- [4. External Interface Requirements](#4-external-interface-requirements)
  - [4.1 User Interfaces](#41-user-interfaces)
  - [4.2 Hardware Interfaces](#42-hardware-interfaces)
  - [4.3 Software Interfaces](#43-software-interfaces)
  - [4.4 Communications Interfaces](#44-communications-interfaces)
- [5. Use Case Summary](#5-use-case-summary)

---

## 1. Introduction

### 1.1 Purpose

This Software Requirements Specification (SRS) defines the complete functional, non-functional, security, safety, external interface, and use-case requirements for **NexteRaS** (*The Upcoming Era.*, monorepo slug `opportunity-os`), a multilingual, voice-first AI Career Operating System. This specification serves as the single authoritative reference for the development team (`Team SyNtRax`), faculty evaluators, industry reviewers, and quality assurance engineers, capturing every implemented subsystem across the frontend (`apps/web`), backend (`apps/api`), database (`supabase/migrations`), ML pipelines (`ml/`), and cloud automation (`infra/n8n/workflows`), along with explicitly classified verification statuses and deferred boundaries.

### 1.2 Scope

**NexteRaS** enables four primary human user groups — **Students**, **Company Recruiters**, **University Placement Administrators (seeded for B.V. Raju Institute of Technology)**, and **Platform Verification Administrators** — alongside authenticated internal background workers (`ARQ` + `n8n Cloud`) to operate on a unified, row-level-secured career platform. The system provides:
- Public product discovery with a 3D Three.js interactive architectural maquette, Spline visual showcase, and 9-language persistence.
- Multi-provider authentication (Email 6-digit OTP, Password, scanner-safe Password Recovery, Google, GitHub, and LinkedIn OIDC PKCE) with fail-closed SSR edge protection and enforced database onboarding (`30321c2`).
- Multilingual voice streaming (`16 kHz / 24 kHz` PCM WebSocket over single-use 30-second Redis tickets) and grounded 9-tool AI Copilot chat (`Gemini 2.5/3`).
- Structured Canonical Career Passport management, auto-provisioning, and academic education tracking.
- Private resume storage (`resumes` bucket), hybrid extraction with auto skill sync, passport-to-resume generation, ATS scoring, NLI-checked tailoring, and binary `.pdf`/`.docx` export.
- Autonomous opportunity discovery (`Olostep`), firmographic enrichment (`Crustdata`), semantic `pgvector` matching (`384-d` HNSW `minilm-nexteras-v1`), link-freshness sweeps, and deterministic hard-rule eligibility verification (`M06`).
- Cyclic multi-agent LangGraph orchestration (`M01`–`M14`, 11 compiled nodes, `PostgresSaver`), live Agent Control Center telemetry, mandatory `M11` Human-in-the-Loop approval gates, Environment A (manual external protection) vs. Environment B (Headless Chromium Playwright Sandbox execution with `NX-SBX-*` confirmation receipts and screenshots).
- AI Mock Interview Simulator (`M14`), student Market Analytics, SSRF-guarded Company Watchtower monitors, and downloadable `.ics` calendars.
- Corporate verification (`MCA21 CIN`, `GSTIN`, `MSME Udyam`, private `company-documents` bucket), Admin review desk (`/admin/verifications`), and consent-scoped University Placement governance (`BVRIT` tenant isolation, `/university/*`).
- Asynchronous ARQ job execution, PostgreSQL transactional outbox dispatch (HMAC-SHA256), `15` n8n Cloud workflows (`WF-00a`–`WF-10`), custom Resend SMTP email alerts honoring DPDP quiet hours and RFC 8058 unsubscribe, and IP-scrubbed Sentry EU / PostHog US observability.

### 1.3 Definitions, Acronyms, and Abbreviations

| Term | Definition |
| :--- | :--- |
| **SRS** | Software Requirements Specification |
| **OS / NexteRaS** | Opportunity Operating System — branded publicly as *NexteRaS: The Upcoming Era.* |
| **UI / ACC** | User Interface / Agent Control Center (`/agent-control-center`) |
| **API / DTO** | Application Programming Interface / Data Transfer Object (`CamelModel` / `StrictCamelModel`) |
| **OTP / PKCE / OIDC** | One-Time Password / Proof Key for Code Exchange (`S256`) / OpenID Connect |
| **RLS** | PostgreSQL Row-Level Security |
| **pgvector / HNSW** | PostgreSQL vector extension and Hierarchical Navigable Small World approximate nearest-neighbor index (`384-d` cosine) |
| **ATS / NLI** | Applicant Tracking System / Natural Language Inference (`supported`, `contradicted`, `insufficient_evidence`) |
| **M01–M14** | The 14 specialized NexteRaS AI agent roles orchestrated across 11 compiled LangGraph nodes + M13 out-of-graph Copilot |
| **M11 Gate** | Mandatory Human-in-the-Loop `langgraph.types.interrupt()` freeze prior to any autonomous Sandbox application submission |
| **Env A / Env B** | **Environment A**: Real verified external jobs (strict manual apply, auto-submit `403`); **Environment B**: Controlled fictional Sandbox partner portals (`/sandbox/*`) |
| **ARQ / Redis** | Asyncio-based Python job queue (`nexteras-worker`) and in-memory queue/ticket store |
| **HMAC / SSRF** | Hash-based Message Authentication Code (`SHA-256`) / Server-Side Request Forgery |
| **RFC 7807 / 8058 / 5545** | HTTP Problem Details JSON / One-Click Email Unsubscribe (`List-Unsubscribe`) / iCalendar `.ics` specification |
| **DPDP / WCAG 2.1 AA** | India Digital Personal Data Protection principles (quiet hours, consent, minimal PII) / Web Content Accessibility Guidelines Level AA |
| **CIN / GSTIN / Udyam** | Indian Corporate Identification Number (MCA21) / Goods & Services Tax ID / MSME Udyam Registration Number |

### 1.4 References

1. IEEE Std 830-1998, *IEEE Recommended Practice for Software Requirements Specifications*.
2. Audited Quality Assurance Baseline (`docs/qa/` — `46` consolidated files including `FINAL_FEATURE_INVENTORY.md`, `FINAL_INFRASTRUCTURE_INVENTORY.md`, `NEXTERAS_COMPLETE_END_TO_END_TECH_STACK.md`, `NEXTERAS_COMPLETE_SYSTEM_OPERATION_AND_DEMO_GUIDE.md`, `FINAL_PRODUCTION_READINESS_ASSESSMENT.md`, and `FINAL_DEFECT_REGISTER.md`).
3. Monorepo Implementation Baseline: Git commits `a6b8b6a` (Phase 21 live-audited baseline), `30321c2` (enforced database onboarding), and `04f4013` (`HEAD`: Company verification, Admin review desk, BVRIT University governance).
4. Database Schema Migrations: `supabase/migrations/20261123000001` through `20261204000001` (`15` migrations).

### 1.5 Overview

Section 2 describes the system perspective, major functions, user classes, operating environments, design constraints, and dependencies. Section 3 details all `20` functional requirements (`FR-1` to `FR-20`, noting live-verified `a6b8b6a` vs. post-audit `30321c2`/`04f4013` status where applicable) and `7` non-functional requirement categories (`NFR-1` to `NFR-7`). Section 4 specifies user, hardware, software, and communications interfaces, and Section 5 summarizes all primary use cases (`UC-01` to `UC-24`).

---

## 2. Overall Description

### 2.1 Product Perspective

NexteRaS is a self-contained, distributed multi-tier cloud web platform integrating a **Next.js 15 App Router frontend** (`apps/web`, deployed on Vercel), a **strict typed TypeScript SDK workspace** (`@opportunity-os/api-client`, `shared-types`, `shared-config`, `design-tokens`), a **Python 3.13 FastAPI API + LangGraph + Playwright Chromium runtime** (`apps/api`, Railway `nexteras-api`), a **Python 3.13 CPU PyTorch + ARQ background worker** (`nexteras-worker`), a **managed Redis service**, **Hosted Supabase** (`PostgreSQL 17.12` + `pgvector` + Auth + Private Storage), **n8n Cloud** (`15` workflows), **Resend** custom SMTP, **Google Gemini / Olostep / Crustdata** external AI/web intelligence APIs, and **Sentry EU + PostHog US** observability.

### 2.2 Product Functions

- Multi-method authentication (`Email OTP`, `Password`, `Reset Password` scanner-safe flow, `Google` / `GitHub` / `LinkedIn OIDC` PKCE) with role-aware route resolution.
- Database-persisted 5-step onboarding wizard with local draft recovery and university consent toggle.
- Interactive 3D Campus landing experience and 9-language localization (`en`, `hi`, `te`, `ta`, `kn`, `ml`, `bn`, `mr`, `gu`).
- Live Voice Copilot (`WS /api/v1/voice/stream`, `16 kHz` input / `24 kHz` output) and 9-tool Text AI Copilot (`Gemini 3 Flash Preview` with auto-failover).
- Canonical Career Passport CRUD, auto-provisioning, education history, and role upgrade requests.
- Private resume storage (`5 MB` MIME-checked), automatic skill synchronization into student profile, ATS scoring, NLI hallucination verification, and `.pdf`/`.docx` generation.
- Autonomous opportunity search, semantic `pgvector` ranking (`minilm-nexteras-v1`), Olostep web discovery/freshness checks, Crustdata company enrichment, and SSRF-protected Watchtower monitors.
- Deterministic hard-rule eligibility verification (`M06`) with transparent matched criteria and skill-gap output.
- LangGraph `11`-node workflow (`M01`–`M14`) with live Agent Control Center telemetry, SSE stream, operator commands (`pause`/`resume`/`query`), mandatory `M11` human approval interrupt, Environment A manual-completion boundary (`403`), and Environment B Chromium Playwright submission + screenshot receipts.
- Multilingual AI Mock Interview simulator (`M14`) with rubric scoring and `/analytics` dashboards.
- Company Recruiter verification dossier (`CIN`, `GSTIN`, `Udyam`, `company-documents` uploads), Admin Verification Desk, and tenant-isolated University Placement Portal (`BVRIT`) enforcing student consent scopes (`none`, `academic_only`, `academic_and_applications`).
- ARQ cron scheduling, HMAC-SHA256 outbox dispatch to 15 n8n Cloud workflows, Resend email alerts honoring quiet hours (`22:00–07:00 IST`), RFC 8058 unsubscribe, and RFC 5545 `.ics` calendar downloads.

### 2.3 User Classes and Characteristics

| User Class | Description |
| :--- | :--- |
| **Student (`student`)** | Primary undergraduate/graduate user who builds a Career Passport, uploads/generates resumes, queries the multilingual Voice/Text Copilot, checks eligibility, runs Sandbox agents, approves/rejects `M11` submissions, practices mock interviews, and manages notification and university-sharing consent. |
| **Company Recruiter (`company`)** | Corporate representative who registers a company dossier, submits Indian statutory identifiers and verification documents, publishes opportunities once `VERIFIED`, browses consented candidates, and advances applicant statuses. |
| **University Placement Admin (`university`)** | Institutional coordinator (initially seeded for B.V. Raju Institute of Technology / `bvrit.ac.in`) who views aggregate cohort metrics, reviews consented student profiles/applications, attests academic credentials, and audits institutional access logs. |
| **Platform Administrator (`admin`)** | Trusted verification officer managing corporate verification reviews (`UNDER_REVIEW`, `VERIFIED`, `REJECTED`, `NEEDS_MORE_INFORMATION`) and viewing university institution registries at `/admin/verifications`. |
| **Automated System / Workers (`internal`)** | Internal ARQ worker (`nexteras-worker`) and n8n Cloud workflows authenticating with `N8N_SERVICE_TOKEN` and HMAC-SHA256 webhooks (`X-NexteRaS-Signature`) without holding user credentials or `M11` approval authority. |

### 2.4 Operating Environment

- **Client Environment:** Modern desktop and mobile browsers (Google Chrome, Microsoft Edge, Apple Safari, Mozilla Firefox) across responsive viewports (`360px`–`414px` compact mobile, `415px`–`767px` standard mobile, `768px`–`1023px` tablet, `1280px`–`1440px` desktop).
- **Frontend Hosting:** Vercel Next.js `15.5.29` SSR/Edge Middleware + React `19.0.9` (`nexteras.terrafluxapp.xyz`).
- **Backend & Worker Containers:** Python `3.13-slim` Docker containers (`Dockerfile.api` slim FastAPI + Playwright headless Chromium shell `libatomic1`; `Dockerfile.worker` `3.6 GB` optimized ARQ + CPU `torch` + `sentence-transformers` + Chromium) on Railway (`victorious-warmth` / `production`), paired with managed `Redis`.
- **Database, Auth & Storage:** Hosted Supabase (`PostgreSQL 17.12` + `pgvector 384-d HNSW`, `40` public SQL tables across `15` migrations + `3` LangGraph checkpoint tables), Supabase Auth with Custom SMTP (`smtp.resend.com:465`), and Private Object Storage (`resumes`, `company-documents`).

### 2.5 Design and Implementation Constraints

- Must comply with strict **Environment A vs. Environment B** isolation: zero autonomous form submissions on real external sites (`HTTP 403 real_external_submission_forbidden`); zero CAPTCHA/MFA bypass; zero plaintext portal credential storage.
- Must guarantee **strict `M11` human approval isolation**: autonomous application flows freeze via `langgraph.types.interrupt()`; external callbacks from n8n receive `403 m11_boundary_violation`.
- Must maintain **slim API memory isolation**: `nexteras-api` excludes PyTorch (`ENABLE_PRETRAINED_NLI=False`) so heavy embeddings execute asynchronously in `nexteras-worker` and `/ml/health` degrades cleanly (`200 degraded_api_only`).
- Must enforce **WCAG 2.1 Level AA** accessibility, SSR fail-closed route protection (`307 -> /login`), email-scanner-safe password resets (`token_hash`), PostgreSQL RLS, DPDP quiet hours (`22:00–07:00 IST`), and IP/PII scrubbing across Sentry and PostHog.
- Because Hosted Supabase Free Plan provides no automated daily snapshots, schema migrations require manual logical `pg_dump` backups beforehand.

### 2.6 Assumptions and Dependencies

- Availability and quota compliance of external APIs: `Google Gemini`, `Olostep`, `Crustdata`, `Resend`, `n8n Cloud`, `Supabase`, `Sentry EU`, and `PostHog US`.
- DNS isolation on `gen.xyz` (`terrafluxapp.xyz`, `domainid=126365`), keeping legacy `terrafluxapp.xyz` records untouched while routing `nexteras`, `api.nexteras`, and `*.mail.nexteras`.
- Correct system time synchronization (UTC/NTP) across API, worker, and n8n Cloud nodes for `300s` HMAC replay windows.

---

## 3. Specific Requirements

### 3.1 Functional Requirements

*(Implementation status reflects audit evidence across `docs/qa/`: `[Verified a6b8b6a]` = live Chrome/cloud verified; `[Post-Audit 30321c2/04f4013]` = implemented at `HEAD` after the `a6b8b6a` Chrome run; `[Partial / Human Boundary]` = awaiting interactive mic/account/re-login checkpoint.)*

#### FR-1: Multi-Provider Authentication, Recovery & Route Guards `[Verified a6b8b6a]`
The system shall support Email 6-digit OTP sign-in (`60s` cooldown, replay rejection `403 otp_expired`), Email + Password authentication (`>= 8` char client guard on `/register`), and PKCE `S256` OAuth (`Google`, `GitHub`, `LinkedIn OIDC`) linked cleanly via `/auth/callback`. Password recovery (`/forgot-password`, `/reset-password`, `/settings#password-security`) shall use scanner-safe `token_hash` confirmation (`POST`) plus a 6-digit OTP fallback without consuming tokens on `GET`. Edge middleware and backend dependencies shall enforce fail-closed guards (`307 -> /login?next=...`, open-redirect neutralization for `//evil.com`, strict CORS, and `HTTP 401` on unauthenticated API routes). *(Live new-user signup DB write on `/register` remains `AUTH-01 PARTIAL` per user test choice.)*

#### FR-2: Enforced 5-Step Student Onboarding & Role Selection `[Verified STU-02/09 a6b8b6a; Enforcement Enhanced 30321c2/04f4013]`
The system shall provide a 5-step onboarding wizard (`/onboarding`) capturing Spoken Language (`9` choices), Identity & Academics (required college validation, degree, branch, graduation batch, decimal-compatible CGPA `0–10`), Technical Skills & Interests, Target Roles & Career Goals, Contact Links, and University Placement Cell sharing consent (`universityConsentGranted`). Un-onboarded students (`profiles.onboarding_completed = false`) shall be redirected deterministically to `/onboarding` via `resolvePostAuthRoute` (`30321c2`), with local per-user draft recovery. `/role-selection` shall display `Active Role`, request history (`GET /users/me/role-requests`), and accessible Student/Company/University/Admin navigation.

#### FR-3: Public Showcase, 3D Interactive Maquette & 9-Language UI `[Verified a6b8b6a]`
The public landing page (`/`) and marketing pages (`/about`, `/features`, `/how-it-works`, `/ai-agents`, custom branded `not-found.tsx` `404`) shall render an interactive Three.js `EcosystemCampus` 3D sector viewer (`Companies`, `Students`, `Universities`, `Opportunities`, `Reset Overview`, `webglcontextlost` recovery), lazy Spline showcase, mobile drawer navigation, and instant 9-language localization (`en`, `hi`, `te`, `ta`, `kn`, `ml`, `bn`, `mr`, `gu`) synced across `localStorage`, `<html lang>`, Zustand UI state, and `PATCH /api/v1/users/me`.

#### FR-4: Multilingual Live Voice Copilot & 9-Tool AI Chat (`M13`) `[VOI-02 Verified a6b8b6a; VOI-01 Mic Pending Permission]`
The global `VoiceDrawer` and `/voice-ai` route shall issue `30s` single-use Redis WebSocket tickets (`POST /api/v1/voice/tickets` consumed atomically via `GETDEL`) to relay bidirectional `16 kHz -> 24 kHz` PCM audio over `WS /api/v1/voice/stream` to `gemini-2.5-flash-native-audio-preview-12-2025` with interruption controls and localized UI across 9 languages. Text Copilot chat (`POST /api/v1/ai/chat`) shall use `gemini-3-flash-preview` (with immediate `500`/`503`/timeout multi-key/model failover) supporting `9` real backend function-calling tools (`search_opportunities`, `check_eligibility`, `get_career_passport`, `list_applications`, `generate_resume_from_passport`, `tailor_resume`, `prepare_application`, `start_mock_interview`, `create_watchtower_monitor`) and database conversation persistence (`GET /api/v1/conversations`). Live audio mic streaming (`VOI-01`) degrades gracefully to text mode if mic access is denied or pending user consent.

#### FR-5: Canonical Career Passport & Auto-Provisioning `[Verified a6b8b6a]`
`/career-passport` shall allow students to view, edit, and share their unified Academic Profile, Skills CSV, Education entries (`GET/POST/DELETE /users/me/education`), Work Experience, Projects, Coursework, Certifications, and Verified Achievements (`/career-passport/canonical`, `/career-passport/items`). `StudentProfileRepository.ensure_for_user` shall idempotently auto-provision missing student profile rows on first mutation, and completeness percentage shall recompute dynamically. Institutional academic attestation status is surfaced (`M07`); external DigiLocker/NAD bridges are scoped as `DEF-01`.

#### FR-6: Intelligent Resume Studio, Private Storage & NLI Tailoring `[Verified a6b8b6a]`
`/resume` shall allow uploading `.pdf`, `.docx`, `.txt`, `.md`, or `.json` files (`<= 5 MB`, magic-byte verified) into the private Supabase `resumes` bucket (`4` RLS policies, time-limited signed download URLs), computing SHA-256 digests and parsing structured profile attributes (`PyMuPDF` + `python-docx` + rule taxonomy + optional Gemini JSON). Uploads shall default `sync_to_profile=True`, merging flat and nested extracted skills cleanly into `student_profiles.skills`. Students shall be able to generate Master Resumes directly from Career Passport (`POST /resumes/generate`), edit and version summaries (`PATCH /resumes/{id}`), score ATS readiness (`POST /resumes/{id}/analyze`), tailor content to target jobs (`POST /resumes/{id}/tailor`) filtered through an NLI verification gate (`LexicalConsistencyFallbackBackend` live; DeBERTa offline `DEF-05`) that rejects unsupported claims, download valid `%PDF-1.3` and `.docx` binaries, and delete resumes cleanly.

#### FR-7: Autonomous Opportunity Discovery, Semantic Matching & Web Research `[Verified a6b8b6a]`
`/opportunities` shall list active roles across **Environment A (`Real-World`)**, **Environment B (`Sandbox`)**, or `All` with cursor-based pagination (`Load More`), URL query initialization (`?environment=simulation`), accessible filter dropdowns (`City`, `State`, `Work Mode`, `Category`), semantic discovery (`POST /opportunities/discover` using `384-d` `minilm-nexteras-v1` / `paraphrase-multilingual-MiniLM-L12-v2` cosine similarity), live **Olostep** multi-portal discovery (`POST /research/discover`, `op_type`: `search`, `scrape`, `answer`, `crawl`, `map`, `batch`, `monitor`, `verify`), link-freshness verification (`POST /research/verify-freshness`), and **Crustdata** corporate firmographic enrichment (`/companies/enrich`, `/companies`), updating `olostep_usage_logs` and telemetry metrics.

#### FR-8: Deterministic Eligibility Evaluation, Ranking & Calendar Export `[Verified a6b8b6a]`
`/opportunities/[id]` and `POST /api/v1/eligibility/evaluate` shall run `DeterministicEligibilityEngine` (`M06`) across batch year, academic year, degree/branch aliases, AICTE CGPA/percentage conversion, active backlogs, experience months, citizenship, and location/remote preferences, returning transparent numeric match scores, eligibility verdicts (`eligible`, `ineligible`, `needs_more_info`, `unable_to_verify`), matched skills, and missing skill gaps, combined with `DeterministicOpportunityRanker` weights (`0.35` semantic + `0.25` skills + `0.15` prefs + `0.10` urgency + `0.10` source + `0.05` compensation; supervised GBDT `DEF-02`). Students shall be able to bookmark opportunities (`saved_opportunities`) and export RFC 5545 calendar events (`GET /opportunities/{id}/calendar.ics`) even when deadlines are `TBD`.

#### FR-9: Notification Center & SSRF-Guarded Watchtower Monitors `[Verified a6b8b6a]`
Global header bell badges and `/notifications` shall display real-time in-app alerts with `Mark as read` controls (`PATCH /notifications/{id}/read`). Students shall be able to create, pause/resume, and delete **Olostep Watchtower** company monitors (`/watchtower/monitors`), enforcing `validate_public_http_url` SSRF protections to block `.local`, loopback (`127.0.0.1`), private CIDRs, and non-HTTP(S) schemes with `HTTP 422`.

#### FR-10: Multi-Agent LangGraph Orchestration (`M01`–`M14`) & Agent Control Center `[Verified a6b8b6a]`
`AgentOrchestratorService` shall compile an `11`-node LangGraph workflow (`m01_supervisor_router` through `m09_post_approval_monitor`) backed by PostgreSQL `PostgresSaver` (`checkpoints`, `checkpoint_blobs`, `checkpoint_writes`, namespace `nexteras_agents`). `/agent-control-center` shall visualize the `14`-agent network (`M01`–`M14`) in Graph and Inventory views, stream real-time events via SSE (`GET /agents/sessions/{id}/stream`), surface truthful telemetry (event velocity, measured millisecond spans, real session success/NLI percentages, `API ONLY (DEGRADED)` on `M06` when slim API runs without `torch`, idle `—`), and support `LAUNCH PIPELINE` (unpinned discovery locked to Env B) plus `pause`, `resume`, and Gemini-backed `query` commands (`/agents/sessions/{id}/command`).

#### FR-11: Strict `M11` Human Approval Gate & Environment A Manual Boundary `[Verified a6b8b6a]`
The system shall enforce hard separation between real external opportunities (**Environment A**, `application_execution_mode = external_manual`) and controlled simulation partners (**Environment B**, `sandbox_autonomous`). Direct or unpinned automation attempts targeting Environment A shall return `HTTP 403 urn:problem:real_external_submission_forbidden` or halt cleanly at `manual_completion_required` (`approvalRequestId: null`) with an external official portal link. Every Environment B autonomous run (`M10` DOM inspection + `Playwright Pre-Submit Screenshot`) shall freeze at node `M11` (`langgraph.types.interrupt`) creating a pending row in `approval_requests`, displaying `Prepared Form Packet Preview` and pre-submit screenshot in `/applications`, and requiring explicit authenticated user decision (`POST /agents/approvals/{id}/decision`: `Reject`, `Approve`, or `Approve & Resume Agent`).

#### FR-12: Environment B Fictional Sandbox Portals & Headless Playwright Submission `[Verified a6b8b6a]`
`/sandbox/companies`, `/sandbox/companies/[slug]`, and `/sandbox/apply/[slug]` shall host allowlisted fictional corporate simulation portals (`Deccan Robotics & Edge Systems`, `Nalanda AI & FinOps Labs`, `Kaveri Cloud Labs`) clearly labeled `CONTROLLED SANDBOX SIMULATION` with isolated zero-external-network form workflows prefilled from Canonical Career Passport (`CGPA`, saved `#resume_id`, questionnaire fields). Both direct Sandbox submits and approved headless Playwright Chromium executions (`M12` via **Approve & Resume Agent** or **Execute Approved Submit** `/applications/{id}/execute-approved` with deterministic required-field fallback) shall persist confirmation codes (`NX-SBX-*`), capture `Playwright Post-Submit Screenshot` audit records (`browser_execution_logs`), inspectable at `/applications`, and halt safely without attempting bypass if unexpected anti-bot controls occur. *(Old local container screenshots reset across Railway redeploys `DEF-BR-019`.)*

#### FR-13: Multilingual AI Mock Interview Studio (`M14`) `[Verified a6b8b6a]`
`/interview` (`POST /interview/sessions`, `POST /respond`) shall launch role-tailored multilingual technical/behavioral interviews, grade multi-turn responses via Gemini `M14` (with resilient fallback), persist `overall_score` and structured per-question rubrics, and render complete `Score`, `Summary`, `Strengths`, `Next Improvements`, and `Ideal Evaluation Rubric` views plus downloadable `.ics` practice reminders.

#### FR-14: Overview Dashboard, Market Analytics & Application Command Center `[Verified a6b8b6a]`
`/overview` shall render live KPIs and personalized recommendations; `/analytics` (`GET /analytics/overview`) shall display indexed opportunity totals, submitted applications by status, geographic distribution, and top skill demand; `/applications` shall hydrate full opportunity/organization metadata directly on `ApplicationRecord` (independent of `/opportunities` pagination limits), filter by status (`All`, `Submitted`, `Awaiting Approval`, `Drafting`), track Env A manual drafts alongside Env B Sandbox confirmations, and retain Application Memory across sessions.

#### FR-15: User Preferences, DPDP Consent, Quiet Hours & RFC 8058 Unsubscribe `[Verified a6b8b6a]`
`/settings` shall allow updating notification frequency (`daily`, `weekly`, `instant`, `paused`), timezone (`Asia/Kolkata`), quiet hours (`quietHoursStart: 22`, `quietHoursEnd: 7`), email/calendar/analytics consent toggles (`StrictCamelModel` rejecting unknown fields with `422`), WhatsApp opt-in flags (`DEF-03` future send channel), and password updates (`#password-security`). Signed HMAC unsubscribe links (`GET/POST /api/v1/preferences/unsubscribe`) shall comply with RFC 8058 without exposing unauthenticated endpoints to arbitrary user mutation (`400`/`422` on invalid/missing tokens).

#### FR-16: Corporate Verification Dossier & Recruiter Portal `[Guard Verified a6b8b6a; Verification & Dossier Added 04f4013]`
`/company/verification` (`04f4013`) shall enable company representatives to register an organization workspace (`POST /company/verification/register`), submit validated Indian legal identifiers (`MCA21 CIN` `^[LU][0-9]{5}...`, `GSTIN`, `MSME Udyam`, non-consumer official domain matching, registered address, authorized representative contacts), upload supporting verification evidence (`COI_MCA21`, `GST_CERTIFICATE`, `UDYAM_CERTIFICATE`, `DOMAIN_PROOF`, `AUTHORIZED_REP_ID`, `OTHER`; `<= 5 MB` into private Supabase `company-documents` bucket), inspect signed download links, view `company_verification_audit_logs`, and view 5 transparently marked `PLANNED_FUTURE_INTEGRATION` cards. Recruiter routes (`/company/dashboard`, `/company/create`, `/company/candidates`, `/company/applicants`) enforce `student -> 403` isolation plus `Organization.verification_status == 'VERIFIED'` gating before publishing opportunities or browsing talent (`PRT-01` student `403` guard verified live on `a6b8b6a`; company-role writes implemented cleanly on `04f4013`, awaiting verified recruiter test account).

#### FR-17: University Placement Governance & BVRIT Tenant Isolation `[Guard Verified a6b8b6a; Consent & /university/applications Added 04f4013]`
Students shall explicitly configure institutional data sharing via `/onboarding` Step 5 or `/settings` (`GET/PUT /api/v1/users/me/university-consent`, scopes `none` / `academic_only` / `academic_and_applications`). `/university/dashboard`, `/university/students`, `/university/applications` (`04f4013`), and `/university/verification` shall restrict University Admins strictly via `university_admin_memberships` and institution name/domain matching (seeded for B.V. Raju Institute of Technology / `bvrit.ac.in`), display explicit non-official-connection pilot/demo notices, withhold private resumes/email/phone unless permitted by scope, record every access inside `university_access_audit_logs`, and allow internal credential verification (`university_verifications`). *(Student `403` guard verified on `a6b8b6a`; post-`04f4013` University-role portal writes pending verified institutional test session.)*

#### FR-18: Platform Admin Company Verification Desk `[Implemented Post-Audit 04f4013]`
`/admin/verifications` (`admin` role required) shall provide platform administrators with filterable corporate verification queues (`GET /api/v1/admin/company-verifications`), statutory field & signed evidence document inspection, mandatory reviewer note/reason capture, decision triggers (`Mark Under Review`, `Needs More Info`, `Reject`, `Approve & Verify`), immutable audit logging (`company_verification_audit_logs`), recruiter notification emission, and university institution registry visibility (`GET /api/v1/admin/institutions`).

#### FR-19: Background ARQ Worker Tasks, Vector Backfill & Transactional Outbox `[Verified a6b8b6a]`
`nexteras-worker` (`app.tasks.worker.WorkerSettings`) shall register `10` ARQ job functions (`embed_opportunity`, `backfill_missing_embeddings`, `check_opportunity_deadlines`, `process_uploaded_resume`, `run_olostep_research_job`, `sync_crustdata_company`, `aggregate_analytics_metrics`, `refresh_live_opportunities_and_monitors`, `dispatch_outbox_events`, `purge_automation_logs`) and `6` scheduled crons (vector backfill every 15 min `:00/:15/:30/:45`, outbox webhook dispatch every 15 min `:01/:16/:31/:46`, deadline scan `:05`, live catalog/watchtower `:10`, analytics `:35`, 90-day log retention purge `02:20` daily), exposing `--healthcheck` verification across PG17 and Redis.

#### FR-20: n8n Cloud Automation (`15` Workflows) & Resend Email Delivery `[Verified Partially / Core Flows Succeeded a6b8b6a]`
`infra/n8n/workflows/WF-00a` through `WF-10` (`15` Cloud-published workflows on `sanjusk.app.n8n.cloud`) shall consume signed outbox webhooks at `/webhook/nexteras-events`, validate HMAC-SHA256 signatures and `300s` replay windows (`WF-00a`, `If v2.2`), dispatch 9-language emails via Resend (`mail.nexteras.terrafluxapp.xyz`) and in-app notifications via `WF-00b` while enforcing consent and quiet hours, run scheduled catalog sweeps (`WF-03a`/`03b`), onboarding nudges (`WF-01`/`02`), matched alerts (`WF-04`), resume notifications (`WF-05`), strictly read-only M11 escalations (`WF-06a`), follow-ups (`WF-06b`), deadline escalations (`WF-07`), interview summaries (`WF-08`), weekly digests (`WF-09a`/`09b`), and 30-min ops recovery (`WF-10`). *(Core live executions `#155`–`#179` succeeded; post-redirect Tab 12 re-login & `BUG-013` cloud workflow sync verification remain `AUT-01`/`DEF-BR-021` partial.)*

### 3.2 Non-Functional Requirements

#### NFR-1: Performance
- Proposed Core Web Vitals targets on mid-tier Android/4G: `LCP <= 2.0s` (hard fail `> 2.5s`), `INP <= 150ms` (`> 200ms`), `CLS <= 0.05` (`> 0.10`), `TTFB <= 300ms`; Initial JS bundle budget `< 180 KB` (baseline measured `/` `101 KB`, shared root `78 KB`), Tailwind `< 35 KB`.
- Viewport gating & lazy loading: WebGL 3D `EcosystemCampus` (`>= 1024px`) uses Intersection Observer pause (`cancelAnimationFrame`) and context-loss recovery while mobile/tablet `< 1024px` omits heavy WebGL.
- Backend API latency budgets: `/health` `< 25 ms` (measured `14 ms`), `minilm-nexteras-v1` offline query latency ~`61.49 ms/query`, live Lexical NLI check ~`10.7 ms`, API baseline concurrency `100 req/s` (`P99 < 200 ms`) & non-blocking background executor (`3.5s` timeout guard on synchronous embedding updates `BUG-010`), plus Redis-backed sliding/fixed window rate limiting (`60 req/min` default).

#### NFR-2: Security & Privacy
- Authentication & Transport: TLS in transit, Supabase JWT verification (`HS256` / `JWKS`), OWASP response headers (`HSTS`, `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy`, `Permissions-Policy`, `Cache-Control: no-store` on private endpoints).
- Database & Storage Defense-in-Depth: PostgreSQL RLS enabled across all user/outbox/checkpoint/governance tables (`rowsecurity=true`), column-level `REVOKE UPDATE`, private Storage buckets (`resumes`, `company-documents`) with `5 MB` limits, MIME & magic-byte checks, signed time-limited URLs, cross-tenant `403`/`404` isolation.
- Secrets, SSRF & Webhook Integrity: Zero hardcoded secrets (`gitleaks` CI enforced), constant-time `hmac.compare_digest` checks on `X-Olostep-Secret` and n8n webhooks (`300s` replay guard + dual-secret zero-downtime rotation), SSRF private-IP/hostname rejection, zero IP storage in Sentry EU (`Prevent Storing of IP Addresses: ON`) & PostHog US (`Discard client IP data: ON`, Autocapture & Session Replay `OFF`), regex scrubbing of inline emails/tokens in exception logs, and DPDP consent + `22:00–07:00 IST` quiet hours.

#### NFR-3: Usability & Accessibility (WCAG 2.1 Level AA)
- Minimum text contrast `>= 4.5:1` (`#FFFFFF` / `#CBD5E1` on `#090D16` obsidian slate achieves `18.2:1` / `9.8:1` AAA; `#94A3B8` on `#1E293B` `5.1:1`), visible `focus:ring-2` indicators, keyboard-trapped accessible modals (`Escape` close), `>= 48×48 px` mobile tap targets, text scaling support up to `200%` without horizontal overflow (`scrollWidth <= innerWidth` verified across `115/115` Phase 8 renders & `84/84` deployed production Playwright renders), non-color-only eligibility badges, semantic HTML landmarks (`<main>`, `<nav>`), explicit form `#id`/`aria-label` bindings (`0` Chrome DevTools form a11y warnings on fixed pages), and Voice `aria-live="polite"` regions.

#### NFR-4: Reliability and Availability
- Production deployment across multi-service managed infrastructure (`Vercel` frontend + `Railway` `nexteras-api` / `nexteras-worker` / `Redis` + `Hosted Supabase` PG17 + `n8n Cloud` + `Resend`) with `/api/v1/health` (`200`) and `/api/v1/health/ready` (`200` validating PG17 + Redis) plus ARQ worker `--healthcheck`.
- Graceful degradation hierarchy: `GeminiClient` fails over immediately across API keys and fallback model list on `500`/`503`/timeout before falling back to deterministic localized responses; `VoiceDrawer` falls back to text chat if mic or WebSocket fails; `nexteras-api` degrades `/ml/health` (`200 degraded_api_only`) cleanly without `torch`; Olostep/Crustdata outages fall back to cached DB opportunities without failing UI; React error boundaries (`global-error.tsx`, route, widget, and voice boundaries) prevent white-screen crashes.
- Durable outbox retry with exponential backoff (`max_retries=5`), stale-row dead-letter monitoring (`WF-10`), and zero lost LangGraph state via `PostgresSaver`.

#### NFR-5: Scalability
- Decoupled stateless SSR/API/Worker topology (`nexteras-api` lightweight web I/O separated cleanly from CPU-bound `nexteras-worker` ML & batch cron execution), cursor-based catalog pagination, HNSW approximate nearest-neighbor `vector(384)` indexes for sub-linear vector similarity lookup, content-hash (`SHA-256`) deduplication of opportunities and embeddings, and horizontal scaling headroom on container/Redis tiers.

#### NFR-6: Maintainability & Observability
- Modular `pnpm` monorepo sharing strict TypeScript DTO contracts (`@opportunity-os/shared-types`) matching FastAPI `CamelModel` / `StrictCamelModel` schemas; strict CI static gates (`tsc`, `eslint`, `ruff check`, `ruff format --check`, `mypy --strict` across `73–75` Python files, `gitleaks`).
- Automated Sentry release tagging (`SENTRY_RELEASE` commit SHA) routing alerts to `nexteras-frontend`/`nexteras-backend` and structured PostHog funnel analytics across `5+` dashboards.

#### NFR-7: AI Safety, Grounding & Ethical Automation
- Prompt-injection containment wrapping external scraped JDs inside `<untrusted_opportunity_description>` tags (`WF-03a`); strict NLI entailment verification (`M09`) stripping unsupported resume claims (`0.0` false-supported rate in offline DeBERTa and lexical benchmarks); zero-hallucination deterministic rule gate (`M06`); mandatory human `M11` interrupt gate; zero Environment A auto-submissions; and strict anti-CAPTCHA/anti-MFA circumvention policy.

---

## 4. External Interface Requirements

### 4.1 User Interfaces

All user interfaces follow the Concept 4 Dark Telemetry & Concept 1 Cosmic Slate design palette (`#090D16` obsidian slate, Cyan/Indigo/Emerald/Violet/Amber accents) rendered across **`38` built Next.js App Router pages / handlers** (`+ /_not-found`):
- **Public & Marketing (`7` routes):** `/`, `/about`, `/features`, `/how-it-works`, `/ai-agents`, `/icon.svg`, `/_not-found`.
- **Authentication & Recovery (`5` routes):** `/login`, `/register`, `/forgot-password`, `/reset-password`, `/auth/callback`.
- **Student Career OS (`14` routes):** `/overview`, `/onboarding`, `/career-passport`, `/resume`, `/opportunities`, `/opportunities/[id]`, `/applications`, `/interview`, `/analytics`, `/notifications`, `/settings`, `/role-selection`, `/voice-ai`, `/agent-control-center` (+ global `VoiceDrawer` & `DashboardLayout`).
- **Environment B Controlled Sandbox (`3` routes):** `/sandbox/companies`, `/sandbox/companies/[slug]`, `/sandbox/apply/[slug]`.
- **Company Recruiter Portal (`5` routes):** `/company/verification` (`04f4013`), `/company/dashboard`, `/company/create`, `/company/candidates`, `/company/applicants`.
- **University Governance Portal (`4` routes):** `/university/dashboard`, `/university/students`, `/university/applications` (`04f4013`), `/university/verification`.
- **Platform Admin Portal (`1` route):** `/admin/verifications` (`04f4013`).

### 4.2 Hardware Interfaces

- **Microphone & Audio Output (Client Browser):** `navigator.mediaDevices.getUserMedia` + Web Audio API `AudioContext` (`16 kHz` PCM uplink capture and `24 kHz` PCM downlink audio synthesis) with explicit user permission and software fallback to text chat.
- **Display & GPU (Client Browser):** Standard desktop/mobile displays (`360×800` through `1440×900` tested) with optional WebGL GPU acceleration on `>= 1024px` viewports for the interactive 3D campus scene (`webglcontextlost` recovery enabled).
- **Document Storage Input (Client):** Local filesystem upload interfaces for student resumes (`<= 5 MB`) and corporate statutory verification documents (`<= 5 MB`).

### 4.3 Software Interfaces

- **Supabase Auth, PostgreSQL 17.12 (`pgvector`) & Private Storage:** Async SQLAlchemy + `asyncpg` + `psycopg` pool (`PostgresSaver`), JWT `HS256`/`JWKS` validation, `@supabase/ssr` cookies, private buckets `resumes` & `company-documents`.
- **Google Gemini API:** REST `httpx` client (`gemini-3-flash-preview` w/ multi-key/model failover + `gemini-embedding-001`) and `websockets` Live API (`gemini-2.5-flash-native-audio-preview-12-2025`).
- **Web & Firmographic Intelligence:** `Olostep API v1` (`https://api.olostep.com/v1`) and `Crustdata API` (`https://api.crustdata.com`, version `2025-11-01`).
- **Browser Automation:** Headless Playwright Chromium shell inside `nexteras-api` and `nexteras-worker` (`--only-shell --with-deps`, `libatomic1`, `--no-sandbox`, `--disable-dev-shm-usage`).
- **ML Runtime (`ml/` & `nexteras-worker`):** CPU `PyTorch`, `Sentence-Transformers` (`all-MiniLM-L6-v2` / `minilm-nexteras-v1`, `paraphrase-multilingual-MiniLM-L12-v2`, offline `nli-deberta-v3-small`), `PyMuPDF`, `python-docx`, `fpdf2`, `scikit-learn`.
- **Workflow, Email & Telemetry:** `Redis` + `ARQ`, `n8n Cloud` (`sanjusk.app.n8n.cloud`), `Resend` REST & SMTP (`smtp.resend.com:465`), `Sentry EU`, `PostHog US`, and `Gen.xyz` DNS (`terrafluxapp.xyz`).

### 4.4 Communications Interfaces

- **HTTP / REST (`131` HTTP endpoints under `/api/v1/*` + OpenAPI `/docs` / `/redoc`):** Encrypted HTTPS/JSON enforcing CamelCase contracts and **RFC 7807** `application/problem+json` errors.
- **Full-Duplex WebSocket (`WS /api/v1/voice/stream`) & SSE (`GET /api/v1/agents/sessions/{id}/stream`):** Authenticated over WSS/HTTPS using Redis `GETDEL` single-use `30s` voice tickets (`65,536`-byte max frame) and persistent Server-Sent Events for LangGraph node telemetry.
- **Signed Webhooks & Internal Automation Callbacks:** Outbox POST requests signed with **HMAC-SHA256** (`X-NexteRaS-Signature`, `X-NexteRaS-Timestamp`, `300s` replay guard) and inbound internal endpoints verified via `X-NexteRaS-Service-Token` (constant-time `hmac.compare_digest`).
- **Email & Scheduling Protocols:** Custom TLS SMTP on port `465` (`notifications@mail.nexteras.terrafluxapp.xyz` w/ SPF/DKIM/Return-Path), **RFC 8058** `List-Unsubscribe` tokens, and **RFC 5545** `text/calendar` `.ics` event downloads.

---

## 5. Use Case Summary

| Use Case ID | Use Case Name | Primary Actor |
| :--- | :--- | :--- |
| **UC-01** | Explore 3D Showcase & Switch Regional Language (`/`) | Prospective Student / Guest |
| **UC-02** | Register, Sign In via OTP / Password / PKCE OAuth, or Reset Password | Student, Recruiter, University Admin, Admin |
| **UC-03** | Complete Enforced 5-Step Onboarding & University Consent | Student |
| **UC-04** | Conduct Multilingual Live Voice Consultation (`M13`) | Student |
| **UC-05** | Query 9-Tool Text AI Copilot & Review Persisted Conversations | Student |
| **UC-06** | Maintain Canonical Career Passport & Academic Education History | Student |
| **UC-07** | Upload Resume (`5 MB`) with Auto Skill Synchronization | Student |
| **UC-08** | Generate Master Resume from Passport, Analyze ATS & NLI-Tailor | Student |
| **UC-09** | Download Resume in ATS `.pdf` / `.docx` Format or Delete Version | Student |
| **UC-10** | Discover Opportunities via Filters, Semantic Search & Olostep Research | Student |
| **UC-11** | Evaluate Deterministic Eligibility (`M06`), Bookmark & Export `.ics` | Student |
| **UC-12** | Manage SSRF-Guarded Company Watchtower Monitors & Notifications | Student |
| **UC-13** | Launch & Monitor Multi-Agent LangGraph Pipeline (`Agent Control Center`) | Student / Operator |
| **UC-14** | Review Pre-Submit DOM Packet & Approve / Reject `M11` Gate | Student |
| **UC-15** | Execute Manual External Application (Env A Safety Boundary) | Student |
| **UC-16** | Submit Controlled Sandbox Application (Direct Form or Playwright `M12`) | Student |
| **UC-17** | Conduct Multilingual AI Mock Interview & Review Rubric (`M14`) | Student |
| **UC-18** | View Overview KPIs & Market Analytics Dashboards | Student |
| **UC-19** | Configure Quiet Hours (`IST`), Email Consent, Password & Institutional Sharing | Student |
| **UC-20** | Submit Company Verification Dossier (`CIN`/`GSTIN`/`Udyam` + Docs) | Company Recruiter |
| **UC-21** | Publish Verified Opportunities, Browse Candidates & Advance Applicants | Verified Company Recruiter |
| **UC-22** | Audit Consented BVRIT Student Cohort, Applications & Attest Credentials | University Placement Admin |
| **UC-23** | Review Company Verification Queue & Record Approval Decisions | Platform Administrator |
| **UC-24** | Execute Scheduled ARQ Vector Backfill, Watchtower & n8n Email Dispatches | System (`nexteras-worker` / `n8n Cloud`) |

— End of Document —
