"""Application entry point for the frozen A/B schema."""

import os
from pathlib import Path
from fastapi.staticfiles import StaticFiles
from typing import Annotated

import psycopg
from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from . import response
from .business import meal, nutrition_state, shopping
from .db import database
from .inputs import Basket, Name, Plan
from .search import router as search_router

app = FastAPI(
    title="DSC5003 Recipe API",
    version="1.1",
    responses={503: {"description": "Database query unavailable"}},
)
ui_origins = [s.strip() for s in os.getenv("UI_ORIGINS", "").split(",") if s.strip()]
if ui_origins:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=ui_origins,
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type"],
    )
app.include_router(search_router)


@app.exception_handler(psycopg.Error)
async def database_error(request: Request, exc: psycopg.Error):
    return JSONResponse(
        status_code=503, content={"detail": "Database query unavailable"}
    )


@app.get("/health", response_model=response.Health)
def health():
    with database() as conn:
        row = conn.execute("SELECT count(*) AS recipes FROM recipes").fetchone()
    if not row["recipes"]:
        raise HTTPException(503, "Recipes table is empty")
    return {"status": "ok", **row}


def recipe_rows(conn, ids):
    rows = conn.execute(
        """SELECT r.*, n.calories, n.protein_g, n.carbohydrates_g, n.fat_g, n.fiber_g,
        n.sugar_g, n.sodium_mg, n.cholesterol_mg, n.vitamin_a_percent, n.vitamin_c_percent,
        n.calcium_percent, n.iron_percent FROM recipes r LEFT JOIN nutrition n USING(recipe_id)
        WHERE r.recipe_id = ANY(%s) ORDER BY r.recipe_id""",
        (list(ids),),
    ).fetchall()
    missing = sorted(set(ids) - {r["recipe_id"] for r in rows})
    if missing:
        raise HTTPException(404, {"unknown_recipe_ids": missing})
    return rows


@app.get("/recipes/{recipe_id}", response_model=response.RecipeDetail)
def detail(
    recipe_id: Name,
    pantry: Annotated[
        list[Name] | None,
        Query(
            max_length=57,
            description="Repeat pantry with each available canonical ingredient ID.",
        ),
    ] = None,
):
    with database() as conn:
        row = recipe_rows(conn, [recipe_id])[0]
        info = nutrition_state(row)
        recipe = {k: v for k, v in row.items() if k not in info["per_serving"]}

        def children(sql):
            return conn.execute(sql, (recipe_id,)).fetchall()

        lines = children(
            "SELECT * FROM ingredients WHERE recipe_id=%s ORDER BY ingredient_number"
        )
        available = set(pantry or [])
        matched = (
            None
            if pantry is None
            else {
                "owned": [
                    i["canonical_id"] for i in lines if i["canonical_id"] in available
                ],
                "missing": [
                    i["canonical_id"]
                    for i in lines
                    if i["canonical_id"] not in available
                ],
            }
        )
        return {
            "recipe": recipe,
            "nutrition": info,
            "pantry": matched,
            "ingredients": lines,
            "steps": children(
                "SELECT step_number, step_description FROM steps WHERE recipe_id=%s ORDER BY step_number"
            ),
            "allergens": children("SELECT * FROM recipe_allergens WHERE recipe_id=%s"),
            "dietary_audit": children(
                "SELECT * FROM recipe_dietary_audit WHERE recipe_id=%s"
            ),
        }


@app.post("/meal-plan", response_model=response.Meal)
def meal_plan(plan: Plan):
    servings = plan.servings()
    with database() as conn:
        return meal(recipe_rows(conn, servings), servings)


@app.post("/shopping-list", response_model=response.Shopping)
def shopping_list(plan: Basket):
    servings = plan.servings()
    with database() as conn:
        recipe_rows(conn, servings)
        rows = conn.execute(
            """SELECT i.*, r.servings FROM ingredients i JOIN recipes r USING(recipe_id)
            WHERE i.recipe_id=ANY(%s) AND NOT (i.canonical_id=ANY(%s::text[]))
            ORDER BY recipe_id,ingredient_number""",
            (list(servings), plan.pantry),
        ).fetchall()
    return shopping(
        rows, servings, {(p.canonical_id, p.unit): p.usd_per_unit for p in plan.prices}
    )

ui_dist = Path(__file__).resolve().parents[1] / "frontend_part_d" / "dist"
if (ui_dist / "index.html").is_file():
    app.mount("/ui", StaticFiles(directory=ui_dist, html=True), name="ui")
