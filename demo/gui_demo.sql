-- ============================================================================
-- Part B demo - the GUI (DBeaver) version of demo/tour.sql.
--
-- tour.sql is written for psql: it prints section banners with \echo and looks
-- at a table with \d. DBeaver cannot run psql meta-commands, so this file is
-- the same tour written as plain SQL. Open it in DBeaver, put the cursor inside
-- a statement, press Ctrl+Enter - on macOS that is Cmd+Return - to run that ONE
-- statement; the result appears in the grid under the editor.
--
-- The sections match tour.sql and docs/demo_runbook.md, so the narration does
-- not change:
--   1  the eleven tables and the exact counts
--   2  what one table enforces: its constraints, then the four indexes
--   3  the three delivered queries - run those from sql/queries.sql
--   4  did the data survive the pipeline intact
--   5  constraints reject bad data
--   6  optional: the same query with every index access path switched off
--
-- Nothing here modifies data. The two UPDATEs in section 5 are always rejected
-- by a CHECK constraint, so they are safe with auto-commit on - which is why
-- this version needs no BEGIN ... ROLLBACK.
-- ============================================================================


-- >>> 1 ---------------------------------------------------------------------
-- The eleven tables, biggest first, with the row count the planner believes.
SELECT relname                                    AS table_name,
       to_char(reltuples::bigint, 'FM999,999')     AS planner_rows,
       pg_size_pretty(pg_total_relation_size(oid)) AS total_size
FROM pg_class
WHERE relkind = 'r'
  AND relnamespace = 'public'::regnamespace
ORDER BY pg_total_relation_size(oid) DESC;

-- The exact counts the report quotes (9,997 / 95,912 / 9,997).
SELECT count(*) AS recipes          FROM recipes;
SELECT count(*) AS ingredient_lines FROM ingredients;
SELECT count(*) AS search_documents FROM recipe_search_document;


-- >>> 2 --------------------------------------------------------- constraints
-- One row per constraint on one table: the PK, the two CHECKs, the FK.
-- The last row ends with DEFERRABLE INITIALLY DEFERRED - that is the sentence
-- "the loader can insert children before parents".
SELECT conname,
       pg_get_constraintdef(oid) AS definition
FROM pg_constraint
WHERE conrelid = 'recipe_allergens'::regclass
ORDER BY CASE contype WHEN 'p' THEN 1 WHEN 'c' THEN 2
                      WHEN 'f' THEN 3 ELSE 4 END,
         conname;

-- The whole schema in four rows: 56 CHECK, 10 FOREIGN KEY, 11 PRIMARY KEY, 1 UNIQUE.
SELECT CASE contype WHEN 'c' THEN 'CHECK'
                    WHEN 'f' THEN 'FOREIGN KEY'
                    WHEN 'p' THEN 'PRIMARY KEY'
                    WHEN 'u' THEN 'UNIQUE'
                    ELSE contype::text END AS kind,
       count(*) AS objects
FROM pg_constraint
WHERE connamespace = 'public'::regnamespace
GROUP BY contype
ORDER BY count(*) DESC;

-- The four secondary indexes. The other twelve index objects in the schema are
-- the eleven primary keys plus one UNIQUE constraint index on ingredient_master.
SELECT indexname,
       substring(indexdef FROM 'USING .*') AS definition
FROM pg_indexes
WHERE schemaname = 'public'
  AND indexname LIKE 'idx\_%'
ORDER BY indexname;


-- >>> 3 --------------------------------------------------------- the queries
-- Open sql/queries.sql in DBeaver, put the cursor inside q1, q2 or q3 and press
-- Ctrl+Enter (Cmd+Return on macOS). They are plain SQL, so no adaptation is
-- needed. For the shape of the plan, use the editor's "Explain execution plan
-- (Analyze)" action instead of Ctrl+Enter.
--
-- The three results are 10, 14 and 20 rows - the same as in
-- docs/evidence/query_results.txt.


-- >>> 4 ------------------------------------------------------------ integrity
-- 103,908 raw CSV lines folded into 95,912 ingredient rows by the merge rules.
SELECT sum(merged_row_count) AS raw_lines_accounted_for,
       count(*)              AS merged_rows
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


-- >>> 5 ---------------------------------------------- constraints reject data
-- a) total_time_minutes must equal prep_time_minutes + cook_time_minutes.
--    Expected: ERROR ... violates check constraint "total_time_is_prep_plus_cook"
UPDATE recipes SET total_time_minutes = total_time_minutes + 7
WHERE recipe_id = 'RCP00001';

-- b) spice_level is a closed vocabulary.
--    Expected: ERROR ... violates check constraint "recipes_spice_level_check"
UPDATE recipes SET spice_level = 'Extreme' WHERE recipe_id = 'RCP00001';

-- The row is untouched: 172 = 43 + 129, spice_level Mild.
SELECT recipe_id, total_time_minutes, prep_time_minutes, cook_time_minutes, spice_level
FROM recipes
WHERE recipe_id = 'RCP00001';


-- >>> 6 ----------------------------- optional: the same query, no index paths
-- Run these three SETs, then run the copied q3 below with
-- "Explain execution plan (Analyze)": the plan becomes Seq Scan on
-- recipe_search_document and the time goes from ~13 ms to ~280 ms.
-- SET is session scope, so all of this has to happen in THIS editor tab (one
-- connection). RESET ALL at the end of the section puts the session back.
--
-- demo/index_experiment.py does the same thing behind the scenes, inside a
-- transaction it rolls back. Nothing here modifies data either.
SET enable_indexscan     = off;
SET enable_indexonlyscan = off;
SET enable_bitmapscan    = off;

-- q3, copied verbatim from sql/queries.sql (keep the two in sync).
WITH input AS (
    SELECT 'chicken curry'::text AS user_query,
           20::int               AS row_limit
),
query AS (
    SELECT plainto_tsquery('english', user_query) AS tsq
    FROM input
),
hits AS (
    SELECT d.recipe_id,
           ts_rank(to_tsvector('english', d.search_document), q.tsq, 32) AS rank
    FROM recipe_search_document d
    CROSS JOIN query q
    WHERE to_tsvector('english', d.search_document) @@ q.tsq
    ORDER BY rank DESC, d.recipe_id
    LIMIT (SELECT row_limit FROM input)
)
SELECT r.recipe_id,
       r.recipe_name,
       r.cuisine,
       r.category,
       r.total_time_minutes,
       round(h.rank::numeric, 5) AS rank,
       ts_headline('english', d.search_document, q.tsq,
                   'StartSel=<b>, StopSel=</b>, MaxWords=25, MinWords=8') AS headline
FROM hits h
JOIN recipes r                ON r.recipe_id = h.recipe_id
JOIN recipe_search_document d ON d.recipe_id = h.recipe_id
CROSS JOIN query q
ORDER BY h.rank DESC, r.recipe_id;

-- Back to normal before you record anything else.
RESET ALL;
