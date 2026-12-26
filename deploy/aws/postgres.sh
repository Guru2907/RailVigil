#!/usr/bin/env bash
# PostgreSQL 17 + PostGIS on the server itself (called by setup.sh).
# The database sits next to the app, so a query takes about 1 ms instead of
# the 80+ ms it takes to reach a database in another region.
#
# The app's OS user `railvigil` logs in to its database of the same name over
# the local socket (peer authentication), so there is no database password:
#   DATABASE_URL=postgresql+psycopg2:///railvigil?host=/var/run/postgresql
# PostgreSQL listens on localhost only. Safe to run again.
set -euo pipefail

if ! command -v /usr/lib/postgresql/17/bin/postgres >/dev/null; then
  echo "==> PostgreSQL 17 and PostGIS (PGDG apt repository)"
  sudo apt-get install -y postgresql-common
  sudo /usr/share/postgresql-common/pgdg/apt.postgresql.org.sh -y
  sudo apt-get install -y postgresql-17 postgresql-17-postgis-3
fi

echo "==> database and role"
sudo -u postgres psql -v ON_ERROR_STOP=1 -q <<'SQL'
SELECT 'CREATE ROLE railvigil LOGIN'
WHERE NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'railvigil')\gexec
SELECT 'CREATE DATABASE railvigil OWNER railvigil'
WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = 'railvigil')\gexec
SQL
# PostGIS needs a superuser to install; the app only uses it.
sudo -u postgres psql -v ON_ERROR_STOP=1 -q -d railvigil -c 'CREATE EXTENSION IF NOT EXISTS postgis;'
sudo -u postgres psql -tAc "SELECT version()" | head -1
