import unittest
from decimal import Decimal as D
from .business import NUTRIENTS, meal, nutrition_state, shopping


class TestBusiness(unittest.TestCase):
    def setUp(self):
        self.row = {k:1 for k in NUTRIENTS}
        self.row.update(recipe_id="r", calories_per_serving=1, estimated_cost_usd=D("6"),servings=3)
        self.line = dict(recipe_id="r", canonical_id="x", canonical_name="X", servings=3,
                         qty_unit_norm="tbsp", merged_units="tbsp|tsp", qty_canonical_value=D(30),
                         qty_is_placeholder=False, qty_placeholder_code=None, quantity_raw="1 tbsp | 3 tsp")

    def test_same_dimension_and_serving_scale(self):
        result = shopping([self.line],{"r":D(2)},{("x","ml"):D(".2")})
        self.assertEqual(result["items"][0]["quantity"],20)
        self.assertEqual(result["total_cost_usd"],4)

    def test_unknown_price(self):
        self.assertIsNone(shopping([self.line],{"r":D(1)},{})["priced_subtotal_usd"])

    def test_mixed_units(self):
        for units in ("g|tbsp","cloves|medium","g|TO_TASTE","unknown"):
            self.line["merged_units"] = units
            result = shopping([self.line],{"r":D(1)},{})
            self.assertIsNone(result["total_cost_usd"])
            self.assertEqual(len(result["unresolved"]),1)

    def test_cross_dimension_separate(self):
        other = dict(self.line,merged_units="g",qty_canonical_value=D(20))
        result = shopping([self.line,other],{"r":D(3)},{("x","ml"):D(1)})
        self.assertEqual(len(result["items"]),2)
        self.assertEqual(result["priced_subtotal_usd"],30)
        self.assertIsNone(result["total_cost_usd"])

    def test_nutrition_missing_and_inconsistent(self):
        self.row.update(protein_g=None,calories=2,estimated_cost_usd=None)
        res = meal([self.row],{"r":D(2)})
        self.assertIsNone(res["nutrition_totals"]["calories"])
        self.assertIsNone(res["nutrition_totals"]["protein_g"])
        self.assertEqual(res["nutrition_totals"]["fat_g"],2)
        self.assertTrue(res["issues"][0]["calorie_mismatch"])
        self.assertIsNone(res["estimated_recipe_cost_usd"])
        self.assertEqual(len(nutrition_state({})["missing_fields"]),len(NUTRIENTS))

    def test_known_zero_and_scaling(self):
        res=meal([self.row],{"r":D("1.5")})
        self.assertEqual(res["estimated_recipe_cost_usd"],3)
        self.assertEqual(res["nutrition_totals"]["calories"],D("1.5"))
        self.assertEqual(shopping([self.line],{"r":D(1)},{("x","ml"):D(0)})["total_cost_usd"],0)

