# 02 — Frontend Architecture (`apps/web/` & `packages/*`)

The NexteRaS frontend is a **Next.js 15.5.29** (App Router) + **React 19.0.9** + **TypeScript** web application organized inside a **pnpm** monorepo. This guide walks through every structural piece simply—from page routing to auth middleware, live voice audio, 3D rendering, and the Agent Control Center—grounded strictly in the files currently in `apps/web/` and `packages/`.

---

## 1. Monorepo Package Design (`packages/*`)

Instead of dumping types and `fetch()` calls inside React components, NexteRaS separates shared contracts into 4 workspace packages configured in `pnpm-workspace.yaml` and transpiled by `apps/web/next.config.ts`:

1. **`packages/shared-types/src/index.ts`** `[VERIFIED IMPLEMENTED]`:
   - Holds canonical TypeScript types (`UserProfile`, `CanonicalCareerPassport`, `ApiOpportunity`, `ApplicationRecord`, `ApprovalRequest`, `AgentSessionRecord`, `BrowserExecutionLogRecord`, `VoiceSessionRecord`, `AnalyticsOverview`, `WatchtowerMonitor`, `SimulationCompanyRecord`, etc.) matching FastAPI's Pydantic `camelCase` JSON outputs.
2. **`packages/shared-config/src/index.ts`** (`APP_CONFIG`) `[VERIFIED IMPLEMENTED]`:
   - Defines `APP_NAME: 'NexteRaS'`, `APP_TAGLINE: 'The Upcoming Era.'`, **`9` supported languages** (`en`, `hi`, `te`, `ta`, `kn`, `ml`, `bn`, `mr`, `gu`), `DEFAULT_LANGUAGE: 'en'`, `MAX_RESUME_FILE_SIZE_MB: 5`, and `PAGINATION_DEFAULT_LIMIT: 20`.
3. **`packages/api-client/src/index.ts`** (`OpportunityApiClient`) `[VERIFIED IMPLEMENTED] [VERIFIED TESTED]`:
   - Centralized `fetch()` wrapper with 58 typed methods covering all active frontend features.
   - Automatically attaches `Authorization: Bearer <token>`.
   - Handles `FormData` uploads (leaves out manual `Content-Type` so browser sets multipart boundaries).
   - Parses FastAPI RFC 7807 Problem Details JSON (`detail` / `message` / `title`) into typed `ApiError` instances.
   - Implements **single-flight 401 token refresh**: if 5 React Query calls hit expired `401` simultaneously, all 5 await a single `refreshInFlight` promise so Supabase refreshes only once instead of thrashing sessions (verified in `packages/api-client/tests/api-client.test.ts`).
   - Also notes unused SDK methods: `/jobs*`, `/health`, `/companies*`, most `/ml/*` routes (frontend only calls `getMlHealth`), `/analytics/events`, `createResume`/`getResume`/`deleteResume`, `getConversation`, `getAgentSessionEvents`, `updateApplicationStatus`, `deleteApplication`.
4. **`packages/design-tokens/src/index.ts`** `[DEPRECATED / UNUSED in runtime]`:
   - Exports `colors`, `materials3D`, and `typography`, tested only by `apps/web/tests/landing-hero.test.js`. Actual components read Tailwind classes (`apps/web/tailwind.config.ts`) and CSS variables (`apps/web/src/app/globals.css`).

---

## 2. Root Providers, Styling & Error Boundaries

### 2.1 Root Shell (`apps/web/src/app/layout.tsx`) `[VERIFIED IMPLEMENTED]`
Every page renders inside `RootLayout`:
```text
RootLayout (<html lang="en" className="dark">)
  └── QueryProvider (TanStack React Query: staleTime=30s, retry=1, refetchOnWindowFocus=false)
        └── AuthProvider (Supabase session + OpportunityApiClient token sync + 401 refresh + DB profile ensure)
              └── PostHogProvider (<Suspense><PostHogTracker /></Suspense> tracks $pageview cleanly)
                    └── {children} (public landing page, auth page, or workspace page)
```

