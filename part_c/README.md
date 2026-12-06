# Recipe API

The FastAPI service exposes recipe search, recipe details, shopping lists and meal plans. The PostgreSQL database contains the eleven tables defined by Member B and populated by Member A's cleaning pipeline. The running API connects as `recipe_reader` with table-level `SELECT` grants and read-only transactions. The initialization account creates the schema, loads data and builds indexes. [API contract](API.md) · [SQL role grants](container/reader.sql)

## Run the course application

From the repository root, use Python 3.11 or later, a running Docker Linux engine with Compose v2 supporting `up --wait`, and an authorized copy of the five source CSVs. The preparation step verifies the input checksums and generates the synonym mapping and eleven cleaned CSVs. The launcher creates local credentials for the database and reuses them on subsequent starts.

```sh
python tools/prepare_data.py "/path/to/folder/with/the/five/course/CSVs"
python tools/launch.py up
```

Open [Pantry Table](http://127.0.0.1:8503/ui/) for the interface and [interactive API documentation](http://127.0.0.1:8503/docs) for request and response examples. On the course dataset, the [health endpoint](http://127.0.0.1:8503/health) returns `{"status":"ok","recipes":9997}`. Run `python tools/launch.py stop` to stop services and retain the database. The project README also describes startup with a native PostgreSQL 17 installation on Windows. [Project README](../README.md)

## Reproduce the checks

The [GitHub Actions workflow](../.github/workflows/part-c-local-checks.yml) builds the frontend with Node.js 22 and runs the six business-logic tests with Python 3.11. These checks run on pushes, pull requests and manual dispatch. The backend checks also run locally from the repository root with the Python standard library.

```sh
python -m unittest -v part_c.test_business
```

For the database-backed acceptance run, first complete the data preparation step above and start the Docker engine. This command provisions a fresh Compose project and volume on dynamically assigned loopback ports, checks the health response, runs the unit and HTTP suites, and compares search results with Member B's SQL. It writes OpenAPI, HTTP/SQL verification and timing evidence to the selected output directory, then removes its temporary services and volume.

```sh
python part_c/ci.py --out integration-rerun/container-ci
```

The full acceptance run requires the course data and is run locally. The archived integration record identifies the data, requests and results for the browser-facing checks. [Acceptance runner](ci.py) · [Frontend and API integration record](../docs/integration/api-verification.md)

## Extend the service

| Change | Relevant source |
|---|---|
| Application setup, recipe details, shopping list or meal-plan routes | [Application entry point](app.py) |
| Ingredient search, combined filters or full-text search | [Search routes](search.py) and [parameterized SQL](sql/) |
| Request validation or response fields | [Input models](inputs.py) and [response models](response.py) |
| Read-only database access | [Connection management](db.py) |
| Serving sizes, costs or nutrition calculations | [Business logic](business.py) and [unit tests](test_business.py) |
| End-to-end SQL/HTTP comparison | [HTTP verification suite](verify_http.py) |

For a new shared filter, update `FilterCriteria` and the bound parameters in [the shared SQL filter](sql/filter_source.sql). Add a regression check for both the filter endpoint and the combined search. When adding a backend module, include it in the container build and verify the published OpenAPI contract. [Dockerfile](Dockerfile) · [Docker build context](.dockerignore)
