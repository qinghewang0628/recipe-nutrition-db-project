# Pantry Table · Smart Recipe and Nutrition Retrieval System

A DSC5003 Track 1 database application for finding recipes from ingredients on hand, checking per-serving nutrition, planning meals and combining the missing ingredients into a shopping list. The x1 course dataset contains 9,997 recipes, 57 canonical ingredients and five cuisines.

## Repository layout

| Path | Owner | What is in it |
|---|---|---|
| `part_a/` | A | Cleaning package: `etl/` pipeline, `sql/load_*.sql` COPY loaders, `tests/`, `docs/` (rules, provenance, profiles), `report/` chapter. Everything under `data/` is generated locally and not committed. |
| `sql/` | B | `schema.sql` (11 tables, 125 columns, 10 FKs, 56 CHECKs), `index.sql` (4 secondary indexes, ends with `ANALYZE`), `queries.sql` (q1-q3, runnable as-is). |
| `scale/` | B | `derive_missing_tables.sql`, `load_ingredient_master.sql`, `check_equivalence.sql`, `run_experiment.py` - the x1/x5/x20 benchmark. |
| `demo/` | B | `gui_demo.sql` (the DBeaver tour used in the video), `tour.sql` (same tour for `psql`), `index_experiment.py` (indexes on vs off), `build_fresh_db.sh`. |
| `part_c/` | C | FastAPI service: `app.py`, `search.py`, `business.py`, `response.py`, `inputs.py`, `db.py`, SQL under `sql/`, unit tests, Dockerfile and Compose files. See [API notes](part_c/API.md). |
| `frontend/` | D | Vite + React + TypeScript client: `src/` (four pages), Playwright scenarios in `tests/`, prebuilt bundle in `dist/`. |
| `tools/` | B/D | Generators and helpers: `gen_data_dictionary.py`, `plot_timings.py`, `gen_er_diagram.py`, `build_part_b_report.py` + `check_part_b_report.py`, and `prepare_data.py`, `launch.py`, `check_frontend_api.py`. |
| `docs/` | B/D | The written record: `HANDOFF.md` (what C and D need from B), `schema-design.md` (ER + 3NF), `data_dictionary.md` (physical dictionary), `load_verification.md`, `scale_experiment.md`, `dataset_assessment.md`. |
| `docs/evidence/` | B | Raw psql output and CSVs behind every number quoted in the documents above. |
| `docs/figures/` | B | `er-diagram.png` / `.svg` and `timings.png` / `.svg`, both produced by scripts in `tools/`. |
| `docs/integration/` | D | Cross-layer record: API and browser JSON results, screenshots of the five screens. |
| `docs/demo/` | B/D | The video segment: `runbook.md` (recording plan), `video-script.md` (narration), `video-steps.md` (click-by-click). |
| `report/` | B/D | The report chapters: `PartB-chapter-en.docx` and `PartB-chapter-zh.docx`. |
| `.github/workflows/` | D | CI: builds the frontend and runs the backend unit tests on every push. |
| `dataset/` | — | The five raw course CSVs, kept locally only; the licence is unconfirmed, so Git ignores them. |

## Source code guide

| What to inspect | Files to start with |
|---|---|
| Database design and retrieval | [PostgreSQL schema](sql/schema.sql), [indexes](sql/index.sql), [three reference queries](sql/queries.sql), [ER diagram](docs/figures/er-diagram.png) |
| Data preparation and performance experiments | [Rebuild the course data](tools/prepare_data.py), [cleaning implementation](part_a/etl/clean.py), [generate the three data sizes](part_a/etl/scale.py), [benchmark instructions](docs/scale_experiment.md) |
| Backend | [FastAPI entry point](part_c/app.py), [search handlers](part_c/search.py), [nutrition, cost and shopping rules](part_c/business.py) |
| Four frontend pages | [Recipe search](frontend/src/Search.tsx), [recipe details](frontend/src/Detail.tsx), [meal planner and shopping list](frontend/src/Lists.tsx) |
| Tests and observed results | [Data tests](part_a/tests/), [backend tests](part_c/test_business.py), [HTTP acceptance suite](part_c/verify_http.py), [browser tests](frontend/tests/flow.spec.ts), [integration record and screenshots](docs/integration/README.md) |

## Verify a fresh checkout without the course data

From the repository root, run these standard-library unit tests with Python 3.11 or later. They cover six backend business cases and seven ingredient quantity and unit tests.

