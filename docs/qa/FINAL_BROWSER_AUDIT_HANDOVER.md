# NexteRaS — Final Browser Audit Operational Handover

**Final Audited Commit:** `a6b8b6aaaa3de32b8edabaff3e4982c4fdb463c0` (`a6b8b6a` — prior to adding this final Phase 21 documentation commit)  
**Production URLs:** `https://nexteras.terrafluxapp.xyz` | `https://api.nexteras.terrafluxapp.xyz`

---

## 1. Repository & Branch Consolidation Integrity
- Exact **7 permanent branches** maintained and synchronized at `origin`: `main`, `develop`, `frontend`, `backend`, `ml`, `automation`, `database`.
- CI verification (`ci.yml`): all `4/4` checks (`frontend-verify`, `backend-verify`, `ml-verify`, `secret-scan`) green on both `main` and `develop`.

---

## 2. Production Configuration & State Left Clean
1. **Supabase Auth Template Change Kept (`bmaousfsdtqudvmbbhmb`):** Reset Password template uses `{{ .SiteURL }}/reset-password?token_hash={{ .TokenHash }}&type=recovery` with `{{ .Token }}` so `@bvrit.ac.in` email link scanners cannot invalidate single-use recovery links.
2. **Real Student Data Preserved (`demo.student@example.com`):** Real uploaded resume `my_resume.pdf` (`1d4fc29f-c2eb-4cdd-8f83-b0f73979cbc6`, `28422 B`) intact; canonical profile (`9.20` CGPA, `completenessScore: 45`, `skills: []`) & quiet hours (`22`–`7`) clean; `pendingApprovals: []`; `0` leftover Env A drafts.
3. **Environment B Sandbox Submissions Kept (`3` partners):**
   - Deccan (`f509054d-3721-41b8-9634-29f4cdb75691`): **`NX-SBX-2E1A39BE`**
   - Nalanda (`33623f61-22d7-4c7d-9593-301e2e18a259`): **`NX-SBX-2B2BB338`**
   - Kaveri (`9ca3a523-4898-44d4-baa8-bdb37d94ea14`): **`NX-SBX-9755FC7C`**

---

## 3. Immediate User Actions Requested
1. **n8n Cloud Tab 12 (`https://sanjusk.app.n8n.cloud`):** Sign back in on Tab 12 (redirected to `/signin` by read-only `/rest/workflows` check), inspect active `Workflows` (`15/15` + verify `Accept all data` / `inputSource: "passthrough"` on `WF-00b`–`WF-09b` for `BUG-013`), and inspect the `3` historical early production failure runs (`3.6%`).
2. **Optional Live Microphone Voice AI Test (`VOI-01`):** Open Voice Drawer on `/voice-ai`, click **Start Microphone**, approve Chrome mic access, and speak a brief query to complete live `WS /voice/stream` audio turn verification.
3. **Optional Company / University Write Verification (`PRT-01`, `PRT-02`):** If planning to demo recruiter or institutional portals live, sign in with verified `company` and `university` test accounts (`403` Student guards across all `7` routes already pass).
4. **Optional Cleanup (`OBS-02`):** Archive/resolve the historical `2026-12-01` `NEXTERAS-FRONTEND-1` Sentry test issue in Sentry EU.

---

## 4. Exact Regression Commands Verified (`task-1455` & `task-1463`)
```powershell
pnpm -r run lint
pnpm -r run type-check
pnpm -r run test

cd apps/api
.venv\Scripts\python.exe -m ruff check .
.venv\Scripts\python.exe -m ruff format --check .
.venv\Scripts\python.exe -m mypy app
.venv\Scripts\python.exe -m pytest tests/unit
.venv\Scripts\python.exe -m pytest tests/integration/test_ml_routes.py

cd ../..
ml\.venv\Scripts\python.exe -m pytest ml/tests/test_extraction.py ml/tests/test_multilingual.py ml/tests/test_eligibility.py ml/tests/test_verification.py ml/tests/test_ranking.py ml/tests/test_dataset_and_metrics.py ml/tests/test_services_and_registry.py --tb=short
```
