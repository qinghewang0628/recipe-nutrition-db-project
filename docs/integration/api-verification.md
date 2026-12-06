# API integration results

The live Recipe Studio API served 9,997 recipes from the x1 PostgreSQL 17.12 database on 5 December 2026. The API used the `recipe_reader` role. A database privilege check returned false for UPDATE on the recipes table. All eleven loaded table counts are in [the database record](database-counts.json).

| Check | Executed scenario | Observed result |
|---|---|---|
| Existing business logic | Run the six Part C business unit tests | 6 passed |
| Original API behavior | Run the complete Part C HTTP acceptance suite against the integrated service | All 44 recorded HTTP checks passed, including success, empty results, 404 and 422 responses |
| Compatibility with Part B | Execute each original SQL statement independently in the same database and compare the entire ordered response with its direct search endpoint | Q1 matched all 10 rows, Q2 all 14 rows and Q3 all 20 rows |
| Inclusive nutrition filters | Set both protein bounds to 45 g and both fat bounds to 28 g per serving. Test filter-only and onion-based search across two pages | Both modes had 9 qualifying recipes. Each returned page matched independently ordered SQL results |
| Invalid and empty nutrition results | Request negative values, reversed bounds and a valid protein minimum of 1,000 g | All four invalid requests returned 422. The valid empty query returned 200 and an empty page |
| Pantry costs | Price onions at a test input of USD 0.50 each and select seven servings of RCP00001 and two of RCP00002 | Four medium onions cost USD 2.00. Unpriced or unknown quantities kept the full bill unavailable |
| Pantry exclusion | Mark onions and salt as owned, then repeat with only the onions missing and with everything owned | Both known and to-taste owned lines disappeared. The respective complete totals were unavailable, USD 2.00 and USD 0.00 |

The recorded HTTP exchanges include payloads, statuses and response excerpts. The extension checks also preserve the expected values used in their assertions. The eight additional timed calls in the compatibility run used one call per route as a liveness check. The separate Part B experiments and Part C latency study provide the performance measurements. [Original HTTP checks](compatibility-http.json) · [13 additional API checks](frontend-api-checks.json)

## Repeat the checks

Start the API with its x1 database, activate the backend Python environment, and run these commands from the repository root. Supply the same read-only database connection as the API through the `DATABASE_URL` environment variable. Both HTTP suites also accept `--env-file` with a local environment file.

```shell
python -m unittest -v part_c.test_business
python -m part_c.verify_http --out integration-rerun/compatibility --repeats 1
python tools/check_frontend_api.py --out integration-rerun/frontend-api-checks.json
```