```shell
python -m unittest -v part_c.test_business
cd part_a
python -m unittest discover -s tests -p test_units.py -v
cd ..
```

To check that the four pages compile, install Node.js 22 with npm and run the following from the root. The first installation needs access to the npm registry.

```shell
cd frontend
npm ci
npm run build
cd ..
```

The [GitHub Actions workflow](.github/workflows/part-c-local-checks.yml) builds the frontend and runs the six backend tests on pushes and pull requests. Running the full application, data checks and browser scenarios requires the course CSVs described below.

## Run the application

The repository includes the application and its prebuilt frontend. To run it with the original 9,997 recipes, obtain the five CSVs through the team or course channel. The team has not confirmed permission to redistribute them publicly. Keep them in one directory. The expected filenames are `recipes_master.csv`, `recipe_ingredients.csv`, `recipe_steps.csv`, `recipe_nutrition.csv` and `cuisine_metadata.csv`. Use Python 3.11 or later and run the following from the repository root, replacing the quoted path with that directory.

```shell
python tools/prepare_data.py "/path/to/folder/with/the/five/course/CSVs"
```

The helper verifies all five SHA-256 fingerprints before copying the files, creates the ingredient mappings and writes eleven table CSVs to `part_a/data/clean/`. Leave these local inputs and outputs out of Git. See the [data provenance notes](part_a/docs/data_sources_and_license.md).

### Docker Compose

Start Docker with Docker Compose v2 supporting `up --wait`. After preparing the data, run the following from the root. This route uses the included frontend build and the container's Python environment.

```shell
python tools/launch.py up
```

