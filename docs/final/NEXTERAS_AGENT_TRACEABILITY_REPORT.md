# NexteRaS — Multi-Agent M01–M14 Traceability & LangGraph Report

**Orchestrator:** `apps/api/app/agents/orchestrator.py` (`AutonomousWorkflowState`, `PostgresSaver`)
**Control Center UI:** `apps/web/src/components/agent-control/{agentData,useAgentControlStore}.ts`
**Browser Trace Verification:** `2026-11-28T19:15:25Z` -> `2026-11-28T19:17:52Z` (`15` persisted `agent_events`, `14` distinct node identifiers observed for User A)

---

## 1. End-to-End Agent Inventory & Grounded Implementation Matrix (M01–M14)

All 14 nodes defined in `apps/web/src/components/agent-control/agentData.ts` map cleanly to `Implemented Backend` components with honest `idle` initial telemetry (`executionCount: 0`, `INITIAL_EVENTS = []`, zero hardcoded fake student/company strings):

| Code | Graph ID / Registry Name | Backend Responsibility & Concrete Implementation | Verification Status |
| :--- | :--- | :--- | :--- |
| **M01** | `agent-supervisor` (`Supervisor Intent Agent`) | `AgentOrchestratorService` routes `full_pipeline`, `discovery`, `resume_tailoring`, `application_prepare` in `orchestrator.py` | **Verified** (`agent-supervisor` event persisted in E2E & integration tests) |
| **M02** | `agent-workflow-engine` (`Workflow State Coordinator`) | `StateGraph` + `PostgresSaver` checkpoints (`checkpoints`, `checkpoint_blobs`, `checkpoint_writes`, `checkpoint_migrations`) via `_open_checkpointer` with single-yield exception guards | **Verified** (`agent-workflow-engine` persisted; crash-safe resume tested) |
| **M03** | `agent-discovery` (`Opportunity Discovery Agent`) | Calls `OpportunityService.discover` (+ optional `IntelligenceService.research_opportunities`) to build candidate shortlist | **Verified** (`agent-discovery` persisted in E2E) |
| **M04** | `agent-dedup-vector` (`Deduplication & Vector Indexer`) | Deduplicates URL/title+org keys and inspects `public.opportunity_embeddings` `embedding_status='ready'` (`pgvector` `384`-d) | **Verified** (`agent-dedup-vector` persisted in E2E; unit & integration tested) |
| **M05** | `agent-monitor` (`Portal Monitoring Shuttle`) | Watchtower `OpportunityMonitor` persistence & delta alert generation (`IntelligenceService` + `/api/v1/watchtower/monitors`) | **Verified** (`agent-monitor` persisted in E2E; S13 monitor created) |
| **M06** | `agent-eligibility` (`Deterministic Eligibility Agent`) | `EligibilityService.evaluate_loaded` evaluates CGPA, graduation year, degree, branch, active backlogs, location, skill overlap | **Verified** (`agent-eligibility` persisted in E2E; S07 detail tested) |
| **M07** | `agent-digilocker` (`University Credential Verification`) | Inspects `public.university_verifications` attestation table via Portal / Orchestrator (`DigiLocker/NAD` external bridge deferred) | **Verified** (`agent-digilocker` persisted in E2E; officer portal verified) |
| **M08** | `agent-resume` (`ATS Resume Intelligence Agent`) | `ResumeService` synthesizes/tailors resume from Canonical Career Passport into `public.resumes` | **Verified** (`agent-resume` persisted in E2E; S08 PDF/DOCX exported) |
| **M09** | `agent-nli-verifier` (`Hallucination NLI Gate`) | `verify_claim_against_premise` (`EvidenceVerificationService` + numeric/token grounding checks) strips ungrounded claims | **Verified** (`agent-nli-verifier` persisted in E2E; hallucination unit tests pass) |
| **M10** | `agent-form-mapper` (`Application Form Mapper`) | `prepare_application_automation` maps student canonical fields into DOM selectors inside Environment B form | **Verified** (`playwright_runner` / form prepare telemetry persisted) |
| **M11** | `agent-approval-gate` (`Human-in-the-Loop Safety Gate`) | LangGraph `interrupt(...)` pauses BEFORE `submit_application` (`human_approval_gate`), creating pending `approval_requests` row + cryptographic sandbox token | **Verified** (`agent-approval-gate` & `human_approval_gate` persisted; approve & reject paths tested) |
| **M12** | `agent-playwright` (`Playwright Sandbox Executor`) | `execute_approved_submission` resumes after M11 approval ONLY for whitelisted `PLAYWRIGHT_SANDBOX_ALLOWED_HOSTS`, submits form, captures receipt screenshot & wipes storage | **Verified** (`agent-playwright` & `playwright_runner` persisted; receipt verified) |
| **M13** | `agent-voice-copilot` (`Multilingual Voice Copilot`) | `VoiceSessionService` + `ConversationService` + `GeminiLiveRelay` (`/api/v1/ai/chat`, `/api/v1/voice/stream`) with 9-language support & 9 career tools | **Verified** (`S12` live Drawer + `N09` 253-char Hindi WS turn) |
| **M14** | `agent-interview-ai` (`Mock Interview Intelligence Agent`) | `create_starter_interview_session` provisioned upon M11 approval & interactive `/api/v1/interview/sessions` + `/respond` rubric scoring | **Verified** (`agent-interview-ai` persisted in E2E; `2` interview sessions in DB) |

