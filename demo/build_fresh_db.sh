#!/usr/bin/env bash
# Build a throwaway copy of the database from the delivered files - the
# "database setup" shot in the demo video.
#
#   bash demo/build_fresh_db.sh            # creates recipe_demo
#   bash demo/build_fresh_db.sh mydb       # any other name
#
# It never touches recipe_db. Drop the scratch database afterwards with
#   dropdb -h 127.0.0.1 recipe_demo
set -euo pipefail

DB=${1:-recipe_demo}
ROOT=$(cd "$(dirname "$0")/.." && pwd)
export PATH="/Applications/Postgres.app/Contents/Versions/latest/bin:$PATH"
PSQL=${PSQL:-psql}

echo "== 1/4 create an empty database: $DB =="
dropdb -h 127.0.0.1 --if-exists "$DB"
createdb -h 127.0.0.1 "$DB"

echo
echo "== 2/4 sql/schema.sql: 11 tables, constraints, no data =="
time "$PSQL" -X -q -h 127.0.0.1 -d "$DB" -v ON_ERROR_STOP=1 -f "$ROOT/sql/schema.sql"

echo
echo "== 3/4 part_a/sql/load_clean.sql: COPY of the cleaned CSVs =="
# The \copy paths inside the file are relative to part_a/, so run it from there.
cd "$ROOT/part_a"
time "$PSQL" -X -q -h 127.0.0.1 -d "$DB" -v ON_ERROR_STOP=1 -f sql/load_clean.sql
cd "$ROOT"

echo
echo "== 4/4 sql/index.sql: 4 query indexes (plus the 1 UNIQUE constraint index), then ANALYZE =="
time "$PSQL" -X -q -h 127.0.0.1 -d "$DB" -v ON_ERROR_STOP=1 -f sql/index.sql

echo
echo "== verify =="
"$PSQL" -X -h 127.0.0.1 -d "$DB" -P pager=off \
    -c "SELECT count(*) AS recipes FROM recipes" \
    -c "SELECT count(*) AS ingredient_lines FROM ingredients" \
    -c "SELECT count(*) AS index_objects FROM pg_indexes WHERE schemaname = 'public'"

echo
echo "Built $DB from schema + CSV, no dump involved. Drop it with: dropdb -h 127.0.0.1 $DB"
