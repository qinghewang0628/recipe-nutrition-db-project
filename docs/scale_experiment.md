# Scale Experiment (Part B)

Do the four indexes still earn their place when the data grows? The 10k tier
answers q1-q3 in 9 ms, 0.3 ms and 13 ms, which is too fast to separate signal
from laptop noise. This document records the same three queries, unchanged, on
Part A's x1, x5 and x20 tiers (9,997 / 49,985 / 199,940 recipes), with and
without `sql_part_b/index.sql`.

Raw numbers: `docs/evidence/scale_build.csv`, `scale_timings.csv`,
`scale_plans.txt`, `derivation_equivalence.txt`.

---

## 1. The tiers only ship 7 of the 11 tables

Part A publishes, per tier: `recipes`, `ingredients`, `steps`, `nutrition`,
`cuisines`, `recipe_allergens`, `ingredient_stats`. It does **not** publish
`ingredient_master`, `cuisine_category`, `recipe_dietary_audit` or
`recipe_search_document` - all four exist only in the x1 delivery.

That blocks the experiment: q2 filters on `is_vegetarian AND is_gluten_free`
(columns of `recipes`, fine) but q3 needs `recipe_search_document.search_document`
and q1 the 57-row `ingredient_master` dimension. The two ways out were:

1. rewrite q1-q3 for the tiers - rejected: the experiment must time the SQL that
   ships, not a variant of it;
2. rebuild the four missing tables from the seven that do ship - chosen.

`scale_part_b/derive_missing_tables.sql` does the rebuild with Part A's own rules
(`etl/clean.py` lines 180-330), not with rules invented here: the same ten-name
ingredient dictionary, the same dietary re-computation, the same
document-ordering (`COLLATE "C"`, because Python's `sorted()` compares code
points while the database default collation ignores spaces), and
`doc_freq`/`idf` recomputed from each tier's own numbers so rarity weights stay
correct at scale.

**The rebuild is exact.** At x1 both versions exist, so
`scale_part_b/check_equivalence.sql` diffs them with `EXCEPT ALL` in both directions:

```
       table_name       | rows_part_a | rows_derived | only_part_a | only_derived
------------------------+-------------+--------------+-------------+--------------
 cuisine_category       |          25 |           25 |           0 |            0
 ingredient_stats       |          57 |           57 |           0 |            0
 recipe_dietary_audit   |        9997 |         9997 |           0 |            0
 recipe_search_document |        9997 |         9997 |           0 |            0
```

So `sql_part_b/schema.sql`, `sql_part_b/index.sql` and `sql_part_b/queries.sql` run on the tiers
byte-for-byte as delivered, with the same parameter literals.

## 2. Building a tier

```bash
createdb -h 127.0.0.1 recipe_scale
python3 scale_part_b/run_experiment.py --reps 6                    # all three tiers, 12 runs
python3 scale_part_b/run_experiment.py --tiers large --reps 6      # one tier
python3 scale_part_b/run_experiment.py --protocol alternating      # the older protocol, §3
```

Per tier the script creates `t_<tier>` (schema -> `load_ingredient_master.sql` ->
`part_a/sql/load_<tier>.sql` -> `derive_missing_tables.sql` -> `index.sql`) and
`t_<tier>_noidx` (the same, minus the index file, with the same `ANALYZE` calls
so the two plans come from identical statistics).

| Tier | recipes | ingredients | steps | search docs | `t_*` size | `t_*_noidx` size | load | derive | index |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| x1 | 9,997 | 95,912 | 84,616 | 9,997 | 57.7 MB | 46.4 MB | 1.6 s | 0.4 s | 1.2 s |
| x5 | 49,985 | 472,756 | 423,080 | 49,985 | 292.6 MB | 238.5 MB | 9.8 s | 2.5 s | 4.4 s |
| x20 | 199,940 | 1,890,743 | 1,692,320 | 199,940 | 1,137 MB | 929 MB | 35.4 s | 14.3 s | 11.1 s |

Both phases are linear in the input (x20 is 23x the x1 load time for 20x the
rows; the derivation 32x) and cheap enough that rebuilding the four tables costs
a fraction of the load. The index build is the cheapest part: 11.1 s for four
indexes over 1.9 M ingredient rows.