### 2.2 Styling & Multilingual Fonts (`tailwind.config.ts` & `globals.css`) `[VERIFIED IMPLEMENTED]`
- Dark obsidian theme (`#080B10` background, `#0F141E` cards, `#8B5CF6` violet primary, `#06B6D4` cyan accent).
- `globals.css` loads Google Fonts for `Inter`, `Newsreader`, and **7 regional Indian scripts**: `Noto Sans Devanagari`, `Noto Sans Telugu`, `Noto Sans Tamil`, `Noto Sans Kannada`, `Noto Sans Malayalam`, `Noto Sans Bengali`, `Noto Sans Gujarati`—solving missing-glyph tofu boxes (`GAP-P2-03` resolution, though full UI copy localization outside `VoiceDrawer` remains English `[PARTIALLY IMPLEMENTED]`).
- `@media (prefers-reduced-motion: reduce)` disables reveal and floating CSS animations for accessibility.

### 2.3 Error Boundaries & Security Headers
- `apps/web/src/app/error.tsx` (`RouteErrorBoundary`) & `apps/web/src/app/global-error.tsx` (`GlobalError`) `[VERIFIED IMPLEMENTED]`: Catch React runtime exceptions, report scrubbed errors to `Sentry.captureException(error)`, and render dark recovery cards.
- `apps/web/next.config.ts` `[VERIFIED IMPLEMENTED]`: Adds `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, `Referrer-Policy: strict-origin-when-cross-origin`, `Permissions-Policy: camera=(self), microphone=(self), geolocation=()` on `/(.*)` and wraps config with `withSentryConfig` (session/replay bundles stripped to shrink JS size).

---

## 3. Navigation, Middleware Guards & Complete Route Map (33 Routes)

Notice an architectural nuance in `apps/web/src/app/`: **`DashboardLayout` (`apps/web/src/components/dashboard/DashboardLayout.tsx`) is NOT a Next.js App Router `layout.tsx` file**. Instead, each protected workspace page explicitly wraps itself in `<DashboardLayout>...</DashboardLayout>`. `DashboardLayout` renders:
- Role switcher (`student`, verified `company`, verified `university`; unverified clicks route to `/role-selection`).
- Role-specific sidebar navigation (`Student`: 10 links incl. Env A Opportunities & Env B Sandbox; `Company`: 6 links; `University`: 5 links).
- Topbar with 9-language selector (`PUT /api/v1/users/me`), notification bell (`GET /api/v1/notifications`, mark read), floating Voice AI trigger, and `<VoiceDrawer />`.

### 3.1 Edge Auth Middleware (`apps/web/src/middleware.ts` & `lib/auth/route-guard.ts`) `[VERIFIED IMPLEMENTED] [VERIFIED TESTED]`
1. Matches all routes except `_next/static`, `_next/image`, `favicon.ico`, and images.
2. Checks `PROTECTED_PREFIXES` (`15` prefixes: `/overview`, `/onboarding`, `/role-selection`, `/career-passport`, `/opportunities`, `/resume`, `/applications`, `/interview`, `/analytics`, `/notifications`, `/settings`, `/agent-control-center`, `/voice-ai`, `/company`, `/university`).
3. If Supabase public config is absent and `shouldFailClosedWithoutConfig()` is true (always `true` in `production`), protected routes fail closed by redirecting to `/login?error=auth_unconfigured&next=...`.
4. Otherwise calls `supabase.auth.getUser()` server-side using `@supabase/ssr` cookies:
   - No authenticated user on protected route -> `307 Redirect` to `/login?next=...` using `buildSameOriginRedirectUrl()` (honors `x-forwarded-host` / `x-forwarded-proto`).
   - Already authenticated user visiting `/login` or `/register` -> redirects via `sanitizeNextPath()` to `?next` or `/overview`.
5. Public marketing `<Link>` tags pointing to protected routes use `prefetch={false}` (documented in `docs/n8n/KNOWN_LIMITATIONS.md`) so Next.js 15 doesn't trigger unauthenticated RSC background prefetch errors in the browser console.

### 3.2 Complete 33-Route Inventory

| Category | Route | Edge Guarded? | Key Purpose & Live Data Sources |
|---|---|---|---|
| **Public Marketing (5)** | `/`, `/about`, `/features`, `/how-it-works`, `/ai-agents` | No | Server-rendered showcase pages (`HeroSection`, 3D `EcosystemCampus`, `GenkubRobot`, feature sections with static marketing metrics). |
| **Authentication (4)** | `/login`, `/register`, `/forgot-password`, `/auth/callback` | No (login/register bounce if authed) | Password sign-in, 6-digit Email OTP / Magic Link (`signInWithOtp` + `verifyOtp`), Google/GitHub/LinkedIn PKCE OAuth (`signInWithOAuth`), `GET /auth/callback` (`exchangeCodeForSession` or `verifyOtp` + role redirect). Gap: `/forgot-password` redirects to `/settings`, which currently has no "Change Password" form (`[PARTIALLY IMPLEMENTED]`). |
| **Environment B Sandbox (3)** | `/sandbox/companies`, `/sandbox/companies/[slug]`, `/sandbox/apply/[slug]` | No (intentional public simulation portal; submit uses JWT or HMAC `automationToken`) | Fictional partner portals (`Kaveri Cloud Labs`, `Nalanda AI & FinOps Labs`, `Deccan Robotics`). Calls `GET /sandbox/companies*`, `GET /career-passport/canonical`, `GET /resumes`, `POST /sandbox/submissions`. |
| **Student Core (14)** | `/overview`, `/onboarding`, `/role-selection`, `/opportunities`, `/opportunities/[id]`, `/career-passport`, `/resume`, `/applications`, `/interview`, `/analytics`, `/notifications`, `/settings`, `/voice-ai`, `/agent-control-center` | **Yes** | Full student workspace powered by 35 TanStack React Query hooks (`lib/queries/useOpportunityOs.ts`) -> FastAPI endpoints (Passport CRUD, hybrid vector discover, Olostep research, deterministic eligibility, PDF/DOCX resume upload/analyze/tailor/export, M11 approval & Playwright screenshot review, Mock Interview scoring, Market Analytics, Watchtower CRUD, Copilot chat/voice history, Agent Control Center). |
| **Company Portal (4)** | `/company/dashboard`, `/company/create`, `/company/candidates`, `/company/applicants` | **Yes** (+ API RBAC `403` unless verified `company`) | Post Env A company opportunities (`POST /company/opportunities`), browse consenting candidates, advance/shortlist applicants (`PATCH /company/applications/{id}/advance`). |
| **University Portal (3)** | `/university/dashboard`, `/university/students`, `/university/verification` | **Yes** (+ API RBAC `403` unless verified `university`) | Institution-scoped cohort overview, student search, and official institutional credential verification (`POST /university/students/{id}/verify`). |

---

## 4. State Management & Data Freshness (`useOpportunityOs.ts` & `mockStore.ts`)

1. **Server State (Source of Truth):** `apps/web/src/lib/queries/useOpportunityOs.ts` `[VERIFIED IMPLEMENTED]` defines `QUERY_KEYS` and 35 React Query hooks, gating authenticated queries on `Boolean(user) && !loading`. Mutations affecting academic profile/passport/resumes invoke `invalidatePassportGraph(qc)` so `/overview`, `/career-passport`, `/resume`, and `/opportunities` update automatically.
2. **Zustand Store Clarification (`apps/web/src/lib/mock-data/mockStore.ts`):**
   - Despite its legacy filename, `useMockStore` holds **zero mock opportunities or mock students** in runtime pages. It stores only `userRole`, `activeLanguage`, `isVoiceAssistantOpen`, `isVoiceListening`, unused `voiceTranscript`/`voiceAiResponse`, and `studentProfile: null`. `DashboardLayout.tsx` overwrites `userRole` and `activeLanguage` from live PostgreSQL via `useUserProfile`.
   - Static arrays in `lib/mock-data/opportunities.ts` and `students.ts` are **[DEPRECATED / UNUSED]** at runtime (imported only by `tests/routes-and-adapters.test.js`).
   - Only 3 non-live surfaces remain in frontend UI: unauthenticated `VoiceDrawer` demo phrases, marketing copy on landing sections, and 3 small sub-widgets in `AgentEventStream.tsx` (`[40,65,55,...]` static sparkline heights, hardcoded `avgLatencyMs: 64`, `100.0%` NLI score badge, and static `IN PROGRESS` badge).

---

## 5. Voice AI & Audio Pipeline (`VoiceDrawer.tsx`, `audioStreamer.ts`, `pcm-worklet-processor.js`)

```text
Browser Mic (16kHz Float32)
  --> AudioWorkletNode ('pcm-capture-worklet' in public/pcm-worklet-processor.js)
  --> downsampleToPcm16() -> Int16 ArrayBuffer chunks
  --> WebSocket /api/v1/voice/stream?ticket=<single-use-token>
  --> Backend GeminiLiveRelay <-> Gemini Live API (BidiGenerateContent)
  <-- Server sends JSON audio_delta (base64 24kHz PCM) + transcripts + tool_executed
  --> playBase64Pcm24k() schedules gapless AudioBuffer playback on 24kHz AudioContext
