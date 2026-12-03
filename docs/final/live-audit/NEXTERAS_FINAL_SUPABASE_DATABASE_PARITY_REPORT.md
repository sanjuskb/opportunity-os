# NexteRaS — Final Supabase & Database Parity Report

**Audit Date:** 2026-11-29  
**Local Runtime:** Docker `opportunity-os-postgres` (`pgvector:pg17`) at `127.0.0.1:54332`  
**Hosted Target:** Supabase Project (`HOSTED_DATABASE_URL`, PG17 + `pgvector` + Supabase Storage)

---

## 1. Live Parity Comparison Table

| Dimension | Local PG17 (`127.0.0.1:54332`) | Hosted Supabase (`HOSTED_DATABASE_URL`) | Status |
| :--- | :---: | :---: | :--- |
| `public` Domain Tables | `32` | `32` | **VERIFIED COMPLETE** |
| LangGraph Checkpointer Tables | `4` (`checkpoint_blobs`, `checkpoint_migrations`, `checkpoint_writes`, `checkpoints`) | `0` | Expected until production FastAPI runs `PostgresSaver.setup()` |
| RLS-Enabled `public` Tables | `32` | `32` | **VERIFIED COMPLETE** |
| `public` Schema RLS Policies | `65` | `65` | **VERIFIED COMPLETE** |
| `storage.objects` RLS Enabled | `true` (local dev bypass N/A) | `true` (`relrowsecurity = true`) | **VERIFIED COMPLETE** |
| `storage.objects` RLS Policies | `4` | `4` (`nexteras_resumes_{select,insert,update,delete}_own`) | **VERIFIED COMPLETE** |
| `opportunity_embeddings` Vector Column | `vector(384)` | `vector(384)` | **VERIFIED COMPLETE** |
| `simulation_companies` | `3` | `3` | **VERIFIED COMPLETE** |
| Environment B `simulation` Opportunities | `3` | `3` (`3/3` ready embeddings) | **VERIFIED COMPLETE** |
| Environment A `real` Opportunities | `112` at baseline (`133` active total post-discovery; `101` ready embeddings at parity snapshot) | `0` | Hosted catalog needs initial ingestion run |
| Private `resumes` Storage Bucket | N/A | Private (`public: false`, `5MB`, 5 MIME types) | **VERIFIED COMPLETE** |
| `supabase_migrations.schema_migrations` | Local bootstrap + migrations | `9` rows (missing `20261127000001` & `20261128000002` bookkeeping rows though columns exist) | Reconcile tracking rows before automated CLI push |

---

## 2. Hosted Storage RLS Verification (4 Policies + Live Isolation)

Verified against Hosted Supabase `pg_policies` and `pg_class`:
1. `nexteras_resumes_select_own` (`SELECT`, `PERMISSIVE`, role `{authenticated}`): `(bucket_id = 'resumes'::text) AND ((storage.foldername(name))[1] = (auth.uid())::text)`
2. `nexteras_resumes_insert_own` (`INSERT`, `PERMISSIVE`, role `{authenticated}`): `with_check` enforces same bucket + `auth.uid()` first folder prefix
3. `nexteras_resumes_update_own` (`UPDATE`, `PERMISSIVE`, role `{authenticated}`): both `qual` and `with_check` enforce same bucket + `auth.uid()` first folder prefix
4. `nexteras_resumes_delete_own` (`DELETE`, `PERMISSIVE`, role `{authenticated}`): `qual` enforces same bucket + `auth.uid()` first folder prefix

Functional REST checks with temporary Supabase users A & B:
- Owner upload (`200`), download (`200`, `45` bytes), update (`200`), delete (`200`) -> **PASS**.
- Owner upload into B's folder -> **HTTP 400 / 403 `AccessDenied`** -> **PASS**.
- Anonymous public and authenticated-object URLs -> **HTTP 400 / 404** (`NoSuchBucket` / `NoSuchKey`) -> **PASS**.
- Cross-user download (`NoSuchKey` `400/404`), update (`AccessDenied` `400/403`), delete (`AccessDenied` `400/403`) -> **PASS**.

---

## 3. Supabase Auth, OAuth & Resend Email Delivery Findings

- **OAuth Redirect Probes:** `GET /auth/v1/authorize` for `google`, `github` (`client_id=Ov23li...EHeo`), and `linkedin_oidc` (`app_id=265170279`) return `302`/`303` to provider login endpoints with `error_hint_detected: false`. Interactive login via third-party consent requires manual user credentials.
- **Resend API Keys:** Both supplied keys (`key_1`, `key_2`) succeeded (`HTTP 200 OK`) against `https://api.resend.com/domains`, replacing the old `.env` key (`HTTP 400 API key is invalid`). Local `.env` now holds `key_1`.
- **Blocking External Issue:** Both Resend keys currently return `domains: []`, and Hosted Supabase Auth SMTP still rejects signup/OTP delivery with **`HTTP 500 Error sending confirmation email`**.

---

## 4. Schema Migration Drift Note

Hosted `supabase_migrations.schema_migrations` lists `9` migrations (`20261123000001` through `20261128000001`, omitting `20261127000001_resume_storage_and_metadata` and `20261128000002_canonical_passport_and_application_meta`). Direct `information_schema.columns` inspection confirms all columns from those two files (`resumes.file_sha256`, `student_profiles.{phone,linkedin_url,github_url,career_goals}`, `career_passports.work_experience`, `applications.confirmation_code`) **already exist** on Hosted Supabase PostgreSQL.
