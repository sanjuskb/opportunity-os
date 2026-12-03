# 03 — Backend Architecture (`apps/api/`)

The NexteRaS backend is an asynchronous **Python 3.12+** application built with **FastAPI**, **SQLAlchemy 2.0 (`asyncpg`)**, **LangGraph**, **ARQ + Redis**, and **Playwright**. It follows a layered architecture (**Routers -> Dependencies -> Services -> Repositories -> SQLAlchemy ORM / Integrations**) so business rules, ownership checks, and database SQL never leak directly into HTTP handlers.

---

## 1. Application Initialization & Request Pipeline (`apps/api/app/main.py`)

`create_application()` in `apps/api/app/main.py:18-76` initializes the API service as follows:

1. **Configuration Validation (`app/core/config.py:7-198`):**
   - Loads `Settings` via Pydantic Settings. In `ENVIRONMENT=production`, `enforce_production_safety()` **fails closed** at boot if `DEBUG=True`, `SUPABASE_URL`/`SUPABASE_JWT_ISSUER` is empty, `REDIS_URL` is empty, or `N8N_WEBHOOK_BASE_URL` is configured with `<32`-char `WEBHOOK_HMAC_SECRET` / `N8N_SERVICE_TOKEN`.
2. **Observability Setup (`app/core/observability.py`):**
   - Initializes Sentry (`FastApiIntegration`, `HttpxIntegration`, `traces_sample_rate=0.1` in prod, `send_default_pii=False`) and PostHog (`disable_geoip=True`, disabled automatically under pytest unless `force_in_tests=True`) with recursive PII, token, and inline email regex scrubbers.
3. **Lifespan Resources (`main.py:24-52`):**
   - **`app.state.db` (`DatabaseManager`, `app/db/session.py`):** Creates SQLAlchemy async engine (`pool_pre_ping=True`, `pool_size=5`, `max_overflow=10`). `normalize_async_database_url()` converts `postgresql://` -> `postgresql+asyncpg://`, strips query flags incompatible with `asyncpg` (`sslmode`, `pgbouncer`, `channel_binding`), maps `sslmode` into SSL connect args, and sets `statement_cache_size=0` when connecting through Supabase PgBouncer transaction poolers (`port 6543` / `pooler.supabase.com`).
   - **`app.state.redis_client`:** Async Redis client (`2s` connect/read timeout) used for distributed rate limiting, ARQ job queuing, and single-use voice tickets.
   - **`app.state.embedding_adapter` (`CanonicalEmbeddingAdapter`):** Lazily loads `ml/artifacts/minilm-nexteras-v1` (in dev/full images, falls back to local `ml/.venv` subprocess bridge only when `not cfg.is_production`; raises `503 EmbeddingSubsystemUnavailableError` if ML deps are absent in slim API containers).
   - **`app.state.voice_ticket_store` (`VoiceTicketStore`):** Single-use 30s WebSocket ticket manager backed by Redis `GETDEL` (`503` fail-closed in production if Redis is down; in-memory lock fallback in dev).
4. **Middleware Stack & Exception Handlers (`main.py:63-74`):**
   - `SecurityHeadersMiddleware`: Appends `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy`, `Permissions-Policy: camera=(), geolocation=()`, `X-XSS-Protection: 0`, HSTS (in non-dev), and `Cache-Control: no-store` on `/api/v1/{users,resumes,applications,career-passport,voice,agents}`.
   - `CORSMiddleware`: Allows `cfg.CORS_ORIGINS` with `allow_credentials=True`.
   - `register_exception_handlers(app)`: Renders `ProblemDetailError` as RFC 7807 `application/problem+json` (`type`, `title`, `status`, `detail`, `instance`).
   - `app.include_router(v1_router, prefix="/api")`: Mounts all 119 endpoints under `/api/v1/*`.

---

## 2. Router Modularity (`apps/api/app/api/v1/`)

