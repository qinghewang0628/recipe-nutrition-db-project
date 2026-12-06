# Data engineering for Pantry Table

Member A's module prepares the recipe catalogue for the DSC5003 Track 1 database application. The repository contains the ETL source, SQL loaders, tests, checksum manifest and measured quality reports. The five original course CSVs and the generated catalogue files are obtained or rebuilt locally. The [application README](../README.md) covers setup of the complete system.

## Prepare the catalogue

Use Python 3.11 or newer for the integrated project. The ETL uses the Python standard library. From the **repository root**, point the data helper at the directory containing the five original CSVs:

```sh
python tools/prepare_data.py "/path/to/course/CSVs"
```

The helper verifies the five committed SHA-256 values, copies the original files to `part_a/data/raw/`, generates the ingredient mappings and prepares the eleven x1 tables in `part_a/data/clean/`. The [raw data notice](data/raw/NOTICE.md) lists the filenames and the [provenance review](docs/data_sources_and_license.md) records the available source information.

## Rebuild all tiers and run the data tests

To reproduce the profiling and scalability work as well, start from the repository root **after preparing the catalogue**:

```sh
cd part_a
python make.py seed
python make.py test
```

`seed` builds lookup tables and the column dictionary, profiles the input, cleans it, profiles the result, generates the 1×/5×/20× scale tiers, writes psql loaders and a manifest, then checks the outputs. It uses a fixed seed (`20261116`). `test` runs the unit tests and the pipeline verification, including reproducibility checks. The following commands are also available **from this directory**:

| Command | Output |
|---|---|
| `python make.py demo` | Print the before/after metrics from the generated profiles. |
| `python make.py scale` | Regenerate the scale tiers from the clean tables. |
| `python make.py pack` / `python make.py unpack` | Compress or restore large generated scale CSVs locally. |
| `python make.py help` | List additional targets. |

## Module layout

| Location within `part_a/` | Purpose |
|---|---|
| `etl/`, `make.py`, `Makefile`, `make.bat` | Cleaning rules, canonical ingredient mapping, quantity parsing, profiles, scale generation and build entry points |
| `tests/` | Unit and pipeline tests |
| `sql/` | PostgreSQL loaders for x1 and the three scale tiers |
| `data/raw/MANIFEST.sha256` | Recorded fingerprints for the five course inputs |
| `data/mappings/`, `data/clean/`, `data/scales/`, `data/profile/`, `data/manifest.json` | Outputs generated locally by the corresponding commands |
| [Data profile](docs/data_profile.md), [profile metrics](docs/profile_metrics.md), [column dictionary](docs/data_dictionary.md) | Field quality, before/after measurements and definitions |
| [Cleaning rules](docs/cleaning_rules.md), [scale datasets](docs/scale_datasets.md), [verification report](docs/verification_report.md) | Cleaning decisions, experimental tiers and recorded checks |
| [Handoff contracts](docs/handoff.md), [project context](docs/project_context.md) | Interfaces for the database and API, and background on weighted overlap |

The downstream SQL joins ingredients by `canonical_id`, weights matches by `ingredient_stats.idf`, tests allergens via the individual `has_*` flags, and searches `recipe_search_document.search_document`. The source halal value is retained with `is_halal_verifiable = false`. The scale tiers support index and query-plan experiments.

The written report and demonstration video are separate course deliverables. The application source, tests and supporting evidence are in this repository.
