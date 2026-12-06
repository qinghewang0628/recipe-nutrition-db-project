"""Loopback HTTP acceptance suite. Run as python -m part_c.verify_http from repo root."""

import argparse
import csv
import http.client
import json
import math
import os
import statistics
import time
from pathlib import Path
from urllib.parse import urlsplit

import psycopg
from psycopg import sql as pgsql
from dotenv import load_dotenv

Q1 = {"wanted": ["Tomato", "Paneer", "Cardamom"], "min_match": 2, "limit": 10}
Q2 = dict(
    cuisine="Indian",
    max_total_minutes=90,
    max_cost_usd=10,
    min_calories=200,
    max_calories=600,
    spice_level="Medium",
    min_rating=4,
    want_vegetarian=True,
    want_gluten_free=True,
    exclude_allergens=["peanut", "shellfish"],
)
Q3 = {"user_query": "chicken curry"}
PLAN = {
    "items": [
        {"recipe_id": "RCP00001", "servings": 7},
        {"recipe_id": "RCP00002", "servings": 2},
    ]
}
SHOP = dict(
    PLAN, prices=[dict(canonical_id="ING_ONION", unit="medium", usd_per_unit=0.5)]
)
SEARCH = [("/search/ingredients", Q1), ("/search/filter", Q2), ("/search/text", Q3)]
NORMAL = [
    ("/health", None),
    *SEARCH,
    ("/recipes/RCP00001", None),
    ("/shopping-list", SHOP),
    ("/meal-plan", PLAN),
    ("/ingredients", None),
]


def brief(path, data):
    if isinstance(data, list):
        return {"count": len(data), "first": data[:1]}
    if "detail" in data:
        return {"detail": data["detail"]}
    if "recipe" in data:
        return {
            k: data["recipe"][k] for k in ("recipe_id", "recipe_name", "servings")
        } | {
            "nutrition_status": data["nutrition"]["status"],
            "calories": data["nutrition"]["per_serving"]["calories"],
            "ingredients": len(data["ingredients"]),
            "steps": len(data["steps"]),
        }
    if "next_offset" in data:
        return {
            "count": len(data["items"]),
            "first": data["items"][:1],
            "next_offset": data["next_offset"],
        }
    if "cost_complete" in data:
        return {k: v for k, v in data.items() if k not in ("items", "unresolved")} | {
            "priced_lines": [v for v in data["items"] if v["cost_usd"] is not None],
            "unknown_examples": data["unresolved"][:1],
        }
    return data