The post-derivation checks print `unmapped_ingredient_rows=0` on every tier (no
`canonical_id` outside the 57-row master) and `flag_mismatches` of 0 / 720 /
2,849 - see finding 5 in section 6 for why the last two are non-zero.

## 3. Measurement protocol

Two traps, both of which produce a flattering and wrong answer:

- **Don't drop the indexes between the two runs.** The two configurations are
  separate schemas (`t_<tier>` and `t_<tier>_noidx`), built back to back with the
  same `ANALYZE` calls, so no measurement is ever taken on a server that has just
  had its indexes dropped.
- **Don't trust single runs.** Six measured runs per configuration per pass, two
  passes, the second in the opposite order (indexed then noindex, then noindex
  then indexed), so every series is measured both first and second: 12 runs per
  query per configuration. Median and minimum are both reported; the minimum is
  the more stable statistic here because interference only ever makes a run
  slower.

The order matters, and this is the one methodological correction in this
document. Measuring one configuration at a time is right for a CPU that drifts
(thermal throttling, a background job), but at x1 the two schemas are 57.7 MB and
46.4 MB against Postgres.app's default `shared_buffers = 128 MB`: interleaving
them block by block evicts both `ingredients` heaps between runs, so both
configurations pay for the read and q1 - the query whose saving is a few
milliseconds - loses its signal entirely (17.4 against 17.3 ms in the first
recording of this experiment). `scale_part_b/run_experiment.py` therefore defaults to
`--protocol warm` (one configuration at a time, order swapped) and keeps the old
`--protocol alternating` for comparison; §4.1 reports both sets of numbers.

Absolute milliseconds on this machine still move by up to 2x between two runs of
the same script (five-minute runs, no CPU pinning, Postgres.app defaults). The
plans and the indexed/no-index ratios reproduce; the third digit of a
millisecond does not. Compare ratios, not absolute times.

## 4. Results

Medians of 12 runs, `EXPLAIN (ANALYZE, BUFFERS)` execution time, warm cache.
"speed-up" is the no-index median divided by the indexed median (minimum-based
speed-up in brackets, where it differs materially).

| Query | Tier | Rows returned | No indexes | All 4 indexes | Speed-up |
|---|---|---:|---:|---:|---:|
| q1 reverse ingredient search | x1 | 10 | 9.52 ms | 9.19 ms | 1.0x |
| | x5 | 10 | 49.28 ms | 33.90 ms | 1.5x (2.9x by minimum) |
| | x20 | 10 | 360.54 ms | 261.64 ms | **1.4x** |
| q2 multi-condition filter | x1 | 14 | 0.97 ms | 0.27 ms | 3.6x |
| | x5 | 20 | 4.36 ms | 1.58 ms | 2.8x |
| | x20 | 20 | 7.80 ms | 3.72 ms | 2.1x |
| q3 full-text search | x1 | 20 | 284.86 ms | 12.93 ms | **22.0x** |
| | x5 | 20 | 1,325.80 ms | 59.93 ms | **22.1x** |
| | x20 | 20 | 5,332.72 ms | 234.58 ms | **22.7x** |

Spread, for the cells where it matters: at x1 every series is within 10% of its
median (q1 indexed 9.08-9.89 ms, unindexed 9.42-10.10 ms). At x5 q1's indexed
series is bimodal - 16.5-60.2 ms, the two plans §4.1 describes - and it is
the only cell whose spread moves its own ratio (the table quotes the conservative
1.5x median; the minimum-based 2.9x is what the index does on the runs where the
planner takes it). Everywhere else max/min is 1.05-1.5, mostly under 1.25, so no
conclusion in §6 rests on a cell with a wide spread except where it says so.

### 4.1 q1 at 10k rows: a plan the planner declines, and why the ratio is unstable

q1 is the only query whose indexed plan is not a foregone conclusion, and the
only one whose measurement changed when the protocol changed. There are two
recordings: the alternating one is in the git history of
`docs/evidence/scale_timings.csv`, the warm one is the committed file. Side by
side (medians, ms):

