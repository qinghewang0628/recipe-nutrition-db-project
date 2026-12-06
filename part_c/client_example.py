"""Call a running Recipe API from a separate Python process. No third-party client required."""

import argparse
import json
from urllib.parse import quote
from urllib.request import Request, urlopen


def call(base, path, payload=None):
    body = None if payload is None else json.dumps(payload).encode("utf-8")
    request = Request(
        base.rstrip("/") + path, data=body, headers={"Content-Type": "application/json"}
    )
    with urlopen(request, timeout=15) as response:
        return json.load(response)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", default="http://127.0.0.1:8503")
    base = parser.parse_args().base
    page = call(
        base,
        "/browse",
        {
            "search": {
                "wanted": ["Tomato", "Paneer", "Cardamom"],
                "min_match": 2,
                "limit": 1,
            },
            "filters": {
                "cuisine": "Indian",
                "max_total_minutes": 90,
                "exclude_allergens": ["peanut"],
            },
            "within_ingredients_text": "curry",
        },
    )
    if not page["items"]:
        print("No matching recipes.")
        return
    recipe_id = page["items"][0]["recipe_id"]
    detail = call(base, "/recipes/" + quote(recipe_id, safe="") + "?pantry=ING_TOMATO")
    portions = {"items": [{"recipe_id": recipe_id, "servings": 1}]}
    meal = call(base, "/meal-plan", portions)
    basket = call(base, "/shopping-list", portions)
    print(
        json.dumps(
            {
                "recipe_id": recipe_id,
                "name": detail["recipe"]["recipe_name"],
                "pantry": detail["pantry"],
                "kcal": meal["nutrition_totals"]["calories"],
                "basket_total_usd": basket["total_cost_usd"],
                "next_offset": page["next_offset"],
            },
            indent=2,
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
