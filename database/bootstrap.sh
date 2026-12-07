#!/bin/sh
set -eu
case "$POSTGRES_USER" in
  profit_owner|profit_app|profit_reader) echo "Choose a separate PostgreSQL bootstrap user." >&2; exit 1 ;;
esac
export PGPASSWORD="$POSTGRES_PASSWORD"
psql -X -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "${1:-$POSTGRES_DB}" \
  --set=owner_password="$ENTERPRISE_OWNER_PASSWORD" \
  --set=app_password="$ENTERPRISE_APP_PASSWORD" \
  --set=reader_password="$ENTERPRISE_READER_PASSWORD" <<'SQL'
BEGIN;
SELECT 'CREATE ROLE profit_owner LOGIN' WHERE NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'profit_owner') \gexec
SELECT 'CREATE ROLE profit_app LOGIN' WHERE NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'profit_app') \gexec
SELECT 'CREATE ROLE profit_reader LOGIN' WHERE NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'profit_reader') \gexec
ALTER ROLE profit_owner WITH NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS PASSWORD :'owner_password';
ALTER ROLE profit_app WITH NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS PASSWORD :'app_password';
ALTER ROLE profit_reader WITH NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS PASSWORD :'reader_password';
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
GRANT USAGE, CREATE ON SCHEMA public TO profit_owner;
SELECT 'ALTER TABLE public.alembic_version OWNER TO profit_owner' WHERE to_regclass('public.alembic_version') IS NOT NULL \gexec
CREATE SCHEMA IF NOT EXISTS enterprise AUTHORIZATION profit_owner;
CREATE SCHEMA IF NOT EXISTS investigation AUTHORIZATION profit_owner;
GRANT USAGE ON SCHEMA enterprise TO profit_app, profit_reader;
COMMIT;
SQL
