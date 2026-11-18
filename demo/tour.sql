-- ===========================================================================
-- Part B database tour - the psql script used in the demo video.
--
--   cd <repo root>
--   psql -X -h 127.0.0.1 -d recipe_db -f demo/tour.sql
--
-- Nothing here modifies data: section 5 issues two statements that the schema is
-- supposed to reject, and both run inside BEGIN ... ROLLBACK, so the database
-- is unchanged when the script ends. Sections match docs/demo_runbook.md.
-- ===========================================================================

\pset pager off
\echo
-- >>> section 1
\echo '====================================================================='
\echo ' 1. The eleven tables, as the server reports them'
\echo '====================================================================='
SELECT relname                                        AS table_name,
       to_char(reltuples::bigint, 'FM999,999')        AS planner_rows,
       pg_size_pretty(pg_total_relation_size(oid))    AS total_size
FROM pg_class
WHERE relkind = 'r' AND relnamespace = 'public'::regnamespace
ORDER BY pg_total_relation_size(oid) DESC;

\echo
\echo '  exact counts - the numbers the report quotes:'
SELECT count(*) AS recipes              FROM recipes;
SELECT count(*) AS ingredient_lines     FROM ingredients;
SELECT count(*) AS search_documents     FROM recipe_search_document;

\echo
-- >>> section 2
\echo '====================================================================='
\echo ' 2. What one table enforces: columns, PK, two CHECKs, one FK'
\echo '====================================================================='
\d+ recipe_allergens

\echo
\echo '  the four secondary indexes (the other twelve index objects are PKs,'
\echo '  plus one UNIQUE constraint index on ingredient_master):'
SELECT indexname,
       substring(indexdef FROM 'USING .*') AS definition
FROM pg_indexes
WHERE schemaname = 'public' AND indexname LIKE 'idx\_%'
ORDER BY indexname;

\echo
-- >>> section 3
\echo '====================================================================='
\echo ' 3. The three delivered queries, run from sql/queries.sql'
\echo '====================================================================='
\timing on
\i sql/queries.sql
\timing off

\echo
-- >>> section 4
\echo '====================================================================='
\echo ' 4. Did the data survive the pipeline intact?'
\echo '====================================================================='
-- 103,908 raw CSV lines folded into 95,912 ingredient rows by the merge rules.
SELECT sum(merged_row_count)          AS raw_lines_accounted_for,
       count(*)                       AS merged_rows
FROM ingredients;

-- Every derived flag and counter must agree with the rows it was derived from.
SELECT count(*) AS recipes_with_wrong_ingredient_count
FROM recipes r
JOIN (SELECT recipe_id, count(*) AS n FROM ingredients GROUP BY recipe_id) i
  ON i.recipe_id = r.recipe_id
WHERE r.ingredient_count <> i.n;

SELECT count(*) AS allergen_rows_with_wrong_count
FROM recipe_allergens
WHERE allergen_count <> (has_gluten::int + has_milk::int + has_egg::int
       + has_fish::int + has_shellfish::int + has_tree_nuts::int
       + has_sesame::int + has_soy::int + has_mustard::int + has_peanut::int);

\echo
-- >>> section 5
\echo '====================================================================='
\echo ' 5. Constraints reject bad data (both statements are rolled back)'
\echo '====================================================================='
\echo '  a) total_time_minutes must equal prep_time_minutes + cook_time_minutes:'
BEGIN;
UPDATE recipes SET total_time_minutes = total_time_minutes + 7
WHERE recipe_id = 'RCP00001';
ROLLBACK;

\echo '  b) spice_level is a closed vocabulary:'
BEGIN;
UPDATE recipes SET spice_level = 'Extreme' WHERE recipe_id = 'RCP00001';
ROLLBACK;

\echo '  the row is untouched:'
SELECT recipe_id, total_time_minutes, prep_time_minutes, cook_time_minutes, spice_level
FROM recipes WHERE recipe_id = 'RCP00001';

\echo
-- >>> section 6
\echo '====================================================================='
\echo ' 6. Next: python3 demo/index_experiment.py  (index on vs index off)'
\echo '====================================================================='
