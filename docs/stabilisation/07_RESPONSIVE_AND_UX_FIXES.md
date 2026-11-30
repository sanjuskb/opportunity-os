# NexteRaS — Phase 6: Responsive Overflow & Product UX Defects Remediated

**Completed:** 2026-11-30  
**Production Verification:** `next build` (`34/34` routes) + Playwright Chromium headless verification (`console_error_count: 0`, `404_urls: []`)

---

## 1. Viewport Overflow Matrix (`/agent-control-center` + Dashboard)

Previous audit defect: `scrollWidth = 514px` vs `375px` mobile viewport caused by `DashboardLayout` flex container lacking `min-w-0`, fixed `min-w-[280px]` / `min-w-[220px]` flex items in `page.tsx` and `AgentControlHeader.tsx`, and unconstrained SVG sizing.

| Viewport | `innerWidth` | `scrollWidth` | `overflow_px` | Layout Mode |
| :--- | :---: | :---: | :---: | :--- |
| Desktop (`1920x1080`) | `1920` | `1920` | **`0`** | 3-Panel Studio + 4 Expansion Modes |
| Desktop (`1440x900`) | `1440` | `1440` | **`0`** | 3-Panel Studio + 4 Expansion Modes |
| Desktop (`1280x720`) | `1280` | `1280` | **`0`** | 3-Panel Studio + `min-h-[380px]` Guard |
| Small Desktop (`1024x768`) | `1024` | `1024` | **`0`** | Compact Full-Width Tab Switcher (`< xl`) |
| Tablet (`768x1024`) | `768` | `768` | **`0`** | Single-Panel Tabbed + Drawer Nav |
| Mobile (`390x844`) | `390` | `390` | **`0`** | Single-Panel Tabbed + Stacked Header Controls |
| Mobile (`375x812`) | `375` | `375` | **`0`** | Single-Panel Tabbed (`514px -> 375px` resolved) |

Additional route check: `/voice-ai` measured `overflow_px: 0`.

---

## 2. Product UX & Runtime Fixes Applied

| Defect Surfaced in Audit | Root Cause | Fix Applied & Verification |
| :--- | :--- | :--- |
| **`/applications` Environment B resolution & missing confirmation receipt** | `useOpportunities({ limit: 50 })` only queried default Environment A items, leaving Sandbox applications showing raw UUIDs and missing `confirmationCode` on `ApplicationResponse` | Added parallel `useOpportunities({ environment: 'simulation', limit: 50 })` merge in `apps/web/src/app/applications/page.tsx`; exposed `confirmation_code` in `apps/api/app/schemas/common.py`, `services/applications.py`, and `packages/shared-types/src/index.ts`. Verified live: **`resolved_title_visible: true`**, **`resolved_org_visible: true`**, **`confirmation_code_visible: true` (`NX-SBX-QA9901`)**, **`raw_uuid_visible: false`**. |
| **`GET /api/v1/users/me/student-profile` 404 console noise** | `DashboardLayout.tsx` & `opportunities/page.tsx` called `useStudentProfile()` unconditionally even before onboarding or for Company/University roles | Switched both to `useCanonicalCareerPassport()` (always `200 OK` with optional `studentProfile`) and added optional `{ enabled }` param on `useStudentProfile`. Verified **`404_urls: []` (`0` 404s)**. |
| **`AgentCommandBar` `EXECUTE` button overlap with Voice FAB** | Fixed bottom-right Voice mic FAB (`right-6 bottom-6`) overlapped `AgentCommandBar` at desktop right edge | Added `md:pr-24` clearance and `flex-wrap sm:flex-nowrap` to `AgentCommandBar.tsx`. Verified via Playwright bounding boxes: `execute_box` (`x: 1188..1299`) vs `fab_box` (`x: 1360..1416`), **`execute_fab_overlap: false`**. |
| **Role-unaware `/login` post-auth redirect** | `login/page.tsx` and `/auth/callback/route.ts` always routed to `/overview` even when `?next=` was absent for Company/University accounts | Added `getDefaultWorkspaceRoute()` in `apps/web/src/lib/auth/redirect.ts` (tested in `auth.test.js`), updated `login/page.tsx` + `OAuthButtons.tsx` + `auth/callback/route.ts` + `role-selection/page.tsx`, and added `navigatingRef` deduplication. Verified live: Company login -> **`/company/dashboard`**, Student login -> **`/overview`**. |
| **Supabase Auth clock-skew `401` burst on initial sign-in** | Supabase Auth `iat` timestamp ran ~`0.82s` ahead of local clock while `PyJWT` `jwt.decode` used `0s` leeway | Added `leeway=5` seconds to `SupabaseJWTVerifier.verify_token()` (`apps/api/app/core/security.py`) + unit tests (`test_small_iat_clock_skew_accepted_and_large_future_iat_rejected`). Live Chromium E2E confirmed **`console_error_count: 0`**. |
| **`<textarea>` missing `id`/`name` accessibility attributes** | Interactive textareas on `/interview` and `/company/create` lacked form identifiers | Added `id="interview-answer" name="interviewAnswer"` (`apps/web/src/app/interview/page.tsx`) and `id="job-description" name="description"` (`apps/web/src/app/company/create/page.tsx`). Both verified in live DOM (`count: 1`). |
| **`VoiceDrawer` raw Markdown characters (`**`)** | AI transcript `<p>{currentAiResponse}</p>` rendered raw markdown tokens literally | Created `apps/web/src/components/ui/SafeMarkdown.tsx` (React AST rendering of headings, bold, italic, inline code, and bullets without `dangerouslySetInnerHTML`) and wired into `VoiceDrawer.tsx`. |
