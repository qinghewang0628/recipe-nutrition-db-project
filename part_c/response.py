"""HTTP response schemas for the UI and generated OpenAPI."""

from datetime import date
from typing import Generic, TypeVar

from pydantic import BaseModel


class Health(BaseModel):
    status: str
    recipes: int


class Ingredient(BaseModel):
    canonical_id: str
    canonical_name: str


class Hit(BaseModel):
    recipe_id: str
    recipe_name: str
    cuisine: str
    category: str
    total_time_minutes: int


class IngredientHit(Hit):
    calories_per_serving: int
    matched_ingredients: int
    ingredient_count: int
    matched_share: float
    weighted_score: float
    coverage: float


class FilterHit(Hit):
    calories_per_serving: int
    difficulty: str
    spice_level: str
    estimated_cost_usd: float
    rating: float
    review_count: int
    allergens: str


class TextHit(Hit):
    rank: float
    headline: str


T = TypeVar("T")


class SearchPage(BaseModel, Generic[T]):
    items: list[T]
    limit: int
    offset: int
    next_offset: int | None


class Recipe(BaseModel):
    recipe_id: str
    recipe_name: str
    cuisine: str
    category: str
    cooking_method: str
    difficulty: str
    prep_time_minutes: int
    cook_time_minutes: int
    total_time_minutes: int
    servings: int
    spice_level: str
    meal_type: str
    is_vegetarian: bool
    is_vegan: bool
    is_gluten_free: bool
    is_halal: bool
    is_vegetarian_raw: bool
    is_vegan_raw: bool
    is_gluten_free_raw: bool
    is_halal_raw: bool
    is_halal_verifiable: bool
    dietary_conflict_count: int
    rating: float
    review_count: int
    calories_per_serving: int
    estimated_cost_usd: float
    date_added: date
    is_traditional: bool
    is_festival_special: bool
    ingredient_count: int
    step_count: int
    allergen_count: int
    estimated_total_g: float | None
    estimated_g_per_serving: float | None
    qty_clipped_recipe: bool


class Line(BaseModel):
    recipe_id: str
    ingredient_number: int
    canonical_id: str
    canonical_name: str
    ingredient_name_raw: str
    category: str
    quantity_raw: str
    qty_value: float | None
    qty_unit_raw: str | None
    qty_unit_norm: str | None
    qty_dimension: str
    qty_canonical_value: float | None
    qty_canonical_unit: str | None
    qty_approx_g: float | None
    qty_is_placeholder: bool
    qty_placeholder_code: str | None
    qty_parse_status: str
    merged_row_count: int
    merged_units: str | None
    qty_clipped: bool
    allergen_flags: str | None
    match_status: str | None


class Allergens(BaseModel):
    recipe_id: str
    allergens: str
    allergen_count: int
    has_gluten: bool
    has_milk: bool
    has_egg: bool
    has_fish: bool
    has_shellfish: bool
    has_tree_nuts: bool
    has_sesame: bool
    has_soy: bool
    has_mustard: bool
    has_peanut: bool


class DietaryAudit(BaseModel):
    recipe_id: str
    is_vegetarian_raw: bool
    is_vegetarian_calc: bool
    is_vegan_raw: bool
    is_vegan_calc: bool
    is_gluten_free_raw: bool
    is_gluten_free_calc: bool
    is_halal_raw: bool
    halal_proxy: bool
    halal_proxy_conflict: bool
    conflict_count: int
    conflict_flags: str | None


class Nutrients(BaseModel):
    calories: float | None
    protein_g: float | None
    carbohydrates_g: float | None
    fat_g: float | None
    fiber_g: float | None
    sugar_g: float | None
    sodium_mg: float | None
    cholesterol_mg: float | None
    vitamin_a_percent: float | None
    vitamin_c_percent: float | None
    calcium_percent: float | None
    iron_percent: float | None


class IngredientInfo(BaseModel):
    canonical_id: str
    canonical_name: str
    category: str
    allergens: str
    is_animal: bool
    is_meat_fish: bool
    is_gluten_source: bool
    note: str | None


class IngredientStats(BaseModel):
    canonical_id: str
    canonical_name: str
    doc_freq: int
    total_recipes: int
    idf: float
    idf_norm: float | None
    rarity_rank: int | None
    avg_approx_g: float | None
    share_pct: float | None


class Step(BaseModel):
    step_number: int
    step_description: str


class Pantry(BaseModel):
    owned: list[str]
    missing: list[str]


class IngredientDetails(IngredientInfo):
    statistics: IngredientStats | None
    aliases: list[str]


class FilterOptions(BaseModel):
    cuisine: list[str]
    category: list[str]
    spice_level: list[str]
    difficulty: list[str]
    cuisine_categories: dict[str, list[str]]
    exclude_allergens: list[str]
    price_units: list[str]


class NutritionAudit(BaseModel):
    missing_fields: list[str]
    calorie_mismatch: bool
    status: str


class Nutrition(NutritionAudit):
    per_serving: Nutrients


class RecipeDetail(BaseModel):
    recipe: Recipe
    pantry: Pantry | None
    nutrition: Nutrition
    ingredients: list[Line]
    steps: list[Step]
    allergens: list[Allergens]
    dietary_audit: list[DietaryAudit]


class Issue(NutritionAudit):
    recipe_id: str


class Meal(BaseModel):
    requested_servings: float
    nutrition_totals: Nutrients
    issues: list[Issue]
    estimated_recipe_cost_usd: float | None


class ShoppingItem(BaseModel):
    canonical_id: str
    name: str
    unit: str
    quantity: float
    unit_price_usd: float | None
    cost_usd: float | None


class Unknown(BaseModel):
    recipe_id: str
    canonical_id: str
    name: str
    quantity: None
    raw: str
    reason: str


class Shopping(BaseModel):
    items: list[ShoppingItem]
    unresolved: list[Unknown]
    cost_complete: bool
    priced_subtotal_usd: float | None
    total_cost_usd: float | None
