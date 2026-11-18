# Demo runbook - the database segment of the video

Audience: whoever records the video (Person B now, Person D later).
Scope: only the part that proves *the database exists, the data is in it, and the
queries the report quotes actually run*. About five minutes of screen time in six
shots. Parts A and C cover the cleaning pipeline and the API.

Everything below is copy-pasteable and was executed on 2026-11-18 against
`recipe_db` on PostgreSQL 17.12 (Postgres.app); the expected outputs are from
that run.

## 0. Before you hit record

```bash
export PATH="/Applications/Postgres.app/Contents/Versions/latest/bin:$PATH"
cd <repository root>              # the directory that contains sql/ docs/ demo/
```

- Terminal at 14-16 pt, one window, nothing else running. A build or a `python3`
  job in the background moves these millisecond numbers by 2x and makes the
  recording unrepeatable.
- Run `demo/tour.sql` once **before** recording. The first execution after a
  restart pays for reading the heap from disk (q1 7-14 ms instead of ~3 ms);
  the video should show the steady state.
- Say "on this laptop" whenever you quote a millisecond. `docs/scale_experiment.md`
  §3 says why: absolute times move, plans and ratios do not.

## 1. Where the database is

Three true answers; use whichever fits the shot.

| Where | What it shows |
|---|---|
| The Postgres.app window (`/Applications/Postgres.app`) | the server is running, and "Open psql" opens the shell used below |
| `psql -h 127.0.0.1 -l` | the database list; the two that matter are `recipe_db` (the graded build) and `recipe_scale` (experiment scratch). Anything else (`recipe_demo` from shot 2, `recipe_scale_check` from a scale run) is a throwaway copy - safe to `dropdb` |
| `ls ~/Library/Application\ Support/Postgres/var-17/base` | the physical files, one directory per database OID - two seconds of "the data is really on disk", nothing to open |

Connection string, for anyone reproducing this:

```bash
psql "postgresql://localhost:5432/recipe_db"
```

`recipe_db`: 53 MB, 11 tables, 9,997 recipes, 95,912 ingredient lines, 16 index
objects (11 primary keys, 4 query indexes, 1 UNIQUE constraint index).

## 2. Shot list

| # | Shot | Command | On screen | Spoken line | Time |
|---|---|---|---|---:|---:|
| 1 | The server and the database | `psql -h 127.0.0.1 -l` then `psql -h 127.0.0.1 -d recipe_db -c '\dt'` | the database list, then 11 tables | "This is the delivered build: eleven tables - seven per-entity tables and four derived ones the load step fills." | 30 s |
| 2 | *(optional)* Build from nothing | `bash demo/build_fresh_db.sh` | `0.03-0.04 s` schema, `1.8-1.9 s` load, `1.2 s` index, `recipes 9997 / ingredients 95912 / index_objects 16` | "The database is not a magic artifact: schema, then COPY of the cleaned CSVs, then the indexes - three seconds on this laptop." | 40 s |
| 3 | Schema tour | `psql -X -h 127.0.0.1 -d recipe_db -f demo/tour.sql` (sections 1-2) | table sizes, exact counts, then `\d+ recipe_allergens` with its PK, two CHECKs and a deferred FK, then the four secondary indexes | "Constraints live in the database, not in the ETL: this table cannot hold a row whose allergen count disagrees with its booleans." | 60 s |
| 4 | The three queries | same file, section 3 | three result sets and per-statement `Time:` lines | "q1 returns 10 recipes for three ingredients, q2 14 recipes under the filter, q3 20 recipes ranked by text relevance with a highlighted snippet." | 90 s |
| 5 | Index on vs index off | `python3 demo/index_experiment.py` | 6 lines: median + scan node per configuration | "Same SQL, indexes switched off: q3 goes from 15 ms to 290 ms, q2 from 0.4 to 3.9 ms. This is what the report's index table is about." | 60 s |
| 6 | Integrity and refusals | same file, sections 4-5 *(see below)* | `0` mismatched rows, then two `ERROR: ... violates check constraint` lines, then the untouched row | "Two deliberately bad updates are rejected by the schema, and the row is unchanged - the demo cannot corrupt the database." | 40 s |

Total: about 4.5 minutes with shot 2, 3.5 without it.

Shot 6 without re-running the whole tour:

