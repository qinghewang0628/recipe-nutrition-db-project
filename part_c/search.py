"""Canonical catalogue and the three Part B searches. All client values use bind parameters."""

import csv
from functools import lru_cache
from pathlib import Path
from typing import get_args

from fastapi import APIRouter, HTTPException

from . import response
from .db import database
from .inputs import (
    Allergen,
    Combined,
    Filters,
    IngredientSearch,
    Name,
    PriceUnit,
    TextSearch,
)

router = APIRouter(tags=["Search and catalogue"])
SQL_DIR = Path(__file__).parent / "sql"
ALIAS_FILE = (
    Path(__file__).resolve().parents[1] / "part_a/data/mappings/ingredient_synonyms.csv"
)


@lru_cache
def aliases():
    """The frozen Part A mapping is shared by lookup and ingredient detail."""
    result = {}
    try:
        with ALIAS_FILE.open(encoding="utf-8-sig", newline="") as source:
            for item in csv.DictReader(source):
                result.setdefault(item["canonical_id"], set()).add(item["alias"])
    except OSError as error:
        raise HTTPException(
            503, "Part A ingredient alias mapping is unavailable"
        ) from error
    return {key: sorted(values) for key, values in result.items()}


FILTER_SOURCE = (SQL_DIR / "filter_source.sql").read_text(encoding="utf8")
ELIGIBLE = "SELECT r.recipe_id " + FILTER_SOURCE
TEXT_MATCH = """SELECT recipe_id FROM recipe_search_document
    WHERE to_tsvector('english',search_document) @@ plainto_tsquery('english',%(extra_term)s)"""
TEMPLATES = {
    key: (SQL_DIR / f"{key}.sql").read_text(encoding="utf8")
    for key in ("q1", "q2", "q3")
}


def ranked_page(key, search, eligibility="", filters=None):
    # Only module-owned SQL fragments enter the template. psycopg binds all values.
    statement = TEMPLATES[key].format(
        filter_source=FILTER_SOURCE, eligibility=eligibility
    )
    params = {**(filters or {}), **search.model_dump(), "row_limit": search.limit + 1}
    with database() as conn:
        rows = conn.execute(statement, params).fetchall()
    return {
        "items": rows[: search.limit],
        "limit": search.limit,
        "offset": search.offset,
        "next_offset": search.offset + search.limit
        if len(rows) > search.limit
        else None,
    }


@router.post(
    "/search/ingredients", response_model=response.SearchPage[response.IngredientHit]
)
def ingredients(query: IngredientSearch):
    return ranked_page("q1", query)


@router.post("/search/filter", response_model=response.SearchPage[response.FilterHit])
def filters(query: Filters):
    return ranked_page("q2", query)


@router.post("/search/text", response_model=response.SearchPage[response.TextHit])
def text_search(query: TextSearch):
    return ranked_page("q3", query)


@router.post(
    "/browse",
    response_model=response.SearchPage[response.IngredientHit]
    | response.SearchPage[response.TextHit],
)
def browse(query: Combined):
    """Apply all constraints before ranking and paging; the search field selects the ranking."""
    params = query.filters.model_dump()
    if isinstance(query.search, IngredientSearch):
        clause = "WHERE r.recipe_id IN (" + ELIGIBLE + ")"
        if query.within_ingredients_text:
            clause += " AND r.recipe_id IN (" + TEXT_MATCH + ")"
            params["extra_term"] = query.within_ingredients_text
        return ranked_page("q1", query.search, clause, params)
    return ranked_page(
        "q3", query.search, "AND d.recipe_id IN (" + ELIGIBLE + ")", params
    )


@router.get("/filters", response_model=response.FilterOptions)
def filter_options():
    with database() as conn:
        options = conn.execute("""SELECT array_agg(DISTINCT cuisine ORDER BY cuisine) AS cuisine,
            array_agg(DISTINCT category ORDER BY category) AS category,
            array_agg(DISTINCT spice_level ORDER BY spice_level) AS spice_level,
            array_agg(DISTINCT difficulty ORDER BY difficulty) AS difficulty FROM recipes""").fetchone()
        pairs = conn.execute("""SELECT cuisine, array_agg(category ORDER BY category) AS categories
            FROM cuisine_category GROUP BY cuisine ORDER BY cuisine""")
        return {
            **options,
            "cuisine_categories": {p["cuisine"]: p["categories"] for p in pairs},
            "exclude_allergens": get_args(Allergen),
            "price_units": get_args(PriceUnit),
        }


@router.get("/ingredients", response_model=list[response.Ingredient])
def catalogue(term: Name | None = None):
    with database() as conn:
        rows = conn.execute(
            "SELECT canonical_id, canonical_name FROM ingredient_master ORDER BY canonical_name, canonical_id"
        ).fetchall()
    if term is None:
        return rows
    needle = term.casefold()
    lookup = aliases()
    return [
        r
        for r in rows
        if needle in r["canonical_name"].casefold()
        or any(needle in a.casefold() for a in lookup.get(r["canonical_id"], ()))
    ]


@router.get("/ingredients/{canonical_id}", response_model=response.IngredientDetails)
def ingredient_info(canonical_id: Name):
    with database() as conn:
        row = conn.execute(
            "SELECT * FROM ingredient_master WHERE canonical_id=%s", (canonical_id,)
        ).fetchone()
        if row is None:
            raise HTTPException(404, "Unknown canonical ingredient")
        stats = conn.execute(
            "SELECT * FROM ingredient_stats WHERE canonical_id=%s", (canonical_id,)
        ).fetchone()
    return {**row, "statistics": stats, "aliases": aliases().get(canonical_id, [])}
