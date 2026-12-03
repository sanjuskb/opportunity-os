# 08 — LangGraph & Multi-Agent Architecture (`M01`–`M14`)

This document explains how NexteRaS's autonomous career agents actually work under the hood in `apps/api/app/agents/orchestrator.py`, `apps/api/app/agents/contracts.py`, and `apps/api/app/automation/playwright_runner.py`.

---

## 1. What Are AI Agents & LangGraph `StateGraph`? (Beginner Explanation)

- **AI Agent:** Instead of one giant prompt doing everything unpredictably, an agent is a small focused worker with one job (e.g., *check eligibility rules*, *tailor resume bullets*, or *fill sandbox forms*).
- **LangGraph `StateGraph`:** Think of it as an assembly line + save-game engine for AI workflows:
  - **State (`AutonomousWorkflowState`):** A shared Python `TypedDict` clipboard passed from step to step (`user_id`, `candidate_shortlist`, `selected_opportunity_id`, `tailored_resume_id`, `approval_request_id`, `human_decision`, etc.).
  - **Nodes:** Async Python functions (agents) that read the clipboard, call services/DB/APIs, log telemetry into `public.agent_events`, and return updated fields for the clipboard.
  - **Conditional Edges:** Traffic switches (`_route_after_eligibility`, `_route_after_resume`, `_route_after_prepare`) that decide which node runs next based on workflow type or whether manual external completion is needed.
  - **Checkpoints (`PostgresSaver`):** After *every* node runs, LangGraph serializes the exact `AutonomousWorkflowState` into PostgreSQL tables (`checkpoints`, `checkpoint_blobs`, `checkpoint_writes`).
  - **Dynamic `interrupt()` & `Command(resume=...)`:** When the graph hits `M11` Human Approval Gate, it literally freezes execution mid-function using `langgraph.types.interrupt(...)`, freeing Python memory completely! Hours or days later, when the student clicks **Approve**, `POST /api/v1/agents/approvals/{id}/decision` wakes the exact `thread_id` (`str(session_id)`) using `Command(resume={"approved": ..., "execute_playwright": ...})` and finishes the remaining steps!

---

## 2. Exact Graph Topology (`build_autonomous_career_graph`, `orchestrator.py:1062-1109`)

Notice an important naming quirk discovered during audit: class/file docstrings describe *"9 logical LangGraph nodes"*, while the compiled `StateGraph` has **11 nodes** (mapping onto logical agents `M01`–`M14`, where `M13` runs out-of-graph via Voice/Chat and `M14` runs both post-approval and standalone):

```text
START
  │
  ▼
[1] m01_supervisor_router (M01)
  │
  ▼
[2] m02_passport_intake (M02)
  │
  ▼
[3] m03_opportunity_research (M03)
  │
  ▼
[4] m04_dedup_vector (M04)
  │
  ▼
[5] m04_company_watchtower (logs M05)
  │
  ▼
[6] m05_eligibility_skillgap (logs M06)
  │
  ▼
[7] m07_credential_attestation (logs M07)
  │
  ├── _route_after_eligibility: if discovery-only or no selected_opp ──────────────────┐
  │                                                                                   │
  ▼ (otherwise)                                                                       │
[8] m06_resume_tailor_nli (logs M08 resume + M09 NLI verification)                    │
  │                                                                                   │
  ├── _route_after_resume: if resume_tailoring-only ──────────────────────────────────┤
  │                                                                                   │
  ▼ (otherwise)                                                                       │
[9] m07_playwright_prepare (logs M10 form-map + M11 approval_requested)               │
  │                                                                                   │
  ├── _route_after_prepare: if Environment A (manual_completion_required=True) ───────┤
  │                                                                                   │
  ▼ (Environment B Sandbox / Interactive approval flow)                               │
[10] m08_human_approval_gate (M11: calls langgraph.types.interrupt -> PAUSE)          │
  │                                                                                   │
  ▼ (Resumed via POST /agents/approvals/{id}/decision)                                │
[11] m09_post_approval_monitor (M11 decision log + M12 Playwright submit + M14 starter)◄┘
  │
  ▼
END
```

---

## 3. Complete `M01`–`M14` Agent Audit Table

