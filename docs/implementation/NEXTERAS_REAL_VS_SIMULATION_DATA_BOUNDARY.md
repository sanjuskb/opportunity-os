# NexteRaS — Environment A (Real-World) vs. Environment B (Sandbox) Data & Execution Boundary

## 1. Non-Negotiable Architecture Principle

Students must never confuse real external employer listings with NexteRaS's practice automation targets, and autonomous Playwright scripts must never submit applications to external companies without a student manually completing the external employer's own application workflow.

## 2. Database Schema Guarantees (`20261128000001_environments_sandbox_verification_governance.sql`)

```sql
CHECK (opportunity_environment IN ('real', 'simulation'))
CHECK (
    (opportunity_environment = 'simulation' AND is_simulated = TRUE)
    OR (opportunity_environment = 'real' AND is_simulated = FALSE)
)
CHECK (application_execution_mode IN ('external_manual', 'sandbox_autonomous', 'internal_direct'))
```

Every opportunity row carries explicit provenance columns:
- `opportunity_environment`: `'real'` | `'simulation'`
- `is_simulated`: `BOOLEAN` parity-enforced by constraint
- `source_type`: `'external_web'` | `'crustdata_job'` | `'company_portal'` | `'simulation_sandbox'`
- `simulation_company_id`: foreign key linking strictly to `public.simulation_companies`
- `application_execution_mode`: `'external_manual'` | `'sandbox_autonomous'` | `'internal_direct'`

## 3. Server-Side Execution Enforcement (Defense-in-Depth)

Client flags (`runPlaywright`, URL overrides) are untrusted. Enforcement occurs at **four independent layers**:

1. **Playwright Runner Gate (`assert_sandbox_opportunity_allowed` in [playwright_runner.py](file:///d:/ai%20career%20intelligence%20autonomous%20system/apps/api/app/automation/playwright_runner.py)):**
   - Invoked at entry to both `prepare_application_automation()` AND `execute_approved_submission()`.
   - Verifies `opp.opportunity_environment == "simulation"`, `opp.is_simulated is True`, and `opp.application_execution_mode == "sandbox_autonomous"`. Raises HTTP `403` (`urn:problem:real_external_submission_forbidden`) otherwise.
   - Verifies target URL hostname is strictly within `settings.sandbox_allowed_hosts` (`PLAYWRIGHT_SANDBOX_ALLOWED_HOSTS`, defaulting to `localhost,127.0.0.1`). External domains raise HTTP `403` (`urn:problem:sandbox_host_required`).
2. **LangGraph Orchestrator (`AgentOrchestratorService` in [orchestrator.py](file:///d:/ai%20career%20intelligence%20autonomous%20system/apps/api/app/agents/orchestrator.py)):**
   - `launch_workflow()` rejects `run_playwright=True` upfront on any `'real'` opportunity (`403`).
   - Node `m07_playwright_prepare` only invokes Chromium when `is_sandbox_opp` is verified against PostgreSQL; otherwise it prepares a tailored ATS resume packet and instructs the user to apply manually via the verified source link.
3. **Sandbox Portal Submissions API (`POST /api/v1/sandbox/submissions` in [sandbox.py](file:///d:/ai%20career%20intelligence%20autonomous%20system/apps/api/app/api/v1/sandbox.py)):**
   - Rejects any target opportunity lacking `opportunity_environment == 'simulation'` and `is_simulated == True` with HTTP `403`.
4. **UI Controls Separation:**
   - `/opportunities` separates **Real-World (Env A)** vs. **Sandbox (Env B)** tabs and cards.
   - `/opportunities/[id]` and `/applications` replace autonomous form preparation with `Apply on Official Portal` external links for `'real'` opportunities.

## 4. Seeded Environment B Fictional Partners

| Partner Name | Slug | Simulated Opportunity | Sandbox Application Path |
| --- | --- | --- | --- |
| **Kaveri Cloud Labs (NexteRaS Sandbox)** | `kaveri-cloud-labs-sandbox` | Distributed Systems Backend Intern (Sandbox) | `/sandbox/apply/kaveri-cloud-backend-intern` |
| **Nalanda AI & FinOps Labs (NexteRaS Sandbox)** | `nalanda-finops-sandbox` | Applied ML & LLM Engineer Intern (Sandbox) | `/sandbox/apply/nalanda-applied-ml-intern` |
| **Deccan Robotics & Edge Systems (NexteRaS Sandbox)** | `deccan-robotics-sandbox` | Full-Stack TypeScript & Telemetry Intern (Sandbox) | `/sandbox/apply/deccan-fullstack-intern` |
