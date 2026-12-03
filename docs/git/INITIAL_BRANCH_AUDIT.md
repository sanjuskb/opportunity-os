# NexteRaS (`sanjuskb/opportunity-os`) — Initial Git Forensic Branch Audit

**Audit Timestamp:** `2026-12-03`  
**Remote Repository:** `https://github.com/sanjuskb/opportunity-os.git` (`origin`)  
**Default Branch:** `main` (protected)  
**Active Checked-Out Branch at Audit Start:** `feat/nexteras-complete-architecture` (`15fbf88205c2eeac5d24057e3ca3a4e302a09d02`)  
**Total Commits in Repository:** `67` reachable commits (`git rev-list --all --count`)  
**Existing Tags Prior to Consolidation:** `0` (`git tag -l` and GitHub `/tags` empty)  
**Open Pull Requests:** `0` (PRs `#1`–`#6`, `#10`–`#14` `MERGED`; PRs `#7`–`#9` `CLOSED`)  

---

## 1. Pre-Execution Safety & Working Tree Inspection

1. **Repository & Transport:** `origin` points to `https://github.com/sanjuskb/opportunity-os.git`. Local Git default `http.sslbackend=schannel` fails against the local HTTPS proxy CA (`SEC_E_UNTRUSTED_ROOT`); passing `-c http.sslBackend=openssl` uses `GIT_SSL_CAINFO` cleanly without disabling TLS verification. GitHub CLI (`gh`) is authenticated as `sanjuskb`.
2. **Ongoing Operations:** `.git` contains no `MERGE_HEAD`, `REBASE_HEAD`, `CHERRY_PICK_HEAD`, `BISECT_LOG`, or locked worktrees (`git worktree list` shows only `D:/ai career intelligence autonomous system`). `git stash list` is empty. Only `git fsmonitor--daemon` is active on the repo.
3. **Branch Protections on GitHub:**
   - `main` (`protected: true`): `required_approving_review_count: 1`, `enforce_admins: false`, `allow_force_pushes: false`, `allow_deletions: false`.
   - `develop` (`protected: true`): `required_approving_review_count: 1`, `enforce_admins: false`, `allow_force_pushes: false`, `allow_deletions: false`.
   - Repository rulesets (`gh api .../rulesets`): `[]`.
4. **Working Tree & Untracked Files:**
   - Tracked modifications / staged changes: **None**.
   - Untracked non-ignored files: `docs/technical-ownership/` (`16` markdown architecture & audit files created `2026-12-03 10:51–10:58 IST`, scanned clean for secrets).
   - Ignored files verified preserved outside Git: `.env`, `apps/web/.env.local`, `logs/env_backups/*.bak`, `apps/api/.venv/`, `ml/.venv/`, `node_modules/`, `ml/artifacts/`, `ml/datasets/raw|processed*`. Zero `.env` or secret files are tracked (`git ls-files` secret scan clean).

---

## 2. Complete Branch Inventory (Local + Remote-Tracking + GitHub)

At audit start, GitHub holds **11 remote branches** and the local repository holds **12 branches** (11 corresponding branches plus 1 local-only branch `fix/runtime-e2e-verification`, with `ramaraju` and `integrate/ml-pipeline` out of sync with `origin`).