```
- **Authentication Ticket:** Before opening the WebSocket, `VoiceDrawer` calls `POST /api/v1/voice/tickets` so no Supabase JWT ever appears in WebSocket URLs or server access logs.
- **Fallback Chain:** If Gemini Live WebSocket enters `live_degraded`, typed queries fall back cleanly to `POST /api/v1/ai/chat` (`chatWithAssistant`) with persisted `conversationId`.
- **Unused Legacy File:** `apps/web/src/components/voice/VoiceOrb.tsx` exists in repo `[DEPRECATED / UNUSED]` and is not imported anywhere.

---

## 6. Agent Control Center (`agent-control-center/page.tsx` & `components/agent-control/*`)

- **Real Telemetry Bridge (`AgentLiveBridge.tsx` & `useAgentControlStore.ts`):** `[VERIFIED IMPLEMENTED]` Starts all 14 nodes (`M01`–`M14`) in `'idle'` with `0` executions (`INITIAL_EVENTS = []`), then polls `GET /api/v1/agents/sessions/{id}` every 3s, syncs `GET /api/v1/agents/approvals/pending` & `/browser-logs`, and opens an authenticated `fetch()` `ReadableStream` SSE connection to `/api/v1/agents/sessions/{id}/stream` while `isActive === true`.
- **Responsive 3-Panel Expansion Layout (`panelLayout.ts`, `AgentControlPanelLayout.tsx`):** `[VERIFIED IMPLEMENTED] [VERIFIED TESTED]` Supports desktop 3-column split, single-panel expand (`none` / `left` / `middle` / `right`, `Escape` restores), and mobile tabbed view.
- **Discrepancy Warning (`agentData.ts`):** `[VERIFIED IMPLEMENTED UI COPY ERROR]` `M04` card metadata lists `BGE Embeddings` (`compute_bge_embeddings`) and `M08` lists `LaTeX PDF generation` (`format_ats_latex`). Actual backend uses **384-dim `all-MiniLM-L6-v2`** and **`fpdf2` + `python-docx`**.
- **Interactive M11 Human Gate:** Operators inspect pending approval cards in `AgentEventStream` and `Phase5IntegrationSurface`, view authenticated Playwright PNG screenshots via `apiClient.fetchBrowserLogScreenshot` (`GET /api/v1/browser-logs/{id}/screenshot` -> Object URL Blob), and click **Approve & Resume** or **Abort** (`POST /api/v1/agents/approvals/{id}/decision`).

---

## 7. Landing 3D Ecosystem & Frontend Tests

- **3D Ecosystem (`HeroSection.tsx`, `EcosystemCampus.tsx`, `EcosystemScene.tsx`):** `[VERIFIED IMPLEMENTED]` Uses `next/dynamic` (`ssr: false`) with WebGL support check, `prefers-reduced-motion` detection, and `IntersectionObserver` pausing offscreen R3F animations in favor of SVG `CampusFallback`. *(Minor gap: `useSceneLifecycle` exposes `handleContextLost`/`handleContextRestored`, not wired onto `<Canvas>` events; `CampusHUD.tsx` & `RoleSwitcher.tsx` show stale `"7 Native Languages"` text instead of `9`.)*
- **Verified Unit Tests:** `pnpm -r test` passed **26/26 tests in `apps/web/tests/*.test.js`** and **6/6 tests in `packages/api-client/tests/api-client.test.ts`**, plus `pnpm -r lint` (0 errors) and `pnpm -r type-check` (5/5 packages clean) in our live audit verification run.