Although everything mounts under `v1_router` (`prefix="/v1"` inside `/api`), endpoints are organized cleanly by domain across 7 files (`118` HTTP + `1` WebSocket):
1. `router.py` (**59 HTTP**): Health, Users/Role Requests/Student Profile/Education, Career Passport (canonical & legacy), Opportunities, Applications, Approvals, Notifications, Resumes, Olostep Research, Crustdata Companies, Watchtower Monitors, AI Chat/Conversations.
2. `automation.py` (`ops_router`, **12 HTTP incl. SSE**): Playwright portal preparation & execution, Browser Logs & screenshots, LangGraph Agent Runs/Sessions/Events/SSE Stream/Commands, ARQ Background Jobs (`/jobs`).
3. `portals.py` (`portals_router`, **12 HTTP**): Mock Interview AI sessions & evaluation, Market Analytics, Company Portal (create opp, candidates, applicants, advance), University Portal (overview, students, verify).
4. `n8n_internal.py` (`n8n_router`, **21 HTTP**): User Notification Preferences, RFC 8058 Unsubscribe, Calendar `.ics` downloads, plus Scoped Service-Token (`N8N_SERVICE_TOKEN`) internal automation APIs (student summaries, incomplete onboarding, opportunity batch ingest/expire, deterministic matching, digests, delivery receipts, ops health, outbox retry, HMAC callback receiver, Sentry alert bridge).
5. `ml.py` (`ml_router` + `eligibility_router`, **8 HTTP**): Direct ML subsystem endpoints (`/ml/health`, `/extract-resume`, `/multilingual/understand`, `/semantic-match`, `/ml/eligibility/evaluate`, `/rank-opportunities`, `/verify-evidence`, `/recommend-pipeline`). Raises `503` cleanly when `ml.src` is absent in slim API containers.
6. `voice.py` (`voice_router`, **3 HTTP + 1 WS**): Voice session logs, single-use ticket issuance (`POST /voice/tickets`), and live bidirectional audio WebSocket (`WS /api/v1/voice/stream`).
7. `sandbox.py` (`sandbox_router`, **3 HTTP**): Environment B simulation companies catalog and sandbox application submission receiver.
*(Note: `apps/api/app/api/v1/auth.py` only exports `sanitize_next_path()` and defines 0 routes.)*

---

## 3. Core Services & Repositories Layer

| Module (`apps/api/app/`) | Responsibility & Key Patterns |
|---|---|
| **`services/profiles.py` & `repositories/profiles.py`, `student_profiles.py`** | Manages `profiles`, `student_profiles`, `education`, and `role_upgrade_requests`. Auto-provisions local PG profile on first `/users/me` (`user.first_login` outbox event), prevents role self-escalation (`403` on `PUT /users/me`), restricts role auto-approval to `PORTAL_INVITE_CODE` or matching non-consumer work/academic domain, and triggers non-blocking student embedding refresh (`try_upsert_student_embedding`). |
| **`services/career_passports.py` & `repositories/career_passports.py`** | Builds canonical Career Passport responses (`completenessScore`, `missingSections`), patches profile + academic + JSONB achievements/projects cleanly in one call (`PATCH /career-passport/canonical`), and refreshes student vector embeddings. |
| **`services/opportunities.py` & `repositories/opportunities.py`, `embeddings.py`** | Lists opportunities with deterministic keyset pagination (`base64` cursor on `(created_at, id)`). `discover()` runs **hybrid retrieval**: embeds student profile + query into 384-d MiniLM vector -> SQL `pgvector` `<=>` cosine search joined with active `opportunities` & `opportunity_eligibility` (falls back to keyword SQL if embedding service is unavailable, or reuses stored `StudentEmbedding`), then runs `EligibilityService.evaluate_loaded()` on every candidate. |
| **`services/eligibility.py`** | 100% deterministic rule check: batch year, degree equivalence (`B.Tech`/`B.E.`/`Dual Degree`), branch normalization, CGPA/AICTE percentage (`percentage / 10`), max backlogs, experience months, citizenship, deadline expiry, location/relocation, and skill overlap -> outputs transparent `0–100` score + status (`eligible`, `ineligible`, `needs_more_info`). |
| **`services/resumes.py`, `resume_parser.py`, `resume_pdf.py` & `repositories/resumes.py`** | Handles multipart file uploads (5 MB cap, strict extension + PDF/ZIP/UTF-8 magic-byte validation), uploads privately via `ResumeStorageClient`, extracts text (`pymupdf` PDF / `python-docx` DOCX / TXT), builds structured sections deterministically (`llm_backend=None`), versions edits (`ResumeVersion`), tailors bullets against Career Passport evidence using `verify_claim_against_premise()` (`LexicalConsistencyFallbackBackend`), and renders ATS-safe PDF (`fpdf2`) and DOCX (`python-docx`). |
| **`services/applications.py` & `approvals.py`** | Enforces unique `(user_id, opportunity_id)` draft creation, atomic optimistic state transitions (`expectedStatus` -> `409` on race), atomic single-winner approval transitions (`WHERE status = 'pending' RETURNING *`), notifications, and transactional outbox events (`application.status.updated`). |
| **`services/intelligence.py`** | Coordinates `OlostepClient` web search/scrape/map/batch & `CrustdataClient` jobs/company enrichment (24h DB cache in `organizations`), filters listicle noise/fees/spam (`_is_noise_or_listicle`), canonicalizes URLs, checks URL liveness (`verify_opportunities_freshness`), and manages user Watchtower `opportunity_monitors` with SSRF protection. |
| **`services/interview.py` & `voice_sessions.py`** | `ConversationService` (`POST /ai/chat`) and `execute_career_tool()` wire Gemini REST/Live to 9 safe backend tools (`search_opportunities`, `tailor_resume`, `prepare_application` -> launches LangGraph M01–M11 & logs M13, etc.). `interview.py` generates/scores Q&A via Gemini with prompt JSON + deterministic rubric fallback. |
| **`services/automation_outbox.py`** | Implements **Transactional Outbox** (`enqueue_outbox_event` with idempotency key & secret/PII scrubbing), PostgreSQL `FOR UPDATE SKIP LOCKED` worker claim (`dispatch_pending_outbox_events`), HMAC-SHA256 signing, exponential backoff (`30s * 2^n`, capped 1h, max 5 retries -> `dead_letter`), DPDP consent (`unsubscribed_all`, channels, daily caps), `Asia/Kolkata` quiet hours (`22:00`–`07:00`), RFC 8058 unsubscribe tokens, and RFC 5545 `.ics` generators. |

