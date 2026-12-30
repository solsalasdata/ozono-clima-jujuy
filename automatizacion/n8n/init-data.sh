#!/bin/bash
set -euo pipefail

# Crea el usuario no root de n8n y deja lista la tabla de corridas.
if [ -n "${POSTGRES_NON_ROOT_USER:-}" ] && [ -n "${POSTGRES_NON_ROOT_PASSWORD:-}" ]; then
  psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" <<-EOSQL
    CREATE USER ${POSTGRES_NON_ROOT_USER} WITH PASSWORD '${POSTGRES_NON_ROOT_PASSWORD}';
    GRANT ALL PRIVILEGES ON DATABASE ${POSTGRES_DB} TO ${POSTGRES_NON_ROOT_USER};
    GRANT CREATE, USAGE ON SCHEMA public TO ${POSTGRES_NON_ROOT_USER};
EOSQL
else
  echo "SETUP INFO: faltan POSTGRES_NON_ROOT_USER o POSTGRES_NON_ROOT_PASSWORD"
fi

psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" \
  -f /schema/schema.sql

if [ -n "${POSTGRES_NON_ROOT_USER:-}" ]; then
  psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" <<-EOSQL
    GRANT SELECT, INSERT ON corridas_clima_jujuy TO ${POSTGRES_NON_ROOT_USER};
    GRANT USAGE, SELECT ON SEQUENCE corridas_clima_jujuy_id_seq TO ${POSTGRES_NON_ROOT_USER};
EOSQL
fi
