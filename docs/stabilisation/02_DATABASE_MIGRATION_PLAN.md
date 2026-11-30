# NexteRaS — Phase 2: Safe Database Migration & Reconciliation Plan

**Plan Date:** 2026-11-30  
**Source Database:** Local Docker PostgreSQL 17 (`opportunity-os-postgres`, `127.0.0.1:54332`)  
**Target Database:** Hosted Supabase PostgreSQL (`HOSTED_DIRECT_URL`)  
**Risk Level:** Low (purely additive schema reconciliation, official `PostgresSaver.setup()`, checkpoint security hardening, and idempotent `ON CONFLICT` catalog upsert; zero destructive drops/resets).

---

## 1. Audited Schema & Metadata Differences

Inspected directly via `phase1_db_deep_audit.py`:

| Schema Dimension | Local PG17 (`127.0.0.1:54332`) | Hosted Supabase (`HOSTED_DIRECT_URL`) | Action Required |
| :--- | :---: | :---: | :--- |
| Domain tables (`public.*`) | `32` | `32` | Exact match (`0` missing columns, types, constraints, or shared indexes) |
| LangGraph checkpoint tables (`public.*`) | `4` (`checkpoint_migrations`, `checkpoints`, `checkpoint_blobs`, `checkpoint_writes` + `7` indexes) | `0` | Execute official `PostgresSaver.setup()` (`langgraph-checkpoint-postgres==3.2.1`) via `HOSTED_DIRECT_URL`, then apply RLS & PostgREST grant lockdown migration |
| Functions & Triggers (`public.*`) | `2` app functions + `9` triggers | `2` app functions (`+ 114 pgvector functions in public`) + `9` triggers | Exact app trigger/function parity |
| RLS on domain tables (`public.*`) | `32/32` (`65` policies) | `32/32` (`65` policies) | Exact parity |
| `storage.objects` `resumes` bucket & RLS | `4` owner-folder policies (`Users can ...`) | `4` owner-folder policies (`nexteras_resumes_*_own`) | Both enforce private bucket + `auth.uid()` first folder prefix cleanly |
| `supabase_migrations.schema_migrations` | `10` rows (missing `20261128000001`, `20261128000002` rows even though DDL is present) | `9` rows (missing `20261125000001`, `20261127000001`, `20261128000002` rows even though DDL is present) | Idempotently reconcile missing tracking rows + record new `20261130000001` migration |

---

## 2. Data Classification & Migration Decision Matrix

| Category | Tables / Subset | Local Count | Hosted Pre-Migration | Decision & Rationale |
| :--- | :--- | :---: | :---: | :--- |
| **Simulation & Sandbox Data** | `simulation_companies`, Environment B `opportunities`, `opportunity_eligibility`, `opportunity_embeddings` | `3` / `3` / `3` / `3` | `3` / `3` / `3` / `3` | **ALREADY IDENTICAL** (`sim_companies_match: true`, `sim_opps_match: true`). Do not alter. |
| **Essential Reference & Provenance Data** | `organizations` (`0` test/dummy orgs found), `opportunity_sources` | `63` / `68` | `0` / `0` | **MIGRATE `organizations` & `opportunity_sources` IDEMPOTENTLY** (`ON CONFLICT DO NOTHING`) preserving UUID primary keys so foreign keys from `opportunities` remain intact. |
| **Environment A Real Opportunity Catalog** | Active `opportunities` (`opportunity_environment='real' AND is_active=true`, excluding inactive `3` rows) + `1:1` `opportunity_eligibility` + `opportunity_embeddings` (`384`-d) | `130` active | `0` | **MIGRATE + FRESH INGESTION + BACKFILL (Phase 2.4 & Phase 4):** Migrate genuine active Environment A listings + eligibility cleanly; backfill all missing/`failed` embeddings using real ML MiniLM `384`-d vectors; also run live Phase 4 Olostep/Crustdata ingestion directly against Hosted DB. |
| **Legitimate Existing User Data** | Hosted `public.profiles` (`5` existing accounts including owner accounts) & Owner's `student_profiles` / `career_passports` (`5d4087ee...`, BVRIT Narsapur, `9.20 CGPA`) | `5` hosted profiles | `5` hosted profiles | **PRESERVE HOSTED PROFILES INTACT;** migrate ONLY the owner's (`5d4087ee...`) legitimate `student_profiles` + `career_passports` (`ON CONFLICT DO NOTHING`). **Do NOT migrate** local-disk `resumes` (`LOCAL_RESUME_STORAGE_DIR` paths do not exist in Hosted Storage) or local test/sandbox `applications`. |
| **Test & Synthetic Users** | `ae301d2a` (`ws8-*@iitb.ac.in`), `7d3a03f3`/`d44ac67f`/`2de47096` (`@test.local`), `d0813d4a`/`2081e6e4` (`@sharklasers.com`), `cdd58a25` | `5+` local rows | Existing `2081e6e4` profile preserved on Hosted | **EXCLUDE ALL SYNTHETIC USER PROFILES, RESUMES, APPLICATIONS & INTERVIEWS FROM MIGRATION.** |
| **Temporary Development / Operational Telemetry** | `olostep_usage_logs` (`58`), `analytics_events` (`94`), `agent_sessions` (`3`), `agent_events` (`33`), `approval_requests` (`3`), `browser_execution_logs` (`1`), `voice_sessions` (`2`), `conversations` (`2`), `notifications` (`7`) | `203` total | `0` | **DO NOT MIGRATE:** Operational local test telemetry should not pollute production audit logs. |
| **Operational Checkpoint Rows** | `checkpoints` (`454`), `checkpoint_blobs` (`715`), `checkpoint_writes` (`2390`) | `3,559` rows | `0` tables | **CREATE TABLES ONLY (NO OLD DEV CHECKPOINT ROWS):** Run official `PostgresSaver.setup()` on Hosted Supabase so fresh production workflows checkpoint cleanly. |

