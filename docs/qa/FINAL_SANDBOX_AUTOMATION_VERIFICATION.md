# NexteRaS — Final Application Preparation, Safety Boundary & Sandbox Automation Verification

**Audited Release:** `a6b8b6aaaa3de32b8edabaff3e4982c4fdb463c0` (`a6b8b6a`)  
**Routes & Services:** `/applications`, `/opportunities/[id]`, `/sandbox/companies`, `/sandbox/companies/[slug]`, `/sandbox/apply/[slug]`, `/agent-control-center`, `nexteras-api` Playwright Chromium runner

---

## 1. Environment A — Real-World External Safety Boundary (`APP-01`, `APP-02`)

| Test / Guard | Observed Result | Verdict |
|---|---|---|
| Real opportunity detail page (`19bdda09...` RingTrunk) | Displays explicit amber `ENVIRONMENT A — REAL-WORLD VERIFIED INTELLIGENCE` notice (`ringtrunk.com`), disables autonomous submit, offers manual `Apply on Official Portal` external link (never auto-clicked). | **PASS** |
| Env A autonomous execution blocks (`runPlaywright: true` / `prepare-automation`) | Both `POST /api/v1/agents/runs` and `POST /api/v1/applications/{id}/prepare-automation` on Env A returned **`403 Forbidden`** (`urn:problem:real_external_submission_forbidden`). | **PASS** |
| Unpinned `full_pipeline` leakage bug (`21d5573` -> `b43d278`) | **Defect Caught:** Launching `LAUNCH PIPELINE` without `targetOpportunityId` originally let `M03`/`M06` pick an Env A listing (`in.indeed.com`). **Fix:** `orchestrator.py` now prefers `environment="simulation"` discovery for unpinned `full_pipeline` (retested cleanly selecting `Kaveri` Sandbox), and pinned Env A stops at `requires_manual_completion` with **`approvalRequestId: null`**. *(Leaked draft `ec215bc3...` was rejected and deleted `204`.)* | **RETEST PASSED** |
| `/applications` hydration beyond item `50` (`21d5573` + `8e057ec` -> `b43d278`) | **Defect Caught:** `/applications` previously joined cards using only `/opportunities?limit=50`, leaving `19bdda09...` showing raw UUID and misleading `"Prepare Sandbox Form"` text. **Fix:** Hydrated opportunity metadata directly on `ApplicationRecord` (`common.py`, `services/applications.py`) + fail-closed `manual_external` check. **Retest:** RingTrunk draft rendered `"Agentic AI Intern at RingTrunk"` + `"Apply Externally (Manual)"` (`0` errors), then deleted (`204`). | **RETEST PASSED** |

---

## 2. Environment B — Fictional Sandbox Portals (`APP-03`)

All 3 allowlisted Environment B partners under `/sandbox/companies` rendered cleanly (`0` console errors, `0` Chromium form a11y warnings after `#resume_id`, `#relocation_ok`, `#cgpa` `9.20` prefill, and `why_interested` `FormData` fixes in `8e057ec` -> `b43d278`) and now have verified `submitted` (`sandbox_portal`) records:

| Partner (Company ID) | Opportunity ID | Submission Path | Application ID | Confirmation Receipt |
|---|---|---|---|---|
| **Deccan Robotics & Edge Systems** (`b0000000-...0103`) | `a0000000-...0103` | Direct portal (`/sandbox/apply/deccan-fullstack-intern`) | `f509054d-3721-41b8-9634-29f4cdb75691` | **`NX-SBX-2E1A39BE`** |
| **Nalanda AI & FinOps Labs** (`b0000000-...0102`) | `a0000000-...0102` | Autonomous Playwright M01–M11 -> `Approve & Resume Agent` -> Submit | `33623f61-22d7-4c7d-9593-301e2e18a259` | **`NX-SBX-2B2BB338`** |
| **Kaveri Cloud Labs** (`b0000000-...0101`) | `a0000000-...0101` | Dry-Run M11 -> `Approve` (`200`) -> `Execute Approved Submit` (`200`) w/ Playwright required-field fallback | `9ca3a523-4898-44d4-baa8-bdb37d94ea14` | **`NX-SBX-9755FC7C`** |

---

## 3. Headless Playwright & M11 Human-Approval Gate (`APP-04`)

- **Critical Infrastructure Fix (`21d5573` -> `b43d278`):** `infra/docker/Dockerfile.api` previously omitted Chromium system deps (`libatomic1` and `playwright install chromium --only-shell --with-deps`), crashing `runPlaywright: true`, `/prepare-automation`, and `/execute-approved` with `Connection closed while reading from the driver`. Installing Chromium in `Dockerfile.api` + `--no-sandbox`/`--disable-dev-shm-usage` resolved all Playwright runs in `nexteras-api`.
- **Two-Step Playwright Fallback Fix (`a7e2f26` & `79bdd23` -> `a6b8b6a`):**
  1. Dry-run M11 runs (`runPlaywright: false`) did not persist questionnaire text/phone/availability inputs for `/execute-approved`, causing Kaveri's `b43d278` submit check to finish with `confirmationCode: null`. Added `_build_candidate_field_map` fallback in `playwright_runner.py` and approved-status priority in `services/applications.py`.
  2. Added `Playwright Post-Submit Screenshot` vs `Playwright Pre-Submit Screenshot` captioning (`applications/page.tsx`).
- **Live Verification Evidence (`b43d278` & `a6b8b6a`):**
  - **Nalanda Pre-Submit Pause (`b43d278`):** `sessionId: 3fa64f6c...`, `approvalRequestId: fbe81387...` halted strictly in `ready_for_review` with `Prepared Form Packet Preview` and screenshot `af0df781-857f-4b62-bd78-a86c5cdf5354` (`158604` B PNG, `1280x1133`) showing filled fields and attached resume prior to submit. Clicking `Approve & Resume Agent` returned `200`, produced `NX-SBX-2B2BB338` and post-submit screenshot `8e21f2a4...` (`103309` B PNG, `1280x720`).
  - **Kaveri Fallback Submit (`a6b8b6a`):** Dry-run M11 (`215f54f1...`, approval `3174268d...`) -> `Approve` (`200`) -> `Execute Approved Submit` (`POST .../execute-approved` `200`) submitted cleanly with **`NX-SBX-9755FC7C`** and **`Playwright Post-Submit Screenshot`** (`517bfcea-c376-418f-9272-46ab1c0721fb`, `102675` B PNG, `1280x720`) displaying `"Application Confirmed (Sandbox Simulation)"` across hard reload.
- **Operational Nuances Noted:**
  1. `test-results/screenshots/*.png` resides on ephemeral Railway container storage, so older pre-restart PNGs (e.g., `8e21f2a4...` from `b43d278`) return a graceful fallback banner on HTTP `404` while newly captured PNGs (`517bfcea...` on `a6b8b6a`) render `200 image/png`. *(Moving screenshot blobs to private Supabase Storage is logged as a `P3` durability improvement.)*
  2. When re-running dry-run M11 on an already-`submitted` application (`9ca3a523...`), `/applications` keeps `status="submitted"` (preventing duplicate `Execute Approved Submit` CTA on already-submitted rows; fresh `ready_for_review`/`approved` rows render the button cleanly).