---

## 2. Human-in-the-Loop (`M11`) Safety Gate & Resume Architecture

1. **Pre-Submit Freeze**: On `POST /api/v1/agents/runs` (`workflowType: "full_pipeline"` targeting Sandbox opportunity `a0000000-0000-0000-0000-000000000103`), LangGraph advances M01–M10, runs `prepare_application_automation` to capture a pre-submit DOM screenshot in `browser_execution_logs`, creates an `approval_requests` row (`status='pending'`), updates the application to `ready_for_review`, and halts inside `human_approval_gate`.
2. **Environment A Hard Prohibition**: Calling `POST /api/v1/applications/{id}/prepare-automation` or triggering Playwright on any `opportunity_environment='real'` opportunity is rejected deterministically with HTTP `403 Forbidden` (verified in Negative Path `N06`).
3. **Rejection Abort Safety**: Sending `POST /api/v1/agents/approvals/{id}/decision` with `approved: false` and `executeSubmission: true` marks approval `rejected`, aborts LangGraph resume execution cleanly, and leaves `user_b_submitted_after_m11_reject = 0` (`N07`).
4. **Approved Resume Execution**: Approving (`approved: true`) resumes the LangGraph thread from the persisted PostgreSQL checkpoint (`Command(resume=...)`), verifies the approval token against `verify_sandbox_token_for_approval`, submits the sandbox form via headless Chromium, records the `NX-*` confirmation receipt, transitions the application to `submitted`, and provisions an `M14` interview session (`S10`).

---

## 3. Live Chrome E2E Telemetry Verification

From `e2e_trace_report.json` (`started_at: 2026-11-28T19:15:25Z`, `finished_at: 2026-11-28T19:17:52Z`):

- **User A Agent Sessions:** `1` (`agent_sessions`)
- **User A Total Agent Events:** `15` (`agent_events`)
- **Observed Distinct `node_name` Values (`14`):** `agent-approval-gate`, `agent-dedup-vector`, `agent-digilocker`, `agent-discovery`, `agent-eligibility`, `agent-interview-ai`, `agent-monitor`, `agent-nli-verifier`, `agent-playwright`, `agent-resume`, `agent-supervisor`, `agent-workflow-engine`, `human_approval_gate`, `playwright_runner`.
- **UI Honesty Check:** Initial load of `/agent-control-center` (`08_agent_control_center_graph.png`) displays zero phantom demo shuttles or synthetic event history until real backend sessions run.
