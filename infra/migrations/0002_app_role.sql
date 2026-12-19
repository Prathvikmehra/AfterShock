-- Non-superuser application role. Run as a superuser after 0001_initial_schema.sql.
-- Application code and isolation tests must connect as this role, not as a
-- superuser that could bypass row-level security or ownership checks.

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'aftershock_app') THEN
        CREATE ROLE aftershock_app NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS;
    END IF;
END;
$$;

GRANT USAGE ON SCHEMA public TO aftershock_app;
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO aftershock_app;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO aftershock_app;

ALTER DEFAULT PRIVILEGES IN SCHEMA public
    GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO aftershock_app;
ALTER DEFAULT PRIVILEGES IN SCHEMA public
    GRANT USAGE, SELECT ON SEQUENCES TO aftershock_app;

-- To log in locally, create a login role that inherits aftershock_app and set
-- its password only in the local environment (never commit it):
--   CREATE ROLE aftershock_login LOGIN IN ROLE aftershock_app;
--   ALTER ROLE aftershock_login PASSWORD '<local-only-password>';
