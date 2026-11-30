# NexteRaS — Phase 2: Database Migration & Reconciliation Results

**Executed:** 2026-11-30  
**Source Database:** Local Docker PostgreSQL 17 (`opportunity-os-postgres`, `127.0.0.1:54332`)  
**Target Database:** Hosted Supabase PostgreSQL (`HOSTED_DIRECT_URL`)  
**Pre-Migration Backup:** `C:\Users\sanju\.gemini\antigravity\brain\05a620e3-a32b-40d9-b57f-51f736494b5c\scratch\backups\hosted_backup_pre_stabilisation.json` (`106,796` bytes; `32` public tables, `9` migrations, `69` policies)

---

## 1. Execution Summary

1. **Hosted Pre-Migration Backup:** Exported all `32` `public` tables, `supabase_migrations.schema_migrations` (`9` rows), `pg_policies` (`69` policies), and `storage.buckets` (`resumes`, private) into `hosted_backup_pre_stabilisation.json` before any schema or data write.
2. **Official LangGraph Checkpointer Setup (`langgraph-checkpoint-postgres==3.2.1`):** Executed `PostgresSaver.from_conn_string(HOSTED_DIRECT_URL)` -> `saver.setup()` directly against Hosted Supabase, creating `checkpoint_migrations` (`0..9`), `checkpoints`, `checkpoint_blobs`, `checkpoint_writes`, and all `7` indexes cleanly without copying stale development checkpoint rows.
3. **Versioned Security Hardening Migration (`supabase/migrations/20261130000001_harden_langgraph_checkpoints_and_parity.sql`):**
   - Idempotently enabled `ROW LEVEL SECURITY` on `checkpoints`, `checkpoint_blobs`, `checkpoint_writes`, and `checkpoint_migrations` via `to_regclass()` guards (verified clean-DB safe with `pytest tests\unit\test_migrations_static.py`: `11 passed in 0.52s`).
   - Revoked all table privileges from `anon` and `authenticated` roles while granting `ALL` to `service_role`.
   - Applied cleanly to both Local PG17 and Hosted Supabase.
4. **Migration History Reconciliation (`supabase_migrations.schema_migrations`):**
   - Added the `4` missing version entries on Hosted (`20261125000001`, `20261127000001`, `20261128000002`, `20261130000001`), bringing Hosted to `13` migrations (`= 13` `.sql` files in `supabase/migrations/`).
   - Added the `3` missing filename entries on Local (`20261128000001_...`, `20261128000002_...`, `20261130000001_...`), bringing Local to `13` tracked migrations.
5. **Selective Idempotent Catalog & Owner Profile Migration:** Executed inside a single Hosted transaction (`ON CONFLICT DO NOTHING`):

| Table / Subset | Local Source | Hosted Before | Inserted | Hosted After | Exclusion / Safety Notes |
| :--- | :---: | :---: | :---: | :---: | :--- |
| `organizations` | `63` | `0` | `63` | `63` | Preserved UUID keys |
| `opportunity_sources` | `68` | `0` | `68` | `68` | Provenance intact |
| `opportunities` (active `real` + `simulation`) | `130` real (`+3` sim) | `3` sim | `130` real | `133` (`130` real, `3` sim) | Excluded `3` inactive local test rows |
| `opportunity_eligibility` | `130` real (`+3` sim) | `3` sim | `130` real | `133` | `1:1` FK integrity preserved |
| `opportunity_embeddings` | `130` real (`+3` sim) | `3` sim | `130` real | `133` | `100` ready + `33` failed pre-Phase-4 backfill |
| `student_profiles` (owner `5d4087ee...`) | `1` owner | `0` | `1` | `1` | Excluded synthetic `ws8-*`, `test.local`, `sharklasers` profiles |
| `career_passports` (owner `5d4087ee...`) | `1` owner | `0` | `1` | `1` | Matches Hosted `profiles.id = 5d4087ee-386a-4c10-b859-a414b544a560` |
| Synthetic/test `profiles`, `resumes`, `applications`, telemetry | Excluded | Intact (`5` profiles) | `0` | `5` profiles | Zero local-disk paths or test artifacts leaked |

---

## 2. Post-Migration Schema Parity & Integrity Verification

Verified immediately via `phase1_db_deep_audit.py` and `phase2_integrity_check.py`:

| Metric | Local PG17 | Hosted Supabase | Parity / Result |
| :--- | :---: | :---: | :--- |
| `public` tables | `36` | `36` | **Exact match (`0` diffs)** |
| Columns, types, constraints & shared indexes | Identical | Identical | **`0` diffs across all `36` tables** |
| App triggers (`public`) | `9` | `9` | **Exact match (`0` diffs)** |
| RLS enabled on `public` tables | `36 / 36` | `36 / 36` | **100% RLS enforced** |
| `public` policies / `storage.objects` policies | `65` / `4` | `65` / `4` | **All tables & private `resumes` bucket protected** |
| Checkpoint privileges for `anon` / `authenticated` | `0` | `0` | **Zero PostgREST exposure (`service_role` only)** |
| Orphaned eligibility / embeddings / organizations | — | `0 / 0 / 0` | **100% referential integrity** |
| Missing `1:1` eligibility or embedding rows | — | `0 / 0` | **All `133` opportunities complete** |
| Synthetic test profiles (`test.local`, `ws8-`, `e2e-`) | `>=5` (dev) | `0` | **Clean Hosted identity table** |
| Vector dimension (`vector_dims`) | `384` | `384` | **`all-MiniLM-L6-v2` canonical dimension** |
