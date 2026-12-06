"""Aggregate selected servings. Keep incomplete quantities, prices and nutrients visible."""

from collections import defaultdict
from decimal import Decimal

NUTRIENTS = (
    "calories",
    "protein_g",
    "carbohydrates_g",
    "fat_g",
    "fiber_g",
    "sugar_g",
    "sodium_mg",
    "cholesterol_mg",
    "vitamin_a_percent",
    "vitamin_c_percent",
    "calcium_percent",
    "iron_percent",
)
UNITS = {
    "g": "g",
    "kg": "g",
    "ml": "ml",
    "l": "ml",
    "tbsp": "ml",
    "tsp": "ml",
    "cup": "ml",
    "cloves": "cloves",
    "medium": "medium",
    "piece": "piece",
}


def nutrition_state(row):
    values = {k: row.get(k) for k in NUTRIENTS}
    missing = [k for k, v in values.items() if v is None]
    mismatch = (
        values["calories"] is not None
        and row.get("calories_per_serving") is not None
        and values["calories"] != row["calories_per_serving"]
    )
    return {
        "per_serving": values,
        "missing_fields": missing,
        "calorie_mismatch": mismatch,
        "status": "missing"
        if missing
        else "inconsistent"
        if mismatch
        else "consistent",
    }


def meal(rows, servings):
    totals = dict.fromkeys(NUTRIENTS, Decimal(0))
    cost = Decimal(0)
    issues = []
    for row in rows:
        rid = row["recipe_id"]
        multiplier = servings[rid]
        info = nutrition_state(row)
        if info["status"] != "consistent":
            issues.append(
                dict(
                    recipe_id=rid,
                    **{k: v for k, v in info.items() if k != "per_serving"},
                )
            )
        for k, value in info["per_serving"].items():
            if value is None or (k == "calories" and info["calorie_mismatch"]):
                totals[k] = None
            elif totals[k] is not None:
                totals[k] += value * multiplier
        estimate = row["estimated_cost_usd"]
        if estimate is None:
            cost = None
        elif cost is not None:
            cost += estimate * multiplier / row["servings"]
    return {
        "requested_servings": sum(servings.values()),
        "nutrition_totals": totals,
        "issues": issues,
        "estimated_recipe_cost_usd": round(cost, 2) if cost is not None else None,
    }


def shopping(lines, servings, prices):
    amounts = defaultdict(Decimal)
    names, unresolved = {}, []
    for row in lines:
        rid, cid = row["recipe_id"], row["canonical_id"]
        names[cid] = row["canonical_name"]
        units = set((row["merged_units"] or row["qty_unit_norm"] or "").split("|"))
        canonical = {UNITS.get(u) for u in units}
        quantity = row["qty_canonical_value"]
        if (
            row["qty_is_placeholder"]
            or quantity is None
            or len(canonical) != 1
            or None in canonical
        ):
            unresolved.append(
                {
                    "recipe_id": rid,
                    "canonical_id": cid,
                    "name": names[cid],
                    "quantity": None,
                    "raw": row["quantity_raw"],
                    "reason": row["qty_placeholder_code"]
                    or (
                        "mixed_or_unknown_unit"
                        if quantity is not None
                        else "unknown_quantity"
                    ),
                }
            )
            continue
        unit = canonical.pop()
        amounts[cid, unit] += quantity * servings[rid] / row["servings"]
    items = []
    total = Decimal(0)
    for (cid, unit), amount in sorted(amounts.items()):
        price = prices.get((cid, unit))
        cost = None if price is None else amount * price
        if cost is not None:
            total += cost
        items.append(
            {
                "canonical_id": cid,
                "name": names[cid],
                "unit": unit,
                "quantity": round(amount, 6),
                "unit_price_usd": price,
                "cost_usd": None if cost is None else round(cost, 2),
            }
        )
    complete = not unresolved and all(i["cost_usd"] is not None for i in items)
    return {
        "items": items,
        "unresolved": unresolved,
        "cost_complete": complete,
        "priced_subtotal_usd": round(total, 2)
        if any(i["cost_usd"] is not None for i in items)
        else None,
        "total_cost_usd": round(total, 2) if complete else None,
    }
