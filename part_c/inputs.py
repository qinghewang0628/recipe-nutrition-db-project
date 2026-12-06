"""Public JSON request models and domain limits."""

from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

Name = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)
]
Number = Annotated[Decimal, Field(ge=0, max_digits=12, decimal_places=4)]
Allergen = Literal[
    "gluten",
    "milk",
    "egg",
    "fish",
    "shellfish",
    "tree_nuts",
    "sesame",
    "soy",
    "mustard",
    "peanut",
]


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Page(Input):
    limit: int = Field(20, ge=1, le=100)
    offset: int = Field(0, ge=0, le=1000000)


class IngredientSearch(Page):
    wanted: list[Name] = Field(min_length=1, max_length=57)
    min_match: int = Field(1, ge=1, le=57)

    @model_validator(mode="after")
    def valid_matches(self):
        if self.min_match > len(set(self.wanted)):
            raise ValueError("min_match exceeds distinct wanted ingredients")
        return self


class FilterCriteria(Input):
    cuisine: Name | None = None
    category: Name | None = None
    max_total_minutes: int | None = Field(None, ge=0, le=2147483647)
    max_cost_usd: Number | None = None
    min_calories: int | None = Field(None, ge=0, le=2147483647)
    max_calories: int | None = Field(None, ge=0, le=2147483647)
    spice_level: Name | None = None
    difficulty: Name | None = None
    min_protein_g: Number | None = None
    max_protein_g: Number | None = None
    min_fat_g: Number | None = None
    max_fat_g: Number | None = None
    min_rating: Decimal | None = Field(None, ge=0, le=5)
    want_vegetarian: bool | None = None
    want_vegan: bool | None = None
    want_gluten_free: bool | None = None
    exclude_allergens: list[Allergen] | None = Field(None, max_length=10)

    @model_validator(mode="after")
    def calorie_range(self):
        if (
            self.min_calories is not None
            and self.max_calories is not None
            and self.min_calories > self.max_calories
        ):
            raise ValueError("min_calories exceeds max_calories")
        for label, low, high in [("protein", self.min_protein_g, self.max_protein_g), ("fat", self.min_fat_g, self.max_fat_g)]:
            if low is not None and high is not None and low > high:
                raise ValueError(f"Minimum {label} exceeds maximum")
        return self


class Filters(FilterCriteria, Page):
    """Q2 criteria with offset pagination."""


class TextSearch(Page):
    user_query: Name


class Portion(Input):
    recipe_id: Name
    servings: Decimal = Field(gt=0, le=1000, decimal_places=3)


class Plan(Input):
    items: list[Portion] = Field(min_length=1, max_length=100)

    def servings(self):
        result = {}
        for item in self.items:
            result[item.recipe_id] = (
                result.get(item.recipe_id, Decimal(0)) + item.servings
            )
        return result


PriceUnit = Literal["g", "ml", "cloves", "medium", "piece"]


class Price(Input):
    canonical_id: Name
    unit: PriceUnit
    usd_per_unit: Number


class Basket(Plan):
    pantry: list[Name] = Field(default_factory=list, max_length=57)
    prices: list[Price] = Field(default_factory=list, max_length=300)

    @model_validator(mode="after")
    def distinct_prices(self):
        if len(self.prices) != len({(p.canonical_id, p.unit) for p in self.prices}):
            raise ValueError("Duplicate unit price")
        return self


class Combined(Input):
    search: IngredientSearch | TextSearch
    filters: FilterCriteria = Field(default_factory=FilterCriteria)
    within_ingredients_text: Name | None = None

    @model_validator(mode="after")
    def check_extra_text(self):
        if self.within_ingredients_text is not None and not isinstance(
            self.search, IngredientSearch
        ):
            raise ValueError("within_ingredients_text applies to ingredient search")
        return self
