# NexteRaS — Phase 8 Cross-Viewport Browser Verification Matrix

All browser runs executed with Chromium headless Playwright plus live Google Chrome DevTools verification against the rebuilt Next.js 15.2.1 application.

## 1. Public Routes & Auth Fail-Closed Matrix (Rebuilt `next start` at `http://127.0.0.1:3000`)

**Viewports Tested (`5`):** `desktop_1440x900` (`1440×900`), `laptop_1366x768` (`1366×768`), `tablet_768x1024` (`768×1024`), `mobile_375x812` (`375×812`), `mobile_390x844` (`390×844`).  
**Total Public Checks:** `5` viewports × `8` routes = **`40` renders**.

| Route | HTTP Status (All 5) | Horizontal Overflow (`sw > iw`) | Console Errors | Page Errors | HTTP 5xx | Result |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `/` | `200` | `0 / 5` (`False`) | `0` | `0` | `0` | **PASS** |
| `/login` | `200` | `0 / 5` (`False`) | `0` | `0` | `0` | **PASS** |
| `/register` | `200` | `0 / 5` (`False`) | `0` | `0` | `0` | **PASS** |
| `/forgot-password` | `200` | `0 / 5` (`False`) | `0` | `0` | `0` | **PASS** |
| `/about` | `200` | `0 / 5` (`False`) | `0` | `0` | `0` | **PASS** |
| `/features` | `200` | `0 / 5` (`False`) | `0` | `0` | `0` | **PASS** |
| `/how-it-works` | `200` | `0 / 5` (`False`) | `0` | `0` | `0` | **PASS** |
| `/ai-agents` | `200` | `0 / 5` (`False`) | `0` | `0` | `0` | **PASS** |

- **Unauthenticated Protected Route Guard Check (`15/15`):** Navigating anonymously to `/overview`, `/onboarding`, `/role-selection`, `/career-passport`, `/opportunities`, `/resume`, `/applications`, `/interview`, `/analytics`, `/notifications`, `/settings`, `/agent-control-center`, `/voice-ai`, `/company/dashboard`, and `/university/dashboard` failed closed cleanly (`redirectedToLogin: true` → `/login?next=...`).
- **Live Google Chrome Confirmation (Post `BUG-011` Fix):** Interactive inspection in real Chrome on `http://127.0.0.1:3000/`, `/about`, and `/ai-agents` confirmed **0 console errors** (`/about` and `/ai-agents`: zero console messages; `/`: only non-error `THREE.Clock` deprecation warning).

## 2. Authenticated 15-Route × 5-Viewport Matrix (`http://localhost:3000` + Live FastAPI `:8000` + Mock GoTrue `:54399`)

**Total Authenticated Checks:** `5` viewports × `15` routes = **`75` renders** (student JWT role).

| Route | HTTP Status (`5` VPs) | Overflow (`sw > iw`) | Page Errors | HTTP 5xx | Live Console / API Behavior |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `/overview` | `200` (`5/5`) | `0 / 5` | `0` | `0` | Clean (`0` errors; live FastAPI `200 OK`) |
| `/onboarding` | `200` (`5/5`) | `0 / 5` | `0` | `0` | Clean (`0` errors) |
| `/role-selection` | `200` (`5/5`) | `0 / 5` | `0` | `0` | Clean (`0` errors) |
| `/career-passport` | `200` (`5/5`) | `0 / 5` | `0` | `0` | Clean (`0` errors) |
| `/opportunities` | `200` (`5/5`) | `0 / 5` | `0` | `0` | Clean (`0` errors) |
| `/resume` | `200` (`5/5`) | `0 / 5` | `0` | `0` | Clean (`0` errors) |
| `/applications` | `200` (`5/5`) | `0 / 5` | `0` | `0` | Clean (`0` errors) |
| `/interview` | `200` (`5/5`) | `0 / 5` | `0` | `0` | Clean (`0` errors) |
| `/analytics` | `200` (`5/5`) | `0 / 5` | `0` | `0` | Clean (`0` errors) |
| `/notifications` | `200` (`5/5`) | `0 / 5` | `0` | `0` | Clean (`0` errors) |
| `/settings` | `200` (`5/5`) | `0 / 5` | `0` | `0` | Clean (`0` errors; DPDP consent & quiet hours rendered) |
| `/agent-control-center` | `200` (`5/5`) | `0 / 5` | `0` | `0` | Clean (`0` errors; mobile tabs `Monitoring`, `Inspector`, `Network Graph` clicked on `768`/`375`/`390` with `0` overflow) |
| `/voice-ai` | `200` (`5/5`) | `0 / 5` | `0` | `0` | Clean (`0` errors) |
| `/company/dashboard` | `200` (`5/5`) | `0 / 5` | `0` | `0` | Expected `403 Forbidden` API guard (student token blocked from company data) |
| `/university/dashboard` | `200` (`5/5`) | `0 / 5` | `0` | `0` | Expected `403 Forbidden` API guard (student token blocked from university data) |

**Totals Across Public + Authenticated Matrices:** `115` Playwright route-viewport renders (`40` public + `75` authenticated) → `115` HTTP `200`, `0` horizontal overflows, `0` JS/React page errors, `0` HTTP `5xx`, `0` unintended console errors.