Once the API has started, open [Pantry Table](http://127.0.0.1:8503/ui/) or the [interactive API documentation](http://127.0.0.1:8503/docs). The [health check](http://127.0.0.1:8503/health) should return `{"status":"ok","recipes":9997}`. These loopback URLs refer to the computer running the application. The helper generates local credentials on first start and reuses them on restart. Run `python tools/launch.py stop` to stop the services and retain the database. The first build downloads the PostgreSQL 17 and Python images and installs the [backend dependencies](part_c/requirements.txt). The default host ports are 8503 (web/API) and 55433 (database).

### Native Windows with PostgreSQL 17

The integrated release was exercised on Windows against PostgreSQL 17.12. These PowerShell commands use a dedicated local database and reuse the compiled UI. Adjust the PostgreSQL binary directory to your installation.

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r part_c\requirements.txt
$pgBin = 'C:\Program Files\PostgreSQL\17\bin'
$stateDir = Join-Path $env:LOCALAPPDATA 'dsc5003-pantry-table'
.\part_c\start-db.ps1 -PgBin $pgBin -StateDir $stateDir -Port 55433
.\.venv\Scripts\python -m uvicorn part_c.app:app --host 127.0.0.1 --port 8503 --env-file "$stateDir\api.env"
```

Use a fresh state directory for the first initialization. To restart its stopped database, run `& "$pgBin\pg_ctl.exe" -D "$stateDir\data" -l "$stateDir\postgres.log" -w start -o "-p 55433 -h 127.0.0.1"` and then the Uvicorn command. Both the database and API bind to loopback.

## Demonstrate a complete journey

![Recipe search with filters and database results](docs/integration/screenshots/01-search.png)

1. On **Recipe search**, find and add **Tomato**. Open **Nutrition & dietary filters**, set minimum protein to 20 g and maximum fat to 20 g, then choose **Find recipes**. These ranges are per serving. A combined query applies its constraints before ranking and pagination.
2. Open a result. **On hand** and **Missing** use canonical ingredient IDs. Ingredients and the cost estimate cover the full recipe. The nutrition panel covers one serving. The interface preserves unknown quantities from the source.
3. Add two servings to the **Meal planner**. Change the serving count, leave the field, and observe the new nutrient and cost totals. Stored selections survive a browser refresh. Date and meal labels belong to the device's local plan.
4. Choose **Generate shopping list**. This replaces the current list with the selected meals. **To buy** excludes owned ingredients before quantities and prices are totalled. **All ingredients** includes them. Enter a unit price and leave the field to recalculate. A complete bill appears only when every included line has a quantity and price. **Purchased** checkboxes track shopping progress separately from pantry ownership.
5. To shop for just one recipe, choose **Add to shopping list** on its detail page.

A/B/C's original database and API behavior, D's extensions, and the browser results are documented in the [integration record](docs/integration/README.md). The desktop and mobile screenshots were captured from the running application.

## Code and responsibilities

| Area | Contents |
|---|---|
| `part_a/` | Member A's cleaning, canonicalization, dietary and allergen mappings, data profiles, SQL loaders and tests. See [data provenance](part_a/docs/data_sources_and_license.md). |
| `sql/`, `scale/`, `docs/` | Member B's PostgreSQL schema, indexes, queries, ER diagram, scale experiments and query plans. See [schema design](docs/schema-design.md) and the [handoff](docs/HANDOFF.md). |
| `demo/`, `docs/demo/` | Member B's on-camera tour (`gui_demo.sql`, `tour.sql`, `index_experiment.py`) and D's recording plan plus the two narration documents. |
| `part_c/` | Member C's FastAPI service, business rules, validation, PostgreSQL driver and Compose setup. [Baseline API](part_c/API.md). |
| `frontend/` | Member D's React + TypeScript client, Vite build, shared pantry/meal selections, CSS and browser tests. |
| `report/` | The written chapters in Word: `PartB-chapter-en.docx`, `PartB-chapter-zh.docx`, rebuilt by `tools/build_part_b_report.py`. |
| `tools/`, `docs/integration/` | Data preparation, local launch helpers, cross-layer checks, measured evidence and screenshots. |

For this integrated release, D added optional per-serving `min_protein_g`, `max_protein_g`, `min_fat_g` and `max_fat_g` to both filter search and combined browse. Bounds are inclusive. Negative values or reversed limits return 422. `POST /shopping-list` accepts optional `pantry` (canonical IDs) to exclude owned lines before pricing. Omission preserves Member C's original full-list behavior. The same FastAPI service serves the compiled UI at `/ui/`.

## Database: create, load, query, measure

Member B's schema, indexes and queries are standalone: nothing in this section
needs the API or the frontend.

### Create and load

```bash
createdb -h 127.0.0.1 recipe_db
psql -h 127.0.0.1 -d recipe_db -v ON_ERROR_STOP=1 -f sql/schema.sql

cd part_a                                   # the \copy paths are relative to CWD
psql -h 127.0.0.1 -d recipe_db -v ON_ERROR_STOP=1 -f sql/load_clean.sql
cd ..

psql -h 127.0.0.1 -d recipe_db -v ON_ERROR_STOP=1 -f sql/index.sql   # after the load
```

`part_a/sql/load_*.sql` copies `recipes` before `cuisines`, so every foreign key
in `sql/schema.sql` is declared `DEFERRABLE INITIALLY DEFERRED`; the loader wraps
its `\copy` calls in one transaction and the constraints are checked at `COMMIT`.
`sql/index.sql` runs last because the composite index is cheaper to build in bulk
and because its closing `ANALYZE` is what gives the planner statistics - without
it q2 does not switch to the narrow partial index.

### The three core queries

`sql/queries.sql` holds q1 (reverse ingredient search), q2 (multi-condition
filter) and q3 (full-text search). Each one is a standalone statement whose
parameters are literals inside the statement (a one-row `WITH input` block for
q1/q3, a one-row FROM subquery for q2), so it runs as-is:

```bash
psql -h 127.0.0.1 -d recipe_db -f sql/queries.sql          # all three, in order
```

`docs/evidence/query_results.txt` is the recorded output of exactly that command
on the x1 tier: 10 / 14 / 20 rows, i.e. the `LIMIT` is filled by real data rather
than the statements merely parsing. Load verification, integrity checks,
constraint tests and the before/after index timings are in
`docs/load_verification.md`, with the raw psql output in `docs/evidence/`.

### Scale experiment (x1 / x5 / x20)

Part A ships three tiers (9,997 / 49,985 / 199,940 recipes) but only the x1 tier
carries all 11 tables. `scale/derive_missing_tables.sql` rebuilds the four
missing ones from the seven that every tier does ship, applying Part A's own
rules, so the queries under test stay the shipped ones;
`scale/check_equivalence.sql` proves the rebuild is exact on the one tier where
both versions exist (0 differing rows on all four tables).

```bash
createdb -h 127.0.0.1 recipe_scale
python3 scale/run_experiment.py --reps 6        # t_{small,medium,large} + _noidx
```

The script measures both configurations of every tier warm - one configuration
at a time, then a second pass in the opposite order, six runs each, so 12 runs
per query per configuration - and writes `docs/evidence/scale_build.csv`,
`scale_timings.csv` and `scale_plans.txt`. `--protocol alternating` keeps the
older block-by-block schedule for comparison; §3 of `docs/scale_experiment.md`
explains why it is no longer the default. Use a scratch database: the script
drops and recreates the `t_*` schemas.

In one line: q3's GIN index is worth 22x at every tier - without it a search
takes 5.3 s at x20; q2's b-trees hold 3.6x / 2.8x / 2.1x; q1's index is a coin
flip at x1 (the planner often declines it) and 1.4x from x5 up, because q1
spends its time aggregating ingredient postings (79k of them at x20) rather than
reading the heap - the finding that feeds Part C's API design.

### Figures and the data dictionary

Both figures are generated from the same files the text quotes, so neither can
drift from the numbers:

| File | What it shows | Produced by |
|---|---|---|
| `docs/figures/er-diagram.png` / `.svg` | all 11 tables and 10 relationships, laid out from the Mermaid source in `docs/schema-design.md` §2 at print size | `python3 tools/gen_er_diagram.py` |
| `docs/figures/timings.png` / `.svg` | q1-q3 median time with and without the four secondary indexes, at x1 / x5 / x20 | `python3 tools/plot_timings.py` |

`docs/data_dictionary.md` is the *physical* dictionary - 11 tables, 125 columns,
10 foreign keys, 56 CHECK constraints, 4 query indexes plus the UNIQUE
constraint index - generated from `pg_catalog` by
`python3 tools/gen_data_dictionary.py` (it exits non-zero when a column has no
description, so it cannot silently fall behind `schema.sql`). The *logical*
dictionary, with the domain and provenance of every source column, stays in
`part_a/docs/data_dictionary.md`.

### Contracts inherited from Part A

Part A fixes the column names and six usage rules (`part_a/docs/handoff.md`).
In particular:

- join ingredients on `canonical_id`, never on the raw name (57 canonical ids);
- use `ingredient_stats.idf` for rarity-weighted overlap, not a hand-rolled weight;
- use `recipe_allergens.has_*` for allergen exclusion;
- use `recipe_search_document.search_document` for full-text search;
- `steps.estimated_time_minutes` is not a duration metric;
- `is_halal` is not corrected - see `recipe_dietary_audit.halal_proxy`.

### The recorded demo

`demo/gui_demo.sql` is the DBeaver tour used in the video segment: the schema,
the three queries, the index experiment and two deliberately rejected updates.
`docs/demo/runbook.md` is the recording plan, `video-script.md` the narration and
`video-steps.md` the click-by-click version. `demo/tour.sql` runs the same tour
from `psql`; `demo/build_fresh_db.sh` rebuilds the database from the cleaned CSVs
in about three seconds.

## Develop and verify

For frontend development, start the backend on port 8503. After installing the frontend dependencies above, run:

```shell
cd frontend
npm run dev
```

Open [the Vite development page](http://127.0.0.1:5173/ui/). The development server proxies `/api` to port 8503. Use `npm run build` to regenerate the production bundle for FastAPI. The pantry image is bundled locally. [Third-party notices for the browser bundle](frontend/public/THIRD-PARTY-NOTICES.txt).

With the integrated service running, `npm test` in `frontend/` executes three Playwright scenarios. Windows uses installed Microsoft Edge. On Linux, run `npx playwright install --with-deps chromium` first. Set `APP_URL` to override the default production UI address. A rerun updates the screenshots and HTTP summaries under `docs/integration/`. The [API verification record](docs/integration/api-verification.md) gives the commands for testing SQL result parity, pricing and request validation. The [performance experiment guide](docs/scale_experiment.md) explains how to generate the extra data tiers and reproduce the measurements separately.

## Status

| Part | Scope | State |
|---|---|---|
| A | Cleaning, profiling, canonicalization, scale tiers | Delivered (`part_a/`) |
| B | Schema, indexes, core queries, ER diagram, x1/x5/x20 experiment | Delivered (`sql/`, `scale/`, `docs/`, `report/`) |
| C | FastAPI service, validation, business rules, Compose setup | Delivered (`part_c/`) |
| D | React client, integration record, recorded demonstration | Delivered (`frontend/`, `docs/integration/`, `docs/demo/`) |

Nothing in the repository is generated at clone time except the cleaned CSVs
(`tools/prepare_data.py`), the two figures (`tools/gen_er_diagram.py`,
`tools/plot_timings.py`), the physical dictionary
(`tools/gen_data_dictionary.py`) and the Word chapters
(`tools/build_part_b_report.py`). All of those outputs except the CSVs, which
carry the course licence, are committed, so a reader can check the code and the
numbers without running anything.