---

## 3. Exact Execution & Dependency Order

1. **Backup Verification:** Run `create_hosted_backup.py` capturing all `32` Hosted `public` tables, `supabase_migrations`, `storage.buckets`, and `pg_policies` to `scratch/backups/hosted_backup_pre_stabilisation.json` prior to any writes.
2. **Official LangGraph Checkpoint Setup:** Run `langgraph-checkpoint-postgres==3.2.1` `PostgresSaver.from_conn_string(HOSTED_DIRECT_URL)` -> `saver.setup()` (creates `checkpoint_migrations` + `checkpoints` + `checkpoint_blobs` + `checkpoint_writes` + 3 `CONCURRENTLY` thread indexes cleanly in `autocommit=True` mode).
3. **Versioned Security Hardening Migration (`supabase/migrations/20261130000001_harden_langgraph_checkpoints_and_parity.sql`):**
   - Idempotently enables RLS (`ENABLE ROW LEVEL SECURITY`) on `checkpoints`, `checkpoint_blobs`, `checkpoint_writes`, `checkpoint_migrations` whenever those tables exist and revokes all privileges from `anon` and `authenticated` (`postgres` / `service_role` retain full backend access), preventing Supabase PostgREST exposure.
   - Apply `20261130000001` cleanly to both Hosted Supabase and Local PG17.
4. **Reconcile `supabase_migrations.schema_migrations`:** Insert missing verified migration tracking entries (`20261125000001`, `20261127000001`, `20261128000002`, `20261130000001` on Hosted; `20261128000001`, `20261128000002`, `20261130000001` on Local) cleanly using `ON CONFLICT (version) DO NOTHING`.
5. **Catalog & Owner Profile Migration (`HOSTED_DIRECT_URL`):**
   - Step 1: Upsert `organizations` (`63`)
   - Step 2: Upsert `opportunity_sources` (`68`)
   - Step 3: Upsert active Environment A `opportunities` (`opportunity_environment = 'real' AND is_active = true`) + `opportunity_eligibility` + existing `ready` `opportunity_embeddings`
   - Step 4: Upsert owner (`5d4087ee...`) `student_profiles` + `career_passports` (`ON CONFLICT DO NOTHING`)
   - (Followed immediately in Phase 4 by generating real `all-MiniLM-L6-v2` `384`-d embeddings for every non-`ready` Hosted opportunity + running live Olostep/Crustdata ingestion!)

---

## 4. Backup, Downtime & Rollback Procedures

- **Expected Downtime:** `0` seconds (`Zero downtime` — hosted frontend/API is pre-cutover, and all statements are additive `CREATE TABLE IF NOT EXISTS`, `ALTER TABLE ... ENABLE ROW LEVEL SECURITY`, and `ON CONFLICT DO NOTHING` / idempotent upserts).
- **Backup Location:** `scratch/backups/hosted_backup_pre_stabilisation.json` (excluded from Git).
- **Rollback Procedure:**
  - Remove Environment A migrated catalog (leaving `simulation` untouched): `DELETE FROM public.opportunities WHERE opportunity_environment = 'real'; DELETE FROM public.opportunity_sources; DELETE FROM public.organizations;`
  - Remove LangGraph checkpoint tables if reverting: `DROP TABLE IF EXISTS public.checkpoint_writes, public.checkpoint_blobs, public.checkpoints, public.checkpoint_migrations CASCADE;`
  - Remove migration tracking rows added in step 4 if reverting CLI state.

---

## 5. Validation Queries (Run Post-Migration)

1. Verify `36` `public` tables (`32` domain + `4` checkpoint) and `RLS enabled = true` across ALL `36` tables on Hosted Supabase.
2. Verify `anon` & `authenticated` have `0` privileges on `checkpoints*` tables (`information_schema.role_table_grants` check).
3. Verify `pgvector` `vector(384)` dimension and `ready` embedding count `==` active `opportunities` count.
4. Verify zero synthetic/test email profiles (`test.local`, `ws8-`, `e2e-`) added to Hosted `public.profiles`.
5. Verify referential integrity (`0` orphaned `opportunity_eligibility`, `opportunity_embeddings`, or `opportunities.organization_id`).