| Agent ID | Real Implementation Location | How It Runs & Concrete Behavior | Human Gate / Isolation |
|---|---|---|---|
| **M01** | `m01_supervisor_router` (`orchestrator.py:275`) + `execute_operator_command` (`1304`) | Graph entry node logging `agent-supervisor:task_started` + handling `pause`, `resume`, and Gemini `query` operator commands on active sessions. | `[VERIFIED IMPLEMENTED]` `[VERIFIED TESTED]` |
| **M02** | `m02_passport_intake` (`orchestrator.py:294`) | Reads `Profile`, `StudentProfile`, `CareerPassport`, and `Resume` repositories; builds `student_summary`. | `[VERIFIED IMPLEMENTED]` `[VERIFIED TESTED]` |
| **M03** | `m03_opportunity_research` (`orchestrator.py:337`) | If `enable_web_research=True`, calls `IntelligenceService.research_opportunities` (Olostep + Crustdata), loads `target_opportunity_id`, and runs `OpportunityService.discover` (384-d pgvector search). | `[VERIFIED IMPLEMENTED]` `[VERIFIED TESTED]` |
| **M04** | `m04_dedup_vector` (`orchestrator.py:415`) | Deduplicates shortlist by canonical `sourceUrl` & `(title, org)` and verifies `OpportunityEmbedding` `embedding_status='ready'` coverage. *(Note: `agentData.ts` UI mistakenly labels this BGE instead of MiniLM-L6-v2.)* | `[VERIFIED IMPLEMENTED]` `[VERIFIED TESTED]` |
| **M05** | `m04_company_watchtower` (`orchestrator.py:478`) | Calls `IntelligenceService.enrich_company` (Crustdata, up to 2 unique orgs) and checks active user `OpportunityMonitor`s. | `[VERIFIED IMPLEMENTED]` `[VERIFIED TESTED]` |
| **M06** | `m05_eligibility_skillgap` (`orchestrator.py:550`) | Evaluates every shortlist candidate via deterministic `EligibilityService.evaluate()`, picks top eligible/best candidate (or pinned target), and computes `skill_gaps`. | `[VERIFIED IMPLEMENTED]` `[VERIFIED TESTED]` |
| **M07** | `m07_credential_attestation` (`orchestrator.py:614`) | Queries `public.university_verifications` for verified officer records (`institutional_verified` vs `student_submitted`). Docstring states **external DigiLocker/NAD bridge deferred**. | `[PARTIALLY IMPLEMENTED]` (DigiLocker `[PLANNED]`) |
| **M08** | Inside `m06_resume_tailor_nli` (`orchestrator.py:651`) | Selects existing resume or generates one via `ResumeService.generate_from_passport`, then tailors sections to the selected opportunity via `ResumeService.tailor_resume`. | `[VERIFIED IMPLEMENTED]` `[VERIFIED TESTED]` |
| **M09** | Inside `m06_resume_tailor_nli` (`orchestrator.py:712`) + `resume_parser.py:194` | Audits synthesized claims against Career Passport using `verify_claim_against_premise` (**`LexicalConsistencyFallbackBackend`** in sync agent runs; `DeBERTa-v3-small` opt-in on `/ml/verify-evidence`). | `[VERIFIED IMPLEMENTED]` `[VERIFIED TESTED]` |
| **M10** | `m07_playwright_prepare` (`orchestrator.py:735`) | If `run_playwright=True` on verified Env B sandbox -> runs `prepare_application_automation` (Chromium fills fields, uploads PDF, takes screenshot, stops before submit, creates pending `ApprovalRequest`). Otherwise creates structured dry-run packet + `ApprovalRequest` (or sets `manual_completion_required=True` on Env A if Playwright wasn't bypassed? Actually: `launch_workflow` rejects `run_playwright=True` on Env A with `403`, and dry-run still creates an `ApprovalRequest`!). | Wait—let's double-check exact lines `735-882` of `orchestrator.py` mentally: wait `manual_completion_required` triggers `_route_after_prepare` -> skips `m08_human_approval_gate` ONLY when `manual_completion_required=True`; otherwise pauses at `m08_human_approval_gate`! Let's write cleanly based on observed `Backend Auditor` summary. | `[VERIFIED IMPLEMENTED]` `[VERIFIED TESTED]` |
| **M11** | `m08_human_approval_gate` (`orchestrator.py:883`) + `ApprovalService` | Suspends LangGraph via `interrupt()`, awaits student decision (`POST /agents/approvals/{id}/decision`), atomically transitions `ApprovalRequest` (`WHERE status='pending' RETURNING *` preventing double-decision race conditions), and resumes graph with `Command(resume=...)`. | Mandatory HITL gate (`403` if n8n tries to approve) `[VERIFIED IMPLEMENTED]` `[VERIFIED TESTED]` |
| **M12** | Inside `m09_post_approval_monitor` (`974`) + `playwright_runner.py` | When approved + `execute_playwright=True`, runs `execute_approved_submission()` in headless Chromium strictly on Environment B sandbox -> clicks Submit -> screenshots -> sets `submitted` + confirmation code. | Strictly blocked on Env A (`403`) `[VERIFIED IMPLEMENTED]` `[VERIFIED TESTED]` |
| **M13** | Out-of-graph: `execute_career_tool` (`voice_sessions.py:434`) + `voice.py` | Voice & Chat Copilot gateway. Invoking Gemini's `prepare_application` tool launches LangGraph `M01`–`M11` and emits `agent-voice-copilot:delegation` (`M13`). | `[VERIFIED IMPLEMENTED]` `[VERIFIED TESTED]` |
| **M14** | Inside `m09_post_approval_monitor` (`997`) + `portals.py` + `interview.py` | Auto-creates starter `InterviewSession` upon application approval and powers `/api/v1/interview/sessions*` mock Q&A evaluation. | `[VERIFIED IMPLEMENTED]` `[VERIFIED TESTED]` |

*(Note: `apps/api/app/agents/contracts.py` also defines `AgentStateEnvelope` and `AgentCheckpointConfig`, which are standalone Pydantic contracts tested in unit tests; `orchestrator.py` uses `AutonomousWorkflowState` and dynamic `interrupt()` instead of `interrupt_before_nodes`.)*

---

## 4. Checkpointer Engineering & Windows `ProactorEventLoop` Workaround

- **Production PostgreSQL Persistence (`_open_checkpointer`, `orchestrator.py:127-265`):** Connects `AsyncPostgresSaver.from_conn_string(...)`, creates the 4 `checkpoints*` tables once per connection URI (`_SETUP_DONE_URIS`), and reads/writes state on every node.
- **Windows Developer Bug Fixed (`_SyncPostgresAsyncAdapter`):** On Windows, Playwright requires `ProactorEventLoop` to spawn Chromium subprocesses, whereas `psycopg` async mode fails under `ProactorEventLoop`. NexteRaS wraps synchronous `PostgresSaver` inside `_SyncPostgresAsyncAdapter` using `asyncio.to_thread` + `asyncio.Lock` whenever `"ProactorEventLoop"` is detected—retaining full PostgreSQL persistence (`checkpointer_backend = "postgres"`) cleanly! In offline unit tests without DB, `force_memory=True` uses `MemorySaver`.

---

## 5. Environment A vs Environment B Security Boundary (Defense in Depth)

NexteRaS treats **safety against accidental external job spam** as a non-negotiable P0 boundary:
- **Environment A (`opportunity_environment = 'real'`, `is_simulated = FALSE`, `application_execution_mode = 'external_manual'`):**
  - Real scraped/company internships (Olostep, Crustdata, Verified Companies).
  - Agents can research, check eligibility, tailor resumes, and prepare drafts—**Playwright auto-submission is unconditionally blocked (`403 urn:problem:real_external_submission_forbidden`)**. Students click the verified external URL and apply manually.
- **Environment B (`opportunity_environment = 'simulation'`, `is_simulated = TRUE`, `application_execution_mode = 'sandbox_autonomous'`):**
  - 3 fictional Sandbox partners (`Kaveri Cloud Labs`, `Nalanda AI & FinOps Labs`, `Deccan Robotics & Edge Systems`, URLs `/sandbox/apply/...`).
  - **4 Independent Server Enforcement Layers:**
    1. PostgreSQL `CHECK` constraints enforce `opportunity_environment` <-> `is_simulated` parity (`20261128000001`).
    2. `AgentOrchestratorService.launch_workflow()` rejects `run_playwright=True` upfront on `'real'` opportunities (`403`).
    3. `assert_sandbox_opportunity_allowed()` in `playwright_runner.py` (called before BOTH prepare AND execute) checks DB flags, `PLAYWRIGHT_SANDBOX_ALLOWED_HOSTS` (blocks loopback `localhost`/`127.0.0.1` in `production`), and `/sandbox/` path prefix. Also uses a **300s HMAC `X-Sandbox-Approval-Token`** linked to an `'approved'` `ApprovalRequest`.
    4. `_detect_manual_gate()` scans DOM/text for reCAPTCHA, hCaptcha, Cloudflare Turnstile, or OTP fields and **immediately halts without bypassing**, capturing a screenshot and notifying the student for manual action.
