"""Verify the additional UI contracts against the live x1 API and database."""
import argparse
import http.client
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit

import psycopg
from dotenv import load_dotenv


def run(base, destination):
    url = urlsplit(base)
    if url.scheme != "http" or url.hostname not in {"127.0.0.1", "localhost", "::1"}:
        raise ValueError("Use a local HTTP API")
    http = http_client(url)
    records = []

    def post(description, path, payload, status, inspect):
        http.request("POST", path, json.dumps(payload), {"Content-Type": "application/json"})
        res = http.getresponse()
        result = json.loads(res.read())
        assert res.status == status, (description, res.status, result)
        observed = inspect(result)
        records.append(dict(check=description, path=path, request=payload,
                            status=res.status, observed=observed, passed=True))

    bounds = dict(min_protein_g=45, max_protein_g=45, min_fat_g=28, max_fat_g=28)
    with psycopg.connect(os.environ["DATABASE_URL"]) as db:
        reference_sql = """SELECT r.recipe_id FROM recipes r JOIN nutrition n USING (recipe_id)
                           WHERE n.protein_g=45 AND n.fat_g=28"""
        filtered = [row[0] for row in db.execute(reference_sql +
                    " ORDER BY r.rating DESC,r.review_count DESC,r.recipe_id")]
        # Onion is one of the three universal ingredients. For this single ingredient
        # its IDF is constant; Q1 breaks ties by match share, count and recipe ID.
        browsed = [row[0] for row in db.execute(reference_sql + """
                 AND EXISTS (SELECT 1 FROM ingredients i WHERE i.recipe_id=r.recipe_id
                             AND i.canonical_id='ING_ONION') ORDER BY r.ingredient_count,r.recipe_id""")]
        assert len(filtered) >= 2 and len(browsed) >= 2
        for method, reference in [("filter", filtered), ("browse", browsed)]:
            for offset in (0, 1):
                def validate(result):
                    ids = [i["recipe_id"] for i in result["items"]]
                    assert ids == reference[offset:offset+1]
                    expected_next = offset+1 if len(reference) > offset+1 else None
                    assert result["next_offset"] == expected_next
                    return {"ids": ids, "sql_reference_ids": reference[offset:offset+1],
                            "qualifying_rows": len(reference), "next_offset": result["next_offset"]}
                if method == "filter":
                    path, payload = "/search/filter", dict(bounds, limit=1, offset=offset)
                else:
                    path = "/browse"
                    payload = {"filters":bounds, "search":{"wanted":["Onion"], "limit":1, "offset":offset}}
                post(f"{method} equal-boundary page {offset+1}", path, payload, 200, validate)

    def validation_error(result):
        assert isinstance(result["detail"], list) and result["detail"]
        return {"message":result["detail"][0]["msg"]}

    for invalid in [dict(min_protein_g=14,max_protein_g=12),
                    dict(min_fat_g=10,max_fat_g=2),dict(min_protein_g=-1),dict(max_fat_g=-1)]:
        post("Invalid numeric range", "/search/filter", invalid, 422, validation_error)

    def empty(result):
        assert result["items"] == [] and result["next_offset"] is None
        return {"count":0,"next_offset":None}
    post("Valid filters with no matches","/search/filter",dict(min_protein_g=1000),200,empty)

    items = [{"recipe_id":"RCP00001","servings":7},{"recipe_id":"RCP00002","servings":2}]
    prices = [{"canonical_id":"ING_ONION","unit":"medium","usd_per_unit":0.5}]
    all_ids = set()

    def all_items(result):
        rows = result["items"]
        unknown = result["unresolved"]
        all_ids.update(row["canonical_id"] for row in rows + unknown)
        onion = next(row for row in rows if row["canonical_id"] == "ING_ONION" and row["unit"] == "medium")
        assert onion["quantity"] == 4 and onion["cost_usd"] == 2
        assert any(r["canonical_id"] == "ING_SALT" and r["quantity"] is None for r in unknown)
        assert result["priced_subtotal_usd"] == 2 and result["total_cost_usd"] is None
        return dict(onion_quantity=onion["quantity"],onion_unit=onion["unit"],
                    priced_subtotal_usd=result["priced_subtotal_usd"], total_cost_usd=None)
    post("All ingredients, four priced onions","/shopping-list",
         {"items":items,"prices":prices},200,all_items)

    def excluded(result):
        ids = {row["canonical_id"] for row in result["items"]+result["unresolved"]}
        assert ids == all_ids-{"ING_ONION","ING_SALT"}
        assert result["priced_subtotal_usd"] is None and result["total_cost_usd"] is None
        return dict(remaining_distinct_ingredients=len(ids), priced_subtotal_usd=None, total_cost_usd=None)
    post("Owned quantified and to-taste ingredients excluded before pricing","/shopping-list",
         {"items":items,"prices":prices,"pantry":["ING_ONION","ING_SALT"]},200,excluded)

    def only_onion(result):
        assert not result["unresolved"] and {r["canonical_id"] for r in result["items"]} == {"ING_ONION"}
        assert result["cost_complete"] and result["total_cost_usd"] == 2
        return {"cost_complete":True,"total_cost_usd":result["total_cost_usd"]}
    post("Remaining priced onion is the complete bill","/shopping-list",
         {"items":items,"prices":prices,"pantry":sorted(all_ids-{"ING_ONION"})},200,only_onion)

    def nothing_to_buy(result):
        assert result["items"] == [] and result["unresolved"] == []
        assert result["cost_complete"] and result["total_cost_usd"] == 0
        return {"items":[],"unresolved":[],"cost_complete":True,"total_cost_usd":0}
    post("Entire basket already in pantry","/shopping-list",
         {"items":items,"prices":prices,"pantry":sorted(all_ids)},200,nothing_to_buy)

    http.close()
    destination.parent.mkdir(parents=True,exist_ok=True)
    evidence = dict(executed_at_utc=datetime.now(timezone.utc).isoformat(), dataset="x1",
                    verification="Live PostgreSQL and FastAPI over loopback HTTP", passed=len(records), checks=records)
    destination.write_text(json.dumps(evidence,indent=2)+"\n",encoding="utf8")
    print(f"PASS: {len(records)} frontend API contract checks")


def http_client(url):
    return http.client.HTTPConnection(url.hostname,url.port,timeout=20)


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base",default="http://127.0.0.1:8503")
    parser.add_argument("--out",type=Path,default=Path("docs/integration/frontend-api-checks.json"))
    parser.add_argument("--env-file",type=Path)
    args=parser.parse_args()
    if args.env_file:
        load_dotenv(args.env_file,override=True)
    run(args.base,args.out)
