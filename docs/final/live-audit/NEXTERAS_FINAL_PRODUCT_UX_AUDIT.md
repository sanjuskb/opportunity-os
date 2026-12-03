# NexteRaS — Final Product & UX Audit Report

**Audit Date:** 2026-11-29  
**Coverage:** All public pages (`/`, `/about`, `/features`, `/how-it-works`, `/ai-agents`, `/login`, `/register`), 10 Student routes, `/sandbox/*`, Company Portal (`/company/*`), University Portal (`/university/*`), and `375x812` mobile viewports.

---

## 1. UX / UI Improvements Verified Fixed During Audit

1. **Duplicate Schedule Label Removed (`/sandbox/apply/[slug]`):** Confirmed `"I confirm ability to join Pune, Maharashtra / Remote schedule."` renders without duplicate `/ Hybrid / Hybrid schedule.` wording.
2. **Form Field Accessibility (`<Input>` / `<Select>`):** Verified `12/12` fields on `/sandbox/apply/deccan-fullstack-intern`, `3/3` on `/notifications`, and `8/8` input/select fields on `/company/create` carry deterministic `id`/`name`/`label` associations.
3. **Inline Watchtower Edit & Pause/Resume (`/notifications`):** Frequency edits (`Daily` <-> `Hourly`) and `Pause` / `Resume` controls work inline and persist across reloads.
4. **Copilot Conversation History & Voice Persistence (`/voice-ai` + `VoiceDrawer`):** `/voice-ai` displays persisted AI Copilot text conversations cleanly across reloads (`Recent AI Copilot Conversations (1)`), and WebSocket `end_session` / `interrupted` transitions persist cleanly without creating duplicate REST rows.

---

## 2. Remaining UX & Product Findings for Post-Audit Polish

| Severity | Route / Component | Observed Defect / Friction |
| :--- | :--- | :--- |
| **Medium** | `/agent-control-center` (`375x812` Mobile) | SVG network graph `<g>` / `<circle>` nodes extend horizontal `scrollWidth` to `514px` vs `375px` `clientWidth` (hidden overflow/zoom on narrow mobile screens). |
| **Medium** | `/applications` | Fetches `GET /api/v1/opportunities?limit=50`, which omits Environment B Sandbox IDs (`a0000000-...-0101`/`0103`), causing Sandbox application cards to render raw UUIDs (`Opportunity a0000000`) and `"Organization"` instead of role/company names and `NX-SBX-...` receipt codes directly on the card. |
| **Medium** | Non-Student Workspaces (`/company/*`, `/university/*`) & Pre-Onboarding `/overview` | Layout shell fires `GET /api/v1/users/me/student-profile`, causing `HTTP 404` console noise for Company/University accounts (and pre-onboarding students) and initially routes verified `company` accounts to `/overview` immediately after `/login` instead of `/company/dashboard`. |
| **Medium** | `VoiceDrawer` Copilot UI & `/voice-ai` | Copilot AI responses display raw Markdown (`**Career Passport**`, `###`) instead of parsed Markdown formatting, and automated typing in the drawer input doubled user prompt text during `S10` (`"Find Backend Intern roles and Find Backend Intern roles..."`). |
| **Low** | Floating Voice Copilot FAB (`DashboardLayout`) | Fixed bottom-right Voice FAB (`x: 1356..1412`) sits close to / slightly overlaps bottom-right footer actions (`Save Record`, `EXECUTE`, and `Publish to Ecosystem` unless scrolled into view). |
| **Low** | `/interview` & `/company/create` `<textarea>` | Both raw `<textarea>` elements still lack `id`/`name` attributes (`1` Chromium DevTools accessibility issue per page). |
| **Low** | `/sandbox/apply/[slug]` | CGPA prefilled `8.50` initially on `deccan-fullstack-intern` before user edit instead of pulling updated canonical CGPA (`8.95`). |
| **Low** | `/` Landing Page Console | Third-party `@splinetool/runtime@2.0.218` logs `[error] Missing property` and `THREE.Clock` deprecation warning (non-blocking; visual canvas renders cleanly). |
| **Low** | `/agent-control-center` Live Event Stream | Launching a second agent run from `/opportunities/[id]` updates `APPROVALS: 1 PENDING` on `/agent-control-center`, but the left `LIVE EVENT STREAM` tab may continue showing the prior session's log until refreshed/selected. |
| **Low** | `/onboarding` | Wizard covers Language, Academics, Skills, Goals/Roles/Locations, and Summary cleanly, leaving `State` and `Preferred Industries` editable only later via Career Passport / Settings. |
