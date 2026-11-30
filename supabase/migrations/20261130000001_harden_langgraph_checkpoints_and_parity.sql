-- Harden LangGraph PostgresSaver checkpoint tables against Supabase PostgREST exposure
-- and establish clean parity between Hosted Supabase and Local PostgreSQL 17.
-- Note: checkpoint tables are created lazily by official PostgresSaver.setup(), so this
-- migration guards with to_regclass() so clean-DB static/CI runs stay idempotent.

DO $$
DECLARE
    tbl TEXT;
    ckpt_tables TEXT[] := ARRAY[
        'checkpoints',
        'checkpoint_blobs',
        'checkpoint_writes',
        'checkpoint_migrations'
    ];
BEGIN
    FOREACH tbl IN ARRAY ckpt_tables LOOP
        IF to_regclass('public.' || tbl) IS NOT NULL THEN
            EXECUTE format('ALTER TABLE public.%I ENABLE ROW LEVEL SECURITY', tbl);

            IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'anon') THEN
                EXECUTE format('REVOKE ALL ON TABLE public.%I FROM anon', tbl);
            END IF;

            IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'authenticated') THEN
                EXECUTE format('REVOKE ALL ON TABLE public.%I FROM authenticated', tbl);
            END IF;

            IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'service_role') THEN
                EXECUTE format('GRANT ALL ON TABLE public.%I TO service_role', tbl);
            END IF;
        END IF;
    END LOOP;
END
$$;