```bash
sed -n '/^-- >>> section 4/,/^-- >>> section 6/p' demo/tour.sql \
  | psql -X -h 127.0.0.1 -d recipe_db
```

Any single section can be re-taken the same way (`section 3` for the queries,
`section 5` for the refusals): the markers are comments, so psql ignores them.

Shot 2 leaves a scratch database behind; clean it up on camera or afterwards:

```bash
dropdb -h 127.0.0.1 recipe_demo
```

## 3. Expected output (copy for the caption or for a re-take)

Section 1 - eleven tables, sizes from `pg_total_relation_size`:

```
 ingredients            | 95,912 | 22 MB
 steps                  | 84,616 | 10032 kB
 recipe_search_document | 9,997  | 6728 kB
 recipes                | 9,997  | 2720 kB
 nutrition              | 9,997  | 1360 kB
 recipe_dietary_audit   | 9,997  | 1056 kB
 recipe_allergens       | 9,997  | 1024 kB
 ingredient_master      | 57     | 48 kB
 cuisines               | 5      | 32 kB
 ingredient_stats       | 57     | 32 kB
 cuisine_category       | 25     | 32 kB
(11 rows)
```

Section 4 - the pipeline accounting; all three must be exactly this:

| Check | Expected |
|---|---|
| `sum(merged_row_count)`, `count(*)` of `ingredients` | `103908`, `95912` |
| recipes whose `ingredient_count` disagrees with their rows | `0` |
| allergen rows whose `allergen_count` disagrees with their booleans | `0` |

Section 5 - the two refusals, verbatim:

```
ERROR:  new row for relation "recipes" violates check constraint "total_time_is_prep_plus_cook"
ERROR:  new row for relation "recipes" violates check constraint "recipes_spice_level_check"
```

Shot 5 - medians of five runs after one warm-up (2026-11-18, idle laptop):

| Query | Index access paths on | All index scans off | Ratio | Plan when off |
|---|---:|---:|---:|---|
| q1 | 2.94 ms | 9.51 ms | 3.2x | `Seq Scan on ingredients` |
| q2 | 0.38 ms | 3.85 ms | 10.1x | `Seq Scan on recipes` |
| q3 | 14.86 ms | 290.36 ms | 19.5x | `Seq Scan on recipe_search_document` |

Read the ratios as "3-5x, 10-12x, about 20x": across three recordings of this
same script on the same laptop the three numbers came out 3.2-4.7x, 10.1-11.6x
and 19.5-22.4x. The plan column is the stable part.

## 4. Why these numbers are not the numbers in the report

They measure different things, and the video must not imply otherwise.

- **Shot 5 removes *every* index access path** (`enable_indexscan`,
  `enable_indexonlyscan`, `enable_bitmapscan` off) inside a transaction that is
  rolled back. Nothing is dropped, so it is safe on `recipe_db` - but it is a
  harsher condition than "the database has no secondary indexes", because the
  primary-key lookups go too. That is why q1 shows 3-5x here.
- **The report measures x1 / x5 / x20 on two real schemas**, one with the five
  secondary indexes and one without them, `EXPLAIN (ANALYZE)` medians of 12 runs
  (`docs/evidence/scale_timings.csv`, discussed in `docs/scale_experiment.md`
  §4-§6). Its x1 row reads 9.52 ms without indexes against 9.19 ms with them.
- **q1 is where the two disagree, on purpose.** Shot 5 takes the index away *and*
  the primary-key scans, which is why it shows 3-5x. The report's x1 comparison
  leaves both schemas free to choose, and at 10k rows the planner often declines
  q1's index: `docs/scale_experiment.md` §4.1 has that recording (1.0x, both plans
  `Hash Join > Seq Scan on ingredients`) next to the same schema measured at
  ~3 ms when the index is taken. **Quote it as "single-digit milliseconds at 10k,
  the plan changes, whether the index is read is up to the planner", not as a
  speed-up.** From x5 up the index is chosen consistently and is worth 1.4-1.5x.

If someone asks "then why keep the index?", the answer is in
`docs/scale_experiment.md` §6 finding 3 and in the comment above the index in
`sql/index.sql`: it is the only way to answer q1 without scanning `ingredients`,
it is picked and pays from x5 up, and it keeps the query's cost proportional to
the matches instead of the table.

