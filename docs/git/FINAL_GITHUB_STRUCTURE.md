# NexteRaS (`sanjuskb/opportunity-os`) — Final GitHub Branch Structure & Workflow

**Repository:** `https://github.com/sanjuskb/opportunity-os`  
**Permanent Branch Count:** **7** (`main`, `develop`, `frontend`, `backend`, `ml`, `automation`, `database`)  
**Archival Tags:** `14` immutable `archive/pre-consolidation/*` tags preserving every original pre-consolidation branch tip.

---

## 1. Permanent Branch Topology & Responsibilities

```text
                             +---------------------------+
                             |           main            |
                             | Verified Production Release|
                             +---------------------------+
                                           ^
                                           | Release Promotion (Verified Integration)
                                           |
                             +---------------------------+
                             |          develop          |
                             | Complete Integrated Code  |
                             +---------------------------+
               ^             ^             ^             ^             ^
               |             |             |             |             |
        +----------+  +----------+  +----------+  +----------+  +----------+
        | frontend |  | backend  |  |    ml    |  |automation|  | database |
        +----------+  +----------+  +----------+  +----------+  +----------+
```

| Branch | Role & Scope | Primary Paths / Ownership | Protection / Governance |
|---|---|---|---|
| `main` | Final, fully integrated, tested, and verified production-ready application. | Entire repository (`apps/`, `ml/`, `supabase/`, `infra/`, `packages/`, `docs/`, `.github/`) | Protected (`required_approving_review_count: 1`, `allow_force_pushes: false`, `allow_deletions: false`, `enforce_admins: false`). Never commit directly during feature dev; updated only by promoting verified `develop`. |
| `develop` | Central integration development branch containing the complete NexteRaS application. | Entire repository | Protected (`required_approving_review_count: 1`, `allow_force_pushes: false`, `allow_deletions: false`, `enforce_admins: false`). Receives PRs/merges from the 5 component branches and runs full CI (`ci.yml`). |
| `frontend` | Focused Next.js 15 / React 19 UI, SSR Auth, Agent Control Center, Voice UI, 3D Hero, and shared TS client development. | `apps/web/**`, `packages/{api-client,design-tokens,shared-config,shared-types}/**`, frontend tests | Preserves full repository structure. Merges into `develop`. |
| `backend` | Focused FastAPI application, routers, domain services, repositories, auth/JWT, middleware, Redis/ARQ worker, and backend tests. | `apps/api/**`, backend Dockerfiles, backend tests | Preserves full repository structure. Merges into `develop`. |
| `ml` | Focused ML models (`minilm-nexteras-v1`), embeddings, vector search adapters, eligibility, ranking, NLI verification, multilingual pipeline, and evaluation scripts. | `ml/**`, `apps/api/app/ml/**`, ML tests & model configs | Preserves full repository structure and existing `ml` history (`d03aad0`, `6efef77`, `f14190d`). Merges into `develop`. |
| `automation` | Focused development for **both** automation engines: **LangGraph** (`M01`–`M14` `StateGraph`, `PostgresSaver`, M11 `interrupt()`, Playwright Env B sandbox) and **n8n** (all 15 `WF-00a`–`WF-10` blueprints, HMAC router, outbox dispatch, worker crons). | `apps/api/app/agents/**`, `apps/api/app/automation/**`, `apps/api/app/api/v1/{automation,n8n_internal,sandbox}.py`, `apps/api/app/services/automation_outbox.py`, `infra/n8n/**` | Preserves full repository structure. Merges into `develop`. |
| `database` | Focused Supabase & PostgreSQL development: schemas, all 14 migrations, RLS policies, functions/triggers, Storage policies, pgvector HNSW indexes, seeds, and DB tests. | `supabase/**`, `apps/api/app/db/**`, `apps/api/app/models/**`, DB & migration tests | Preserves full repository structure. Merges into `develop`. |

---

## 2. Standard Development Workflow

1. **Component Work:**
   - Check out the relevant component branch (`frontend`, `backend`, `ml`, `automation`, or `database`).
   - Sync latest shared contracts and integrated fixes from `develop`:
     ```powershell
     git fetch origin
     git merge origin/develop
     ```
   - Develop and run local component checks (`pnpm lint`, `pnpm type-check`, `pnpm test`, `ruff`, `mypy`, `pytest`).
   - Push to the component branch and open a Pull Request into `develop`.
2. **Integration (`develop`):**
   - `ci.yml` executes Frontend Checks (`type-check`, `lint`, `test`, `next build`), Backend & ML Checks (`ruff check`, `ruff format --check`, `mypy`, `pytest tests/unit`, offline `ml/tests`), and Security Checks (`gitleaks`).
   - Cross-component verification passes on `develop`.
3. **Production Release (`main`):**
   - Only after `develop` passes all integration, security, and build checks is `develop` promoted to `main` via fast-forward or release merge.
4. **Post-Release Component Sync:**
   - Fast-forward or merge `origin/develop` back into the 5 component branches so every component track stays synchronized with shared contracts and migrations.