def run(base, out, repeats):
    url = urlsplit(base)
    if url.hostname not in ("localhost", "127.0.0.1", "::1") or url.scheme != "http":
        raise ValueError("Use a loopback HTTP test server")
    conn = http.client.HTTPConnection(url.hostname, url.port, timeout=25)
    out.mkdir(parents=True, exist_ok=True)
    records = []
    timings = []

    def call(path, body, status=200, record=True):
        method = "GET" if body is None else "POST"
        encoded = None if body is None else json.dumps(body).encode()
        start = time.perf_counter_ns()
        conn.request(
            method, path, body=encoded, headers={"Content-Type": "application/json"}
        )
        response = conn.getresponse()
        raw = response.read()
        ms = (time.perf_counter_ns() - start) / 1e6
        data = json.loads(raw)
        if record:
            records.append(
                dict(
                    method=method,
                    path=path,
                    request=body,
                    status=response.status,
                    elapsed_ms=round(ms, 3),
                    response=brief(path, data),
                )
            )
        assert response.status == status, (method, path, response.status, data)
        return data, ms

    docs, _ = call("/openapi.json", None, record=False)
    (out / "openapi.json").write_text(json.dumps(docs, indent=2), encoding="utf8")
    normal = [call(path, body)[0] for path, body in NORMAL]
    health, q1, q2, q3, detail, shopping, meal, catalogue = normal
    assert health["recipes"] == 9997 and len(catalogue) == 57
    assert (
        detail["nutrition"]["status"] == "consistent"
        and len(detail["ingredients"]) == 11
    )
    assert (
        meal["nutrition_totals"]["calories"] == 4028
        and meal["estimated_recipe_cost_usd"] == 19.99
    )
    assert not meal["issues"]
    assert shopping["total_cost_usd"] is None and shopping["priced_subtotal_usd"] == 2
    assert any(
        x["reason"] == "TO_TASTE" and x["quantity"] is None
        for x in shopping["unresolved"]
    )
    # Execute B's unmodified example SQL independently and compare every ordered row.
    source = (Path(__file__).resolve().parents[1] / "sql_part_b/queries.sql").read_text(
        encoding="utf8"
    )
    sql = "\n".join(line.split("--")[0] for line in source.splitlines())
    statements = [s for s in sql.split(";") if s.strip()]
    assert len(statements) == 3
    from fastapi.encoders import jsonable_encoder
    from decimal import Decimal
    from psycopg.rows import dict_row

    with psycopg.connect(os.environ["DATABASE_URL"], row_factory=dict_row) as db:
        for st, actual in zip(statements, [q1, q2, q3], strict=True):
            reference = jsonable_encoder(
                db.execute(st).fetchall(), custom_encoder={Decimal: float}
            )
            assert reference == actual["items"]
        db_stats = db.execute("""SELECT current_database() AS database, current_setting('server_version') AS version,
            current_user AS reader,(SELECT count(*) FROM recipes) AS recipes,
            (SELECT count(*) FROM ingredients) AS ingredients,(SELECT count(*) FROM nutrition) AS nutrition,
            (SELECT count(*) FROM recipes r LEFT JOIN nutrition n USING(recipe_id)
             WHERE n.calories IS NULL OR n.calories<>r.calories_per_serving) AS calorie_pair_issues""").fetchone()
        expected_rows = {
            "cuisines": 5,
            "cuisine_category": 25,
            "recipes": 9997,
            "ingredient_master": 57,
            "ingredients": 95912,
            "steps": 84616,
            "nutrition": 9997,
            "recipe_allergens": 9997,
            "recipe_dietary_audit": 9997,
            "ingredient_stats": 57,
            "recipe_search_document": 9997,
        }
        counts = {
            table: db.execute(
                pgsql.SQL("SELECT count(*) AS n FROM {}").format(
                    pgsql.Identifier(table)
                )
            ).fetchone()["n"]
            for table in expected_rows
        }
        assert counts == expected_rows, counts
        assert db_stats["calorie_pair_issues"] == 0
        db_stats["table_counts"] = counts
        # Independently intersect B's original rankings and Q2 result IDs before slicing.
        template_dir = Path(__file__).parent / "sql"
        filter_source = (template_dir / "filter_source.sql").read_text(encoding="utf8")

        def complete_ranking(name, values):
            template = (template_dir / (name + ".sql")).read_text(encoding="utf8")
            statement = template.format(filter_source=filter_source, eligibility="")
            return [
                r["recipe_id"]
                for r in db.execute(
                    statement, {**values, "row_limit": None, "offset": 0}
                )
            ]

        from part_c.inputs import FilterCriteria

        constraints = dict(
            cuisine="Indian", max_total_minutes=90, exclude_allergens=["peanut"]
        )
        eligible = set(
            complete_ranking("q2", FilterCriteria(**constraints).model_dump())
        )
        ranked_text = complete_ranking("q3", {"user_query": "curry"})
        text_ids = set(ranked_text)
        ranked_food = complete_ranking("q1", Q1)
        cases = [
            (
                Q1,
                "curry",
                [rid for rid in ranked_food if rid in eligible and rid in text_ids],
            ),
            (
                {"user_query": "curry"},
                None,
                [rid for rid in ranked_text if rid in eligible],
            ),
        ]
        for search, extra, expected in cases:
            for offset in (0, 4):
                result, _ = call(
                    "/browse",
                    {
                        "filters": constraints,
                        "search": dict(search, limit=4, offset=offset),
                        "within_ingredients_text": extra,
                    },
                )
                assert [r["recipe_id"] for r in result["items"]] == expected[
                    offset : offset + 4
                ]
                assert result["next_offset"] == (
                    offset + 4 if len(expected) > offset + 4 else None
                )
    options, _ = call("/filters", None)
    assert (
        "Indian" in options["cuisine_categories"]
        and "peanut" in options["exclude_allergens"]
    )
    assert "g" in options["price_units"]
    ingredient, _ = call("/ingredients/ING_WHEAT_FLOUR", None)
    assert (
        "All-Purpose Flour" in ingredient["aliases"]
        and ingredient["statistics"]["idf"] >= 1
    )
    alias, _ = call("/ingredients?term=all-purpose%20flour", None)
    assert alias == [
        {"canonical_id": "ING_WHEAT_FLOUR", "canonical_name": "Wheat Flour"}
    ]
    pantry, _ = call("/recipes/RCP00001?pantry=ING_ONION&pantry=ING_GARLIC", None)
    assert set(pantry["pantry"]["owned"]) == {"ING_ONION", "ING_GARLIC"}
    assert len(pantry["pantry"]["missing"]) == 9 and detail["pantry"] is None
    partial, _ = call(
        "/meal-plan", {"items": [{"recipe_id": "RCP00001", "servings": 0.125}]}
    )
    assert partial["nutrition_totals"]["calories"] == 62.5
    call("/ingredients/DOES_NOT_EXIST", None, 404)
    call("/browse", {"search": {"user_query": "curry"}, "filters": {"offset": 1}}, 422)
    call(
        "/browse",
        {"search": {"user_query": "curry"}, "within_ingredients_text": "salt"},
        422,
    )
    (out / "db_checks.json").write_text(json.dumps(db_stats, indent=2), encoding="utf8")
    for (path, body), expected in zip(SEARCH, [q1, q2, q3], strict=True):
        first, _ = call(path, dict(body, limit=2))
        second, _ = call(path, dict(body, limit=2, offset=first["next_offset"]))
        assert first["items"] + second["items"] == expected["items"][:4]
        beyond, _ = call(path, dict(body, offset=100000))
        assert beyond["items"] == [] and beyond["next_offset"] is None
    for path, body in [
        (SEARCH[0][0], {"wanted": ["NoSuchIngredient"]}),
        (SEARCH[1][0], {"cuisine": "NoSuchCuisine"}),
        (SEARCH[2][0], {"user_query": "zxqzzxq"}),
    ]:
        assert call(path, body)[0]["items"] == []
    for path, body in [
        (SEARCH[0][0], {"wanted": []}),
        (SEARCH[0][0], dict(Q1, min_match=4)),
        (SEARCH[1][0], dict(min_calories=500, max_calories=200)),
        (SEARCH[1][0], dict(exclude_allergens=["unrecognised"])),
        (SEARCH[2][0], dict(user_query=" ")),
        (SEARCH[2][0], dict(Q3, offset=-1)),
        (SEARCH[2][0], dict(Q3, limit=101)),
        ("/meal-plan", dict(items=[])),
        ("/shopping-list", dict(items=[dict(recipe_id="RCP00001", servings=0)])),
    ]:
        call(path, body, 422)
    for path, body in [
        ("/recipes/MISSING", None),
        ("/meal-plan", {"items": [{"recipe_id": "MISSING", "servings": 1}]}),
        ("/shopping-list", {"items": [{"recipe_id": "MISSING", "servings": 1}]}),
    ]:
        call(path, body, 404)
    for step in range(repeats):
        for path, body in NORMAL:
            _, ms = call(path, body, record=False)
            timings.append(dict(path=path, iteration=step + 1, elapsed_ms=round(ms, 3)))
    summary = []
    for path, _ in NORMAL:
        values = sorted(x["elapsed_ms"] for x in timings if x["path"] == path)
        summary.append(
            dict(
                path=path,
                n=len(values),
                median_ms=round(statistics.median(values), 3),
                p95_ms=values[math.ceil(0.95 * len(values)) - 1],
                max_ms=max(values),
            )
        )
    for name, rows in [("latency_samples", timings), ("latency_summary", summary)]:
        with (out / (name + ".csv")).open("w", newline="", encoding="utf8") as f:
            writer = csv.DictWriter(f, fieldnames=rows[0])
            writer.writeheader()
            writer.writerows(rows)
    (out / "http_checks.json").write_text(
        json.dumps(records, indent=2), encoding="utf8"
    )
    conn.close()
    print(
        f"PASS: {len(records)} HTTP checks, 3 full SQL parity checks, {len(timings)} measured requests"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", default="http://127.0.0.1:8503")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--env-file", type=Path)
    parser.add_argument("--repeats", type=int, default=20)
    args = parser.parse_args()
    if args.env_file:
        load_dotenv(args.env_file, override=True)
    if args.repeats < 1:
        parser.error("repeats must be positive")
    run(args.base, args.out, args.repeats)
