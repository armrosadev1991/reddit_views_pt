#!/usr/bin/env bash
# Initialises the energy_markets catalog, schemas and Delta table locations
# in OSS Unity Catalog via its REST API.
# Runs once at startup via the uc-init service in docker-compose.

set -euo pipefail

UC_URI="${UC_URI:-http://unity-catalog:8080}"
CATALOG="energy_markets"
DATA_ROOT="${DATA_ROOT:-/data}"

echo "[uc-init] Waiting for Unity Catalog at ${UC_URI}..."
until curl -sf "${UC_URI}/api/2.1/unity-catalog/catalogs" > /dev/null; do
  sleep 2
done
echo "[uc-init] Unity Catalog is up."

create_catalog() {
  local name=$1
  curl -sf -X POST "${UC_URI}/api/2.1/unity-catalog/catalogs" \
    -H "Content-Type: application/json" \
    -d "{\"name\": \"${name}\", \"comment\": \"ENTSO-E energy market data\"}" \
    && echo "[uc-init] Catalog '${name}' created." \
    || echo "[uc-init] Catalog '${name}' already exists (skipping)."
}

create_schema() {
  local catalog=$1 schema=$2
  curl -sf -X POST "${UC_URI}/api/2.1/unity-catalog/schemas" \
    -H "Content-Type: application/json" \
    -d "{\"name\": \"${schema}\", \"catalog_name\": \"${catalog}\"}" \
    && echo "[uc-init] Schema '${catalog}.${schema}' created." \
    || echo "[uc-init] Schema '${catalog}.${schema}' already exists (skipping)."
}

create_table() {
  local catalog=$1 schema=$2 table=$3 location=$4 comment=$5
  curl -sf -X POST "${UC_URI}/api/2.1/unity-catalog/tables" \
    -H "Content-Type: application/json" \
    -d "{
      \"name\": \"${table}\",
      \"catalog_name\": \"${catalog}\",
      \"schema_name\": \"${schema}\",
      \"table_type\": \"EXTERNAL\",
      \"data_source_format\": \"DELTA\",
      \"storage_location\": \"${location}\",
      \"comment\": \"${comment}\"
    }" \
    && echo "[uc-init] Table '${catalog}.${schema}.${table}' registered." \
    || echo "[uc-init] Table '${catalog}.${schema}.${table}' already exists (skipping)."
}

create_catalog "${CATALOG}"

for schema in bronze silver gold; do
  create_schema "${CATALOG}" "${schema}"
done

create_table "${CATALOG}" "bronze" "prices" \
  "${DATA_ROOT}/bronze/prices" \
  "Raw ENTSO-E day-ahead price events from Kafka (append-only)"

create_table "${CATALOG}" "silver" "prices" \
  "${DATA_ROOT}/silver/prices" \
  "Cleaned, typed and deduplicated day-ahead price records"

create_table "${CATALOG}" "gold" "price_analytics" \
  "${DATA_ROOT}/gold/price_analytics" \
  "Hourly aggregations with price spike and PT-ES spread alerts"

echo "[uc-init] Initialisation complete."
