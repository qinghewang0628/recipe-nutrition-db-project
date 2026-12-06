# Handoff Contracts

Person A to Persons B, C and D. This document fixes the interfaces so that
downstream work does not depend on assumptions about the cleaned data.
Paths in this document are relative to `part_a/` unless a command explicitly starts at the repository root. The CSV directories described below are generated locally.

---

## 0. Data flow at a glance

```
data/raw/*.csv  (5 local course inputs)
   -> etl/clean.py -> data/clean/*.csv (11 tables)
   -> etl/scale.py -> data/scales/{small,medium,large}/
   -> etl/seed.py  -> sql/load_*.sql, data/manifest.json
   -> etl/verify.py -> docs/verification_report.md
```

---

## 1. To Person B (database design and core queries)

### Files available after the full data build

- `data/clean/` — eleven CSV tables with a header row, UTF-8 encoding,
  lowercase booleans and no embedded newlines.
- `docs/data_dictionary.md` — logical types, key roles, nullability, domains
  and source transforms for every column.
- `data/mappings/` — four lookup tables plus the machine-readable column
  dictionary.
- `sql/load_clean.sql` and `sql/load_<tier>.sql` — `psql \copy` loaders.
- `data/scales/` — three tiers for indexed vs unindexed experiments.
- `data/clean/ingredient_stats.csv` — `doc_freq` and `idf` weights.

### Six rules B must observe

1. Reference ingredients only by `canonical_id`. `ingredient_name_raw` is
   audit-only; 58 raw names collapse to 57 canonical ids.
2. Use `ingredient_stats.idf` for rarity-weighted overlap scoring. Common
   ingredients (Salt, Onion, Garlic) have `idf = 1`; Tomato has
   `idf = 3.737794` with `doc_freq = 646`.
3. Use `recipe_allergens.has_*` for allergen exclusion. 9,132 recipes carry
   at least one of the ten classes.
4. Use `recipe_search_document.search_document` for full-text indexing;
   `doc_length` supports BM25 length-normalisation experiments.
5. Do not use `recipe_steps.estimated_time_minutes` as a duration metric.
   Use `prep_time_minutes + cook_time_minutes = total_time_minutes`.
6. Do not treat `is_halal` as corrected. It is retained from the source with
   `is_halal_verifiable = false`; only the proxy is in the audit table.

The integrated [database schema](../../sql_part_b/schema.sql) uses the names in
`etl/seed.py:TABLE_MAP`. From `part_a/`, `python make.py seed` regenerates the loaders.

### Limits on scale tiers

Synthetic expansion supports index-scalability and execution-plan comparison
on the project catalogue. Report relative speed-ups across its three tiers.
These expanded tiers do not provide independent nutrition or ranking-accuracy observations.

---

## 2. To Person C (backend and business logic)

- Use `qty_canonical_value` together with `qty_canonical_unit` for any
  display of quantity. `qty_approx_g` is an approximate cross-dimension
  value for shopping lists, cost roll-ups and outlier detection only.
- Never compute nutrition from quantities. Take all nutrition values from
  `recipe_nutrition.csv`; `calories_per_serving` and `nutrition.calories`
  are consistent for all 9,997 recipes.
- Placeholder quantities (`qty_is_placeholder = true`) have empty numeric
  fields and a code in `qty_placeholder_code`. Render the code, not a zero.
- Dietary flags are computed under explicit conventions documented in
  `docs/cleaning_rules.md` R1. Do not describe them as authoritative
  dietary advice.
- `merged_row_count`, `merged_units`, `quantity_raw` and `is_*_raw` are audit
  columns; expose them only in an audit or detail view.
- `recipe_dietary_audit.csv` is the source for any conflict visualisation.

---

## 3. To Person D (integration and submission)

### Evidence for the report and demo

The original standalone Part A handoff included a report draft and video scripts. The source repository provides [field profiles](data_profile.md), [before/after metrics](profile_metrics.md), [cleaning rules](cleaning_rules.md) and the [verification report](verification_report.md). The integrated application screenshots and API checks are in the [frontend integration record](../../docs/integration/README.md).

Member A’s demonstration covers the source data, important quality defects, the before/after comparison and the reproducible build. Member B’s measurements cover indexes and query performance. The final team report and demonstration video are delivered separately.

### GitHub package

The source archive contains the five raw file fingerprints, the transformation code and SQL loaders. Use the locally authorised CSVs to generate mappings, the clean tables and the scale tiers. Local archives produced by `python make.py pack` can be restored with `python make.py unpack`; both commands run from `part_a/`.

## 4. Reproduction

Start from the **repository root** with the five course inputs in one folder:

```sh
python tools/prepare_data.py "/path/to/course/CSVs"
cd part_a
python make.py seed
python make.py test
```

The first command prepares x1 for the application. The final two regenerate and verify the full data-engineering outputs, including scales and `part_a/data/manifest.json`. For database startup and loading, see the [application README](../../README.md).

## 5. Explicitly out of scope for Person A

`schema.sql`, index definitions, the three core SQL queries, execution plans,
the API layer, the front end, the merged group report and the final video
assembly belong to Persons B, C and D. This package supplies their inputs
and the contracts above, not those artefacts.