Never quote a millisecond from one machine as if it were a property of the
schema. Quote the plan change and the ratio.

## 5. English narration script

> **(1) 0:00-0:30** "Part B is the database. PostgreSQL 17, one database called
> recipe_db, built from Part A's cleaned CSVs. Eleven tables: seven for the
> entities the dataset describes, four derived tables that the load step
> computes so the queries do not have to."
>
> **(2) 0:30-1:10, optional** "To show it is reproducible rather than a dump
> someone handed us: create an empty database, apply the schema, copy the eleven
> CSVs, build the five indexes. Three seconds. Nine thousand nine hundred
> ninety-seven recipes, ninety-five thousand ingredient lines, sixteen index
> objects."
>
> **(3) 1:10-2:10** "The schema is where the rules live. This table has thirteen
> columns, a primary key, two CHECK constraints and a deferred foreign key: it
> cannot hold a row whose allergen count disagrees with its own booleans, and it
> cannot reference a recipe that does not exist. The four secondary indexes are
> the ones the queries need - two for the filtering query, one covering index
> for the reverse ingredient search, one partial index for the vegetarian and
> gluten-free case, one GIN index for full-text search."
>
> **(4) 2:10-3:40** "Three queries, which is the whole query interface of this
> project. The first takes a list of ingredients and returns recipes that use at
> least two of them, ranked by a rarity-weighted score - ten rows. The second
> filters on cuisine, category, total time and nutrition - fourteen rows in
> under a millisecond. The third is full-text search over a composite document,
> twenty rows, ranked, with a highlighted snippet for the UI."
>
> **(5) 3:40-4:40** "Now the experiment behind the index table. Same SQL, same
> data, indexes disabled: the full-text search goes from fifteen milliseconds
> to two hundred and ninety, the filter query from four tenths of a millisecond
> to nearly four. About twenty times and about ten times. The reverse ingredient
> search is the honest exception - at ten thousand recipes the planner often
> declines its index and scans the heap instead, so the query is either three
> milliseconds or nine depending on the plan, because its cost is the
> aggregation, not the scan. From fifty thousand recipes up it is chosen and it
> pays."
>
> **(6) 4:40-5:20** "Two integrity checks: every recipe's ingredient counter
> agrees with its rows, every allergen counter agrees with its booleans, and the
> hundred and three thousand raw CSV lines reconcile with the ninety-five
> thousand merged ingredient rows. And the schema refuses bad data - both of
> these updates are rejected, and the row is untouched."

Chinese delivery: keep the same order and the same three numbers (three seconds
to rebuild, q3 15 -> 290 ms, q1 "depends on the plan: 3 ms or 9 ms at 10k, worth
1.5x from 50k up").

## 6. Failure modes, pre-empted

| Symptom | Cause / fix |
|---|---|
| `psql: command not found` | the `export PATH=...` line in §0 |
| a `:` or `(END)` prompt and nothing else | the pager; press `q`, and always pass `-X`, or `\pset pager off` |
| `FATAL: database "recipe_db" does not exist` | you omitted `-h 127.0.0.1` and hit a different socket; use the full command |
| timings 3-10x worse than §3 | a background job; stop it and re-run - do not re-record against a busy laptop |
| `ERROR: relation "recipes" does not exist` | wrong database (`-d recipe_scale` is the experiment scratch) |
| the tour seems to hang | it is not hanging: `\i sql/queries.sql` prints three full result sets, ~55 ms of work and ~180 lines of text |

**Do not, on camera or off:** `DROP INDEX` / `DROP TABLE` on `recipe_db` (the
report's timings were measured against that schema; recreating the indexes takes
1.1 s, but every published number would need a re-run), and do not try to
demonstrate the x20 tier live - it is a 2 GB rebuild and q3 takes 5.5 s per call.

**Do not show:** the non-distributable dataset files (`dataset/`,
`archive-datasets/` are copyright-excluded from the submission), other people's
home-directory paths in the prompt, or the raw `part_a/data/` CSVs (110 MB of
intermediate files, not part of the argument).

## 7. If Part C's API exists by then

Replace shot 4 with one live API call (search by ingredients), then show the
same `EXPLAIN` in psql to tie the API response to the query. Everything else -
shots 1, 3, 5, 6 - stays as written, because they are about the database, not
about the interface on top of it.


