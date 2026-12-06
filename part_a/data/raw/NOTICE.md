# Course data inputs

This directory provides [SHA-256 fingerprints](MANIFEST.sha256) for the five course CSVs. The course bundle includes no licence, author or source statement. See the [data provenance review](../../docs/data_sources_and_license.md).

## Local reproduction

Obtain the following files through the team or course channel and keep them together in a local folder:

```text
cuisine_metadata.csv
recipes_master.csv
recipe_ingredients.csv
recipe_nutrition.csv
recipe_steps.csv
```

From the **top-level repository directory** run:

```sh
python tools/prepare_data.py "/path/to/course/CSVs"
```

The helper compares all five files against this directory's manifest before copying them to `part_a/data/raw/`. It then recreates the mappings and eleven x1 tables used by the application. For the complete pipeline with scale tiers and tests, see the [data-engineering README](../../README.md).

The module also registers the expected hashes in `part_a/etl/config.py`. A full rebuild writes the checksums to `MANIFEST.sha256` and the verification step compares the raw files with the registered values. Raw CSVs, generated datasets and database dumps are kept outside the public source archive.
