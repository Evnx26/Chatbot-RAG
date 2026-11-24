#!/bin/sh
# Runs once, when the Postgres volume is first created.
# app_user is used by FastAPI. It is NOT a superuser and NOT a table owner,
# so Row-Level Security applies to it in full (see ADR 0001).
# The migrator role (POSTGRES_USER) is used by Alembic and the seed script.
set -e

psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" <<EOSQL
CREATE ROLE app_user LOGIN PASSWORD '${APP_DB_PASSWORD}'
  NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS;
EOSQL
