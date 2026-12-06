# Project context and methodological background

**Smart Recipe and Nutrition Retrieval System (Pantry Table)** is a DSC5003 Track 1 database application. A cook can find recipes using ingredients on hand, apply dietary or budget constraints, inspect per-serving nutrition, plan portions and combine missing ingredients into a shopping list.

## Weighted ingredient overlap

Each recipe is represented as a set of canonical ingredient identifiers. A pantry search looks up identifiers shared with each recipe, then ranks the matches using the precomputed `ingredient_stats.idf` weights. The formula in [the cleaning rules](cleaning_rules.md) gives a common ingredient less weight than one appearing in few recipes. The SQL implementation is in [the three reference queries](../../sql_part_b/queries.sql).

Background reading: S. Sarawagi and A. Kirpal, “Efficient Set Joins on Similarity Predicates,” *Proceedings of the 2004 ACM SIGMOD International Conference on Management of Data*, pp. 743–754. [Paper DOI](https://doi.org/10.1145/1007568.1007652).

The paper discusses set-similarity joins, including weighted overlap. It supplies the conceptual background for ingredient matching. Pantry Table uses PostgreSQL joins, grouping and secondary indexes to run its own retrieval workload.

## Implementation and evaluation

| Project component | Location |
|---|---|
| Canonical ingredient identifiers, document frequency and inverse-frequency weights | [Cleaning pipeline](../etl/clean.py) |
| Pantry matching, combined filtering and full-text retrieval | [SQL queries](../../sql_part_b/queries.sql), [API search handlers](../../part_c/search.py) |
| Index selection and execution plans | [Index definitions](../../sql_part_b/index.sql), [scale experiment](../../docs/scale_experiment.md) |
| Data volume for index experiments | [Replicated scale tiers](scale_datasets.md) |

The performance experiment compares indexed and unindexed query plans on the project's x1, x5 and x20 datasets. Timing evidence and machine conditions accompany the [experiment results](../../docs/scale_experiment.md). Course dataset provenance and redistribution status are documented in the [data source review](data_sources_and_license.md).
