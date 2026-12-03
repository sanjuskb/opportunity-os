# NexteRaS — Olostep-First Real-World Opportunity Intelligence Architecture

## 1. Olostep API v1 Integration Footprint (`apps/api/app/integrations/olostep.py`)

| Endpoint | Client Method | Purpose in Environment A Pipeline | Persistence & Quality Controls |
| --- | --- | --- | --- |
| `POST /v1/searches` | `OlostepClient.search()` | Primary location-aware web discovery across India (`Hyderabad`, `Bengaluru`, `Pune`, `Chennai`, `Remote`) | SSRF URL validation, HTML stripping (`sanitize_scraped_text`), listicle filtering, `olostep_usage_logs` telemetry |
| `POST /v1/scrapes` | `OlostepClient.scrape()` | Direct extraction when student supplies a specific opportunity URL or sparse metadata | Marks `verification_status='accessible_verified'` on HTTP 200 markdown response |
| `POST /v1/maps` | `OlostepClient.map_site()` | Discover individual internship/job pages under a company careers domain (`deepCrawl=True`) | Bounded URL list capped at `payload.limit`, logged in `olostep_usage_logs` |
| `POST /v1/batches` | `OlostepClient.batch_scrape()` | Asynchronous multi-URL scraping from mapped career paths | Capped at 100 items per call, SSRF validated per URL |
| `POST /v1/crawls` | `OlostepClient.crawl()` | Multi-page crawl of career portals (`max_pages <= 50`) | Exposed with `get_crawl_status()` polling helper |
| `POST /v1/answers` | `OlostepClient.answer()` | Structured grounded answers (`json_format` schema) | Guarded with SSRF/domain sanitization |
| `POST /v1/monitors` | `OlostepClient.create_monitor()` | Automated company career-page change Watchtower | Paired with authenticated `POST /api/v1/research/olostep/webhook` (`X-Olostep-Secret`) |

## 2. Noise Filtering, Canonical Deduplication & Provenance

Implemented in [intelligence.py](file:///d:/ai%20career%20intelligence%20autonomous%20system/apps/api/app/services/intelligence.py):
1. **Listicle / Spam Rejection (`_is_noise_or_listicle`):** Filters aggregate roundup titles (`"Top 10 Internships"`, `"Best websites..."`, `"Telegram/WhatsApp updates"`), `/blog/` / `/articles/` posts, and non-job social domains (`youtube.com`, `reddit.com`, `quora.com`, `instagram.com`, `facebook.com`, `t.me`).
2. **URL Canonicalization (`_canonicalize_url`):** Normalizes scheme/host to lowercase, strips trailing slashes and fragments, and removes marketing parameters (`utm_*`, `fbclid`, `gclid`, `mc_cid`, `mc_eid`).
3. **Database Deduplication:** Matches existing rows by canonical `source_url` OR case-insensitive `(lower(title), lower(organization))` pair before computing SHA-256 `content_hash`.
4. **Freshness Lifecycle Verification:**
   - States enforced via DB `CHECK` constraint: `newly_discovered`, `accessible_verified`, `potentially_expired`, `expired_or_removed`, `unable_to_verify`.
   - `verify_opportunities_freshness()` (`POST /api/v1/research/verify-freshness` + ARQ cron `refresh_live_opportunities_and_monitors`) checks live HTTP status cleanly (never bypassing Cloudflare/CAPTCHA gates—marking `403`/`429` as `unable_to_verify` and `404`/`410` as `expired_or_removed` + `is_active = False`).

## 3. Crustdata Integration Status & Enrichment Pairing

- `CrustdataClient.search_jobs()` parses Crustdata's live `"job_listings"` response wrapper (`job_details` + `company.basic_info` + `company.locations`) and supports `"company.locations.country"` filtering for `"India"`.
- `CrustdataClient.identify_or_enrich_company()` enriches company domain/name with 24-hour Postgres cache in `public.organizations`, isolating Crustdata HTTP errors (`CrustdataError`) so Olostep discovery continues cleanly even if Crustdata quota is exhausted.
