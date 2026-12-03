# NexteRaS — Production Readiness Checklist

| Category | Check Item | Implementation / Evidence | Status |
| --- | --- | --- | --- |
| **Environment Isolation** | Server-enforced Environment A (`real`) vs B (`simulation`) DB constraints & `403` Playwright guard | Migration `20261128000001`, `playwright_runner.py`, `sandbox.py` | Implemented & Tested |
| **External Intelligence** | Olostep location-aware queries, listicle filter, URL canonicalization, `olostep_usage_logs` telemetry & Crustdata `job_listings` fix | `olostep.py`, `crustdata.py`, `intelligence.py` | Implemented & Verified Live |
| **Auth & Security** | PKCE OAuth callback, 6-digit OTP UI + cross-tab listener, RBAC `REVOKE UPDATE (user_role)` + verified domain `/role-request` | `20261128000001`, `profiles.py`, `role-selection`, `middleware.ts` | Implemented & Tested |
| **Credential Rotation** | Rotate development Supabase DB password, Resend key, Google OAuth secret & AI Studio keys before public prod launch | Untracked `.env` locally; owner must rotate in Dashboards | **Pending Owner Action** |
| **Email & DNS (`x.xyz`)** | Verify custom sending domain (`x.xyz`) in Resend + enable Resend SMTP in Supabase Auth + confirm `{{ .Token }}` OTP template | Resend `/domains` currently `[]` | **Pending Owner Action** |
| **ML & Vectors** | 384-d `all-MiniLM-L6-v2` / `minilm-nexteras-v1` embeddings for opps & students; honest `500`-session GBDT gate | `embeddings.py`, `jobs.py`, `profiles.py` | Implemented & Verified |
| **Observability** | Sentry SDK & PostHog analytics client hooks in `app.core.observability`; add production `SENTRY_DSN` & `POSTHOG_API_KEY` | `observability.py`, `main.py` | Code Ready (`DSN` optional) |
| **Production Deploy (`x.xyz`)** | Target architecture documented without premature execution | [NEXTERAS_PRODUCTION_DEPLOYMENT_PLAN_X_XYZ.md](./NEXTERAS_PRODUCTION_DEPLOYMENT_PLAN_X_XYZ.md) | Plan Authored (Not Executed) |