| q1 | alternating protocol | warm protocol | plan in the indexed schema |
|---|---|---|---|
| x1 indexed | 17.41 | 9.19 | `Hash Join > Seq Scan on ingredients` |
| x1 unindexed | 17.30 | 9.52 | `Hash Join > Seq Scan on ingredients` |
| x5 indexed | 54.72 | 33.90 | `Nested Loop > Index Only Scan using idx_ingredients_canonical` |
| x5 unindexed | 78.01 | 49.28 | `Hash Join > Seq Scan on ingredients` |
| x20 indexed | 269.76 | 261.64 | `Nested Loop > Index Only Scan using idx_ingredients_canonical` |
| x20 unindexed | 361.17 | 360.54 | `Hash Join > Seq Scan on ingredients` |

Two separate effects, and only one of them is about the index.

1. **The absolute times at x1 are a buffer-pool artefact of the alternating
   protocol.** Interleaved, both configurations read 15 MB from disk on every
   run and both land on ~17 ms; sequential and warm, the same two queries are
   9.2 and 9.5 ms. At x20 the heap no longer fits either way and the two
   protocols agree to within 3% (269.8 vs 261.6 indexed, 361.2 vs 360.5
   unindexed). At x5 they do not (54.7 vs 33.9, 78.0 vs 49.3): that is the tier
   where the machine's own drift and q1's two plans are both visible, and it is
   why the results table quotes x5's 1.5x median rather than its 2.9x minimum.

2. **Even when warm, the planner usually declines q1's index at x1.** The
   indexed plan recorded at x1 is `Hash Join > Seq Scan on ingredients`: three
   probes into the covering index would return 4,014 postings, and each posting
   still needs a primary-key lookup into `recipes`, so the planner prices the
   index path above one sequential scan of a 15 MB heap plus one hash join. The
   index is not slower there - it is simply not used. From x5 up it is chosen
   consistently (`Index Only Scan`, visible in `docs/evidence/scale_plans.txt`)
   and the ratio settles at 1.4-1.5x.

The bit that makes q1's x1 row untrustworthy as a *point* estimate: the two plans
are close enough in cost that the choice flips between runs of the *same* build.
In this recording the planner took the hash join (9.19 ms); twenty minutes later,
after autovacuum had refreshed the table's row estimates, the same schema produced
`Index Only Scan` and 2.9-3.2 ms - a 3x difference with no change to the data,
the indexes or the SQL, and the number `docs/load_verification.md` §6 records as a
discarded earlier measurement (2.6 vs 8.9 ms). Both outcomes are real. Quote q1 as
"1.0x when the planner declines the index, ~3x when it takes it, 1.4-1.5x from x5
up", never as a single ratio.

What is stable across every recording: q3's 22x, q2's 2-4x, the plan changes, and
q1's *absolute* saving once the index is chosen (15 ms at x5, 99 ms at x20).

![Median query time with and without the four secondary indexes at x1, x5 and x20](figures/timings.png)

*`docs/figures/timings.png` (and `.svg`), rendered from `docs/evidence/scale_timings.csv`
by `tools/plot_timings.py`. q1 shows no gain at x1 because the planner declines its
index there (§4.1) and becomes a 1.4-1.5x win from x5 up, where it removes a 73-293 MB
sequential scan. q3 is where the GIN index pays for itself: 285 ms -> 13 ms at x1,
5,333 ms -> 235 ms at x20.*

Plan shapes (`docs/evidence/scale_plans.txt`) are identical at x1 and x5, except
for q1, which is the only query whose plan differs between the two
configurations - and only from x5 up. At x20 the planner adds parallelism to q2:

| Query | No indexes | All 4 indexes |
|---|---|---|
| q1 | `Hash Join > Seq Scan on ingredients` (95,912 -> 1,890,743 rows) | at x1 the same plan; from x5 up `Nested Loop > Index Only Scan using idx_ingredients_canonical` (19,812 -> 79,063 postings) |
| q2 | `Seq Scan on recipes` (predicates applied as a filter) | `Bitmap Index Scan on idx_recipes_veg_gf_time` |
| q3 | `Seq Scan on recipe_search_document` with one `to_tsvector` per row | `Bitmap Index Scan on idx_search_document_fts` |
| (at x20 only) | | the planner switches to `Gather Merge` over 8 workers for q2 |

## 5. Where the time goes as the data grows