---

## 4. Background Worker (`app/tasks/worker.py`, `jobs.py`, `embeddings.py`)

Running as a separate Railway Docker container (`nexteras-worker`, `Dockerfile.worker` `3.6GB` with CPU PyTorch + Playwright headless shell + `ml/artifacts/minilm-nexteras-v1`), **ARQ** executes jobs asynchronously without slowing HTTP requests:
- **`WorkerSettings`:** `max_jobs=1`, `job_timeout=300s`, `max_tries=3`, CPU PyTorch thread cap (`TORCH_NUM_THREADS=4`), periodic DB/Redis heartbeat (`--healthcheck` probes heartbeat + PostgreSQL + Redis without loading ML weights).
- **10 Registered Functions:** `embed_opportunity`, `backfill_missing_embeddings`, `check_opportunity_deadlines`, `process_uploaded_resume`, `run_olostep_research_job`, `sync_crustdata_company`, `aggregate_analytics_metrics`, `refresh_live_opportunities_and_monitors`, `dispatch_outbox_events`, `purge_automation_logs`.
- **6 Cron Schedules:**
  - `:00, :15, :30, :45` — `backfill_missing_embeddings` (keyset batch backfill of pending/failed/stale vectors)
  - `:01, :16, :31, :46` — `dispatch_outbox_events` (sends HMAC-signed webhooks to `WF-00a`)
  - `:05` hourly — `check_opportunity_deadlines` (72h/24h/6h alerts + outbox)
  - `:10` hourly — `refresh_live_opportunities_and_monitors` (Watchtower scan + alerts)
  - `:35` hourly — `aggregate_analytics_metrics`
  - `02:20` daily — `purge_automation_logs` (90-day retention cleanup)

---

## 5. Security Middleware, Rate Limiting & Ownership Isolation

- **Zero Trust on Client IDs:** User IDs come strictly from verified Supabase JWT `sub` (`Depends(require_supabase_role("authenticated"))`), never from request bodies (`StrictCamelModel` uses `extra="forbid"`).
- **404 on Cross-Tenant IDOR:** Repositories filter `WHERE id = :id AND user_id = :uid`, returning `404 Not Found` rather than leaking existence.
- **Role-Based Portal Scoping:** Company routes verify `Profile.user_role == 'company'`, `role_verification_status == 'verified'`, and `Opportunity.organization_id == verified_organization_id`. University routes verify `verified_university_name` and institution name match (`_college_matches_university`). Cross-tenant access returns `403`.
- **Redis Rate Limiting + Fallback:** `rate_limit()` increments per-scope fixed windows keyed by `sha256(Bearer)[:16]` (or client IP) in Redis, gracefully falling back to in-memory counters if Redis transiently errors, and returning RFC 7807 `429` with `Retry-After`.

---

## 6. Typical Request Lifecycle (Frontend -> Backend -> DB -> Response)

```text
1. Student clicks "Analyze & Match" on /opportunities in Next.js.
2. React Query hook calls OpportunityApiClient.discoverOpportunities().
   -> Sends POST /api/v1/opportunities/discover with Authorization: Bearer <JWT>.
3. SecurityHeadersMiddleware + CORSMiddleware inspect request headers/origin.
4. require_supabase_role("authenticated") runs SupabaseJWTVerifier:
   -> Validates RS256/ES256 signature via cached JWKS (or HS256 secret), checks exp/aud/iss/sub/role.
5. rate_limit("discover", 60/min) checks Redis sliding/fixed counter for this token hash.
6. FastAPI parses OpportunityDiscoverRequest (StrictCamelModel: converts camelCase -> snake_case).
7. get_db_session yields AsyncSession from SQLAlchemy pool; handler calls OpportunityService.discover().
8. Service embeds profile+query (384-d MiniLM or stored StudentEmbedding), runs pgvector cosine query + SQL filters, and evaluates deterministic rules via EligibilityService.
9. Response serializes back via CamelModel (snake_case -> camelCase JSON).
10. If JWT expired (401), api-client refreshes once via Supabase and retries cleanly.
```
