# NexteRaS — Final Email, Notifications, Unsubscribe & Calendar Verification

**Audited Release:** `a6b8b6aaaa3de32b8edabaff3e4982c4fdb463c0` (`a6b8b6a`)  
**Channels Audited:** Resend Email (`WF-00b` + Supabase Auth SMTP), In-App Notifications (`/notifications`), Preferences & Quiet Hours (`/settings`, `PUT /api/v1/users/me/preferences`), Unsubscribe (`/preferences/unsubscribe`), RFC 5545 `.ics` Calendar Exports (`/calendar.ics`)

---

## 1. Email Delivery, Recovery Templates & Unsubscribe (`AUTH-02`, `AUTH-04`, `AUT-02`)

| Check | Test Method & Input | Observed Outcome | Status |
|---|---|---|---|
| Supabase OTP & Recovery Email Delivery (`Resend` SMTP) | Requested live OTP (`demo.student@example.com`) & recovery link after scanner-safe template update | User received OTP `000000` and recovery emails in Gmail and completed login + password reset end-to-end | **PASS** |
| n8n Notification Workflows (`WF-05`, `WF-06a`, `WF-06b`, `WF-02`, `WF-04`, `WF-07`) | Audited live executions triggered by resume, approval, and sandbox submit journeys (`17:46`–`18:31 IST`) | Executions `#155`, `#157`, `#158`, `#162`, `#164`, `#166`, `#169`, `#171`, `#173`, `#175`, `#177`, `#179` completed `Success` (`3.06s`–`5.06s`) | **PASS** |
| RFC 8058 Unsubscribe Validation | `GET /api/v1/preferences/unsubscribe?token=invalid_test_token` and missing-token `GET` | Returned structured **`400`** (`Invalid or Expired Unsubscribe Link`, `application/problem+json`) and **`422`** (`Field required`), `0` unhandled `500` errors | **PASS** |
| Quiet Hours & Notification Preferences Persistence | Changed `quietHoursEnd` `7 -> 8` on `/settings`, saved, hard-reloaded, restored `8 -> 7` | `PUT /api/v1/users/me/preferences` **`200`**, persisted across hard reload, cleanly restored to `emailDigest: true`, `quietHoursStart: 22`, `quietHoursEnd: 7`, `unsubscribedAll: false` | **PASS** |

## 2. In-App Notifications, Watchtower & RFC 5545 Calendar (`OPP-04`, `OPP-05`)

- **In-App Bell & Watchtower (`/notifications`):** Notification bell displayed `2`; `.local` SSRF URL blocked (`422`); synthetic `[AUDIT-TEST]` monitor created (`201`), persisted across reload, paused (`200`), and deleted (`204`) cleanly.
- **Calendar `.ics` Export (`OPP-04`):** Fixed `Deadline TBD` hiding the `.ics` export CTA in `apps/web/src/app/opportunities/[id]/page.tsx` (`cff227e` -> `9bcdbb2`); live retest returned `HTTP 200` with `Content-Type: text/calendar`.

## 3. Deferred Notification & Calendar Channels
- **`DEF-03` WhatsApp Business Cloud Urgent Alerts:** Consent toggles and DB schema exist in `/settings`, while live Meta WABA sending remains deferred by design until Meta Cloud credentials/templates are provisioned.
- **`DEF-04` Two-Way Google Calendar OAuth (`WF-08`):** RFC 5545 `.ics` downloads cover calendar scheduling in v1 without requiring Google Calendar OAuth app verification.