| Tier | `ingredients` heap | postings for the 3 wanted ingredients | recipes with >=2 matches (q1's `HAVING`) | q1 indexed | access path | us per posting |
|---|---:|---:|---:|---:|---|---:|
| x1 | 15 MB | 4,014 | 426 | 9.2 ms | `Hash Join` over the heap (§4.1) | - |
| x5 | 73 MB | 19,812 | 2,079 | 33.9 ms | `Index Only Scan` + PK lookups | 1.7 |
| x20 | 293 MB | 79,063 | 8,305 | 261.6 ms | `Index Only Scan` + PK lookups | 3.3 |

Where the planner actually uses the index (x5 and x20) the time grows faster than
the postings - 4.0x more postings, 7.7x the time, 1.7 to 3.3 us per posting -
because every posting still needs a primary-key lookup into `recipes`, and at x20
those 79,063 lookups no longer fit in cache. That is the whole story of q1: its
cost is set by how many ingredient rows the wanted names match, plus one lookup
per match, and `LIMIT 10` cannot prune anything because the weighted score of
every candidate has to be computed before the top ten are known.

The other two queries are bounded by the `LIMIT`, not by the table:

| Tier | q2 indexed | q3 indexed | q3 no index |
|---|---:|---:|---:|
| x1 | 0.27 ms | 12.9 ms | 285 ms |
| x5 | 1.58 ms | 59.9 ms | 1,326 ms |
| x20 | 3.72 ms | 234.6 ms | 5,333 ms |

q2 grows 14x while the table grows 20x (it reads 20 rows through the index and
stops, so what grows is the bitmap over a bigger table, not the result), and q3
grows 18x indexed and unindexed alike. The GIN index does not change q3's growth
rate, it changes the constant by 22x: one `to_tsvector` per row is replaced by one
bitmap over the matching documents. That difference is what makes full-text search
usable at all beyond the 10k tier.

## 6. Findings

1. **q3's GIN index is the one index that would be unacceptable to ship without:**
   5.3 s per search at x20 versus 235 ms, and 285 ms versus 13 ms at x1. Its ratio
   is stable at 22x across all three tiers, which is the signature of an index that
   removes per-row work (one `to_tsvector` per row) rather than a scan.
2. **q2's two b-tree indexes hold a stable 2.1-3.6x.** The ratio shrinks with
   scale while the absolute saving grows (0.7 ms -> 4.1 ms). The partial index's
   predicate covers 1,746 of the 9,997 recipes at x1 (17.5%), and the `<= 90
   minutes` bound narrows that to 496 index entries, of which 14 survive the
   remaining predicates - so the planner bitmap-scans a sixth of `recipes` and
   filters on the heap, instead of reading every row as it does without the
   index. Both indexes stay, and the x20 plan (`Gather Merge` over 8 workers)
   shows the planner using them in parallel.
3. **q1's index is a plan the planner declines at 10k rows and takes from 50k up.**
   At x1 the recorded plan for the indexed schema is `Hash Join > Seq Scan on
   ingredients`: three covering-index probes (4,014 postings) plus one primary-key
   lookup per posting do not beat one sequential scan of a 15 MB heap, so the
   index sits unused and the ratio is 1.0x. It is not slower there - it is not
   read. Re-running `ANALYZE` on an identical build flips that choice, and when it
   flips the same query runs in 2.9-3.2 ms instead of 9.2 (§4.1), which is why this
   document quotes a range and not a number. From x5 up the index is chosen
   consistently and is worth 1.4-1.5x, i.e. 15 ms per call at x5 and 99 ms at x20.
   It stays for three reasons: it is the only access path that avoids scanning
   `ingredients`, it pays from x5 up, and it costs one index build at load time.
   But it is not what makes q1 slow, and it never will be, because q1 also has to
   aggregate the postings it finds. If q1 has to get faster, the fix is upstream
   of the index:
   - anchor the search on the rarest wanted ingredient (`ingredient_stats` has
     `doc_freq` for exactly this decision): at x20 Cardamom matches 14,088 rows
     against the triple's 79,063, so 5.6x fewer postings are visited and the
     other two names become verification probes; only 4,963 of the 8,305
     qualifying recipes (60%) contain Cardamom, so this also drops 40% of the
     current matches;
   - this changes semantics (results would require the anchor), so it is a
     product decision for Part C's API, not a change we can make unilaterally;
   - the alternative, a precomputed pair-co-occurrence table, trades a 5x
     reduction in scanned rows for several GB of storage at x20 - not worth it
     for a 270 ms query.
4. **The derivation step is cheap enough to keep.** 14.3 s to rebuild all four
   tables at x20, against 35.4 s to load the tier. If the project ever needed
   the tiers in production, the four tables would be materialised once and
   refreshed with the load, not derived per query.
5. **Part A's scale tiers have a small internal inconsistency, and the audit
   table catches it.** The x5/x20 expansion drops one non-core ingredient in 15%
   of the copies but copies the dietary flags unchanged
   (`part_a/docs/scale_datasets.md`, section 2). Where that dropped line was the
   only non-vegetarian or gluten ingredient, the copied flag no longer matches
   the ingredient list: 720 rows at x5 (1.44%), 2,849 at x20 (1.42%), 0 at x1.
   The derived `recipe_dietary_audit` recomputes the flags from the ingredients,
   so the disagreement shows up as `flag_mismatches` rather than silently. q2
   filters on `recipes.is_vegetarian` as delivered, so on those tiers up to 1.4%
   of the candidate set can be filtered on a stale flag; on the x1 build, which
   is the graded one, the count is 0 and q2's results are exact.

## 7. Reproducing this

```bash
# 1. scratch database (never reuse recipe_db: the script drops t_* schemas)
createdb -h 127.0.0.1 recipe_scale

# 2. build both configurations of all three tiers and measure
python3 scale_part_b/run_experiment.py --reps 6        # ~6 min on a laptop, 12 runs/cell
#    -> docs/evidence/scale_build.csv, scale_timings.csv, scale_plans.txt
#    a partial run (--tiers large) replaces only the tiers it measures
#    add --protocol alternating to reproduce section 4.1's other column

# 3. prove the derived tables match Part A's on the tier where both exist
psql -h 127.0.0.1 -d recipe_scale -c 'DROP SCHEMA IF EXISTS t_base CASCADE; CREATE SCHEMA t_base;'
PGOPTIONS=--search_path=t_base psql -h 127.0.0.1 -d recipe_scale -f sql_part_b/schema.sql
(cd part_a && PGOPTIONS=--search_path=t_base psql -h 127.0.0.1 -d recipe_scale -f sql/load_clean.sql)
psql -h 127.0.0.1 -d recipe_scale -f scale_part_b/check_equivalence.sql
#    -> 0 rows differing in either direction for all four tables

# 4. free the space again: x5/x20 are 2.6 GB of the 2.7 GB, x1 is 150 MB and is
#    what step 3 needs, so it is the part worth keeping
psql -h 127.0.0.1 -d recipe_scale -c 'DROP SCHEMA t_medium, t_medium_noidx,
    t_large, t_large_noidx CASCADE;'
```

Every schema is recreated from scratch by the step that needs it, so nothing has
to be kept for a re-run. `dropdb -h 127.0.0.1 recipe_scale` is the shorter
version once the CSVs are in `docs/evidence/`. The tiers themselves stay out of
git: `part_a` commits the large CSVs as `.csv.gz` and the loader reads them
through `part_a/data/scales/`.

## 8. Caveats

- The **x1 tier is the graded build**; every integrity statement in
  `docs/load_verification.md` is about `recipe_db`. The tiers exist to measure
  indexes, and the four derived tables on x5/x20 are Part B's reconstruction of
  Part A's rules, verified to be exact only at x1 (section 1).
- x5/x20 are synthetic copies with perturbed quantities (Part A's expansion,
  `part_a/docs/scale_datasets.md` §2), so they test volume, not new
  distributions. Two of the perturbations are visible here: the ingredient drop
  of finding 5, and the fact that ingredient lines differ between copies of the
  same recipe, which shifts `doc_freq` slightly on every tier.
- Single-user measurements: one psql session, no concurrency, no
  `shared_buffers` tuning, no `pg_prewarm`. An API serving several users would
  need the same numbers under load, which this experiment does not establish.
- The derivations in `scale_part_b/derive_missing_tables.sql` were written from Part A's
  `etl/clean.py`; they are a dependency on Part A's internals, and the
  `EXCEPT ALL` check is what keeps that dependency honest. Re-run it if Part A
  ever changes its cleaning rules.
