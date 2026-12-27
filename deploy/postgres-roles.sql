-- Databases and roles of AD-2: app_rw writes `app`, dbt_ro_app reads it, lake_rw owns `lake`.
-- Read-only access is enforced by these grants, not by convention.
--
-- Run by the db-init service before every migration, as the superuser. It can run any
-- number of times. Passwords come from the environment, never from this file.

\set ON_ERROR_STOP on
\getenv app_password APP_DB_PASSWORD
\getenv dbt_password DBT_DB_PASSWORD
\getenv lake_password LAKE_DB_PASSWORD

SELECT format('CREATE ROLE %I', name)
FROM unnest(ARRAY['app_rw', 'dbt_ro_app', 'lake_rw']) AS name
WHERE NOT EXISTS (SELECT FROM pg_roles WHERE rolname = name) \gexec

-- Setting the password on every run makes a change in .env take effect.
ALTER ROLE app_rw WITH LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE PASSWORD :'app_password';
ALTER ROLE dbt_ro_app WITH LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE PASSWORD :'dbt_password';
ALTER ROLE lake_rw WITH LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE PASSWORD :'lake_password';

SELECT 'CREATE DATABASE lake'
WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = 'lake') \gexec

-- The owner of a database owns its `public` schema (pg_database_owner) and may create
-- tables there: app_rw for the migrations, lake_rw for the DuckLake catalog.
ALTER DATABASE app OWNER TO app_rw;
ALTER DATABASE lake OWNER TO lake_rw;

REVOKE ALL ON DATABASE app, lake FROM PUBLIC;
GRANT CONNECT ON DATABASE app TO app_rw, dbt_ro_app;
GRANT CONNECT ON DATABASE lake TO lake_rw;

\connect app

-- Tables migrated before these roles existed belong to the superuser: hand them over.
DO $$
DECLARE
    item record;
BEGIN
    FOR item IN
        SELECT tablename FROM pg_tables
        WHERE schemaname = 'public' AND tableowner <> 'app_rw'
    LOOP
        EXECUTE format('ALTER TABLE public.%I OWNER TO app_rw', item.tablename);
    END LOOP;
END
$$;

-- dbt sees the schema but no table: each migration grants SELECT to dbt_ro_app on the
-- tables dbt may read (AD-2), one by one, so that run_note is never readable.
GRANT USAGE ON SCHEMA public TO dbt_ro_app;