| # | Branch Name | Local Tip | Remote (`origin/*`) Tip | Latest Commit Date | Author | Latest Commit Subject | Sync State & Merge/PR Disposition |
|---|---|---|---|---|---|---|---|
| 1 | `main` | `15fbf88` | `15fbf88` | `2026-12-03 09:15:52 +0530` | `sanjuskb` | `docs(qa): add final production verification, security, and handover reports` | Identical to `develop` (`15fbf88`). Protected production branch. |
| 2 | `develop` | `15fbf88` | `15fbf88` | `2026-12-03 09:15:52 +0530` | `sanjuskb` | `docs(qa): add final production verification, security, and handover reports` | Complete current integration tip (`15fbf88`). Protected integration branch. |
| 3 | `feat/nexteras-complete-architecture` | `15fbf88` | `15fbf88` | `2026-12-03 09:15:52 +0530` | `sanjuskb` | `docs(qa): add final production verification, security, and handover reports` | Identical commit & tree to `develop`/`main` (`15fbf88`), holds `17` post-PR #14 commits (`146b72b..15fbf88`). |
| 4 | `feat/ws8-autonomous-agents` | `4344f84` | `4344f84` | `2026-11-27 17:50:23 +0530` | `sanjuskb` | `feat(ws8): implement autonomous 9-agent LangGraph orchestrator, M11 resume & live UI telemetry` | Squash-merged into `develop` via PR #14 (`ef47b31`). Tree identical to `ef47b31`; superseded by `15fbf88`. |
| 5 | `fix/runtime-e2e-verification` | `4344f84` | *(local only)* | `2026-11-27 17:50:23 +0530` | `sanjuskb` | `feat(ws8): implement autonomous 9-agent LangGraph orchestrator, M11 resume & live UI telemetry` | Local-only ref identical to `4344f84`. Subsequent E2E fixes committed in `146b72b..15fbf88`. |
| 6 | `feat/phase0-1-core-infra` | `74cecdb` | `74cecdb` | `2026-11-27 16:48:44 +0530` | `sanjuskb` | `fix(ci): set PYTHONPATH for ml-verify and scope gitleaks allowlist to generic-api-key rule` | Squash-merged into `develop` via PR #13 (`d7ccac9`). Tree identical to `d7ccac9`; superseded by `15fbf88`. |
| 7 | `integrate/ml-pipeline` | `6a7c9ec` | `e41866b` | `2026-11-26 21:03:48 +0530` | `sanjuskb` / `sanjay kumar` | Local: `integrate(ml): consolidate NexteRaS ML pipelines...`; Remote: `Merge branch 'develop' into integrate/ml-pipeline` | Local `6a7c9ec` is behind `origin/integrate/ml-pipeline` (`e41866b`) by 3 commits (`9ecfaaa`, `c345420`, `e41866b`). Remote `e41866b` squash-merged via PR #12 (`b4c1521`). |
| 8 | `integrate/backend-supabase` | `b44e9ce` | `b44e9ce` | `2026-11-26 20:52:39 +0530` | `sanjuskb` | `integrate(backend): consolidate Ramaraju FastAPI, Supabase schema, JWT auth, and ARQ worker onto develop` | Squash-merged into `develop` via PR #11 (`c345420`). Superseded by `15fbf88`. |
| 9 | `integrate/frontend-auth` | `309bee8` | `309bee8` | `2026-11-26 20:48:51 +0530` | `sanjuskb` | `feat(web): consolidate modern NexteRaS frontend with Supabase Auth & api-client refresh` | Squash-merged into `develop` via PR #10 (`9ecfaaa`). Superseded by `15fbf88`. |
| 10 | `ml` | `f14190d` | `f14190d` | `2026-11-25 22:39:03 +0530` | `sanjuskb` | `feat(ml): fine-tune MiniLM v1 on CPU, harden ML services, integrate FastAPI/LangGraph E2E, and complete verification report` | `3` ML commits (`d03aad0`, `6efef77`, `f14190d`) on top of `a8022a3`. Integrated via `integrate/ml-pipeline` (`6a7c9ec`) -> PR #12 (`b4c1521`). |
| 11 | `ramaraju` | `2242d24` | `aa19954` | Local: `2026-11-23`; Remote: `2026-11-26 17:39:14 +0530` | `sanjuskb` / `Sanjeeth` | Local: `docs(repo): add branch audit report...`; Remote: `feat(auth): complete Supabase authentication integration` | Local `2242d24` is ancestor of `15fbf88` (`4` commits behind `origin/ramaraju`). Remote `aa19954` holds `4` backend/DB commits (`dafbb36`..`aa19954`), integrated via PR #11 (`c345420`). |
| 12 | `sanju` | `a8022a3` | `a8022a3` | `2026-11-25 18:54:29 +0530` | `sanjuskb` | `feat(branding): rebrand frontend as NexteRaS` | `12` commits (`ad17cb9`..`a8022a3`), integrated into `develop` via PRs #4 (`52ffca3`), #5 (`d641288`), and #6 (`bfea709`). |

### Historical Already-Pruned PR Refs (`refs/pull/*/head`)
- **PR #1** (`antigravity/architecture-qa` -> `b5cf2e2`, merged `e1f28c8`): QA audit, CI hardening, ESLint, Pytest config.
- **PR #2** (`antigravity/frontend-architecture` -> `81ebd94`, merged `e333d7f`): Phase 5 frontend blueprint docs.
- **PR #3** (`antigravity/phase-5-finalization` -> `f124e03`, merged `d1c8a78`): 3D hero register, WS auth, ML strategy.
- **PR #7, #8, #9** (`integrate/pr1-frontend-auth`, `integrate/pr2-backend-supabase`, `integrate/pr3-ml-pipeline`): Closed and replaced by PRs #10, #11, #12 (`9e727b9`, `0f3932e`, `0f9fde5` verified no unique missing files vs `15fbf88`).

---

## 3. Forensic Diff & Code-Preservation Verification

Because GitHub PRs `#5`, `#6`, `#10`, `#11`, `#12`, `#13`, `#14` were **squash-merged**, `git log 15fbf88..<branch>` lists commits whose SHA hashes are not direct graph ancestors of `15fbf88`, even though their trees were merged into `develop`. Forensic tree and Python AST verification confirmed:

1. **Missing Files Check (`git diff --name-only --diff-filter=A 15fbf88 <branch>`):** Across ALL `11` remote branches, local `fix/runtime-e2e-verification`, local `ramaraju`, local `integrate/ml-pipeline`, and closed PRs #7–#9, **0 files exist in any branch that are absent from `15fbf88`**.
2. **Exact Tree Parity of Squash-Merged PRs:**
   - `git diff a8022a3 bfea709` (`sanju` vs PR #6): **0 bytes diff**.
   - `git diff 309bee8 9ecfaaa` (`integrate/frontend-auth` vs PR #10): **0 bytes diff**.
   - `git diff e41866b b4c1521` (`origin/integrate/ml-pipeline` vs PR #12): **0 bytes diff**.
   - `git diff 74cecdb d7ccac9` (`feat/phase0-1-core-infra` vs PR #13): **0 bytes diff**.
   - `git diff 4344f84 ef47b31` (`feat/ws8-autonomous-agents` vs PR #14): **0 bytes diff**.
3. **Python AST Verification of Reconciled Branches:**
   - `origin/ramaraju` (`aa19954`) vs `integrate/backend-supabase` (`b44e9ce`) across `apps/api` and `supabase`: `supabase/` diff is **0 bytes**; Python AST comparison across all 27 modified `.py` files showed **0 functional AST diffs** except 1 test string sanitization in `apps/api/tests/unit/test_auth_jwt.py` for gitleaks compliance (all other diffs were `ruff format` line-wrapping).
   - `origin/ml` (`f14190d`) vs `integrate/ml-pipeline` (`6a7c9ec`) across `ml/`: **0 Python AST diffs** in `ml/`; `ml/pyproject.toml` and `ml/requirements.txt` added backend/pgvector deps, and `apps/api/app/ml/__init__.py` added lazy `CanonicalEmbeddingAdapter` exports.
4. **Unreachable Reflog/WIP Objects Check (`git fsck --no-reflogs --unreachable`):**
   - `7b34b81` (`antigravity/3d-hero-asset-research`), `90030e5`, `b4bc832`, `d867a8f`, `bf05213`: verified all files and subsequent fixes are fully represented in `15fbf88`.

---

## 4. Branch-to-Component Consolidation Mapping

| Existing Branch | Unique / Primary Contributions | Target Component Branch(es) | Integration Target | Cleanup Disposition |
|---|---|---|---|---|
| `main` (`15fbf88`) | Production release baseline | `main` | `main` | Keep permanent |
| `develop` (`15fbf88`) | Integrated platform codebase | `develop` | `develop` -> `main` | Keep permanent |
| `sanju` (`a8022a3`) | Next.js 15 app, 3D robot/hero, Agent Control Center UI, NexteRaS rebrand | `frontend` | `develop` | Tag & delete |
| `integrate/frontend-auth` (`309bee8`) | Supabase SSR auth, Edge middleware, OAuth/PKCE, `@opportunity-os/api-client` refresh | `frontend` | `develop` | Tag & delete |
| `ramaraju` (`aa19954` remote / `2242d24` local) | FastAPI foundation, JWT verifier, ARQ worker, pgvector embeddings, RLS migrations (`20261126000001`–`004`) | `backend`, `database` | `develop` | Tag & delete |
| `integrate/backend-supabase` (`b44e9ce`) | Reconciled FastAPI + Supabase RLS + ARQ worker onto `develop` | `backend`, `database` | `develop` | Tag & delete |
| `ml` (`f14190d`) | CPU MiniLM v1 fine-tuning, extraction, eligibility, ranking, multilingual, NLI, evaluation | `ml` | `develop` | Keep permanent (`ml`), update via merge |
| `integrate/ml-pipeline` (`e41866b` remote / `6a7c9ec` local) | Reconciled `ml/` package, `CanonicalEmbeddingAdapter`, LangGraph adapter, API routes | `ml`, `backend`, `automation` | `develop` | Tag & delete |
| `feat/phase0-1-core-infra` (`74cecdb`) | Phases 0–9 core, voice/9-lang, portals, Watchtower, n8n outbox/workflows, Docker/CI, migrations (`20261127*`) | `backend`, `frontend`, `automation`, `database`, `ml` | `develop` | Tag & delete |
| `feat/ws8-autonomous-agents` (`4344f84`) | 9-agent LangGraph `StateGraph`, `PostgresSaver`, M11 interrupt gate, Playwright Env B runner, telemetry UI | `automation`, `frontend`, `backend`, `database` | `develop` | Tag & delete |
| `fix/runtime-e2e-verification` (`4344f84`) | Local verification alias at `4344f84` (subsequent fixes in `146b72b..15fbf88`) | `automation`, `develop` | `develop` | Tag & delete (local) |
| `feat/nexteras-complete-architecture` (`15fbf88`) | Post-PR #14 E2E fixes, LangGraph parity, Sentry/PostHog, Next.js 15.5.29 / React 19.0.9 CVE fix, 15 n8n workflows, Gemini failover, final QA docs | `frontend`, `backend`, `ml`, `automation`, `database`, `develop`, `main` | `develop` -> `main` | Tag & delete |
