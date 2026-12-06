# Client contract for Person D

Use JSON request bodies on POST. Read /docs for interactive examples and /openapi.json for types and field limits. Handoff base URL is http://127.0.0.1:8503. For direct browser calls, the browser origin must be listed in UI_ORIGINS; a same-origin dev proxy also works.

| Method and path | Inputs | Successful response |
|---|---|---|
| GET /health | None | status, recipes (database row count) |
| GET /filters | None | Real cuisine/category pairs, cuisine, category, difficulty, spice level, supported allergen and price-unit keys. |
| GET /ingredients/{canonical_id} | Exact ID | Ingredient master fields, Part A aliases and x1 rarity statistics. |
| POST /browse | One Q1 or Q3 search, optional filters and optional within_ingredients_text for Q1 | Combine conditions on the server before ranking and slicing. Returns the corresponding Q1 or Q3 page schema. |
| GET /ingredients | Optional term (case-insensitive substring of a name or alias) | Array of canonical_id / canonical_name, sorted by name. Supply canonical_name to Q1; use canonical_id in basket prices. |
| POST /search/ingredients | wanted, min_match (default 1), limit, offset | Search page with IDF score, coverage of recognized wanted ingredients, matched count and recipe share |
| POST /search/filter | Optional cuisine, category, spice_level, difficulty, max_total_minutes, max_cost_usd, min_calories, max_calories, min_rating, want_vegetarian, want_vegan, want_gluten_free, exclude_allergens, limit, offset | Search page with rating, review count, cost, calories and allergens |
| POST /search/text | user_query, limit, offset | Search page with rank and headline. Render escaped text and allow only the supplied bold markers when highlighting. |
| GET /recipes/{recipe_id} | Exact recipe ID, optionally repeat the pantry query parameter with each owned canonical_id | recipe, ingredients in ingredient_number order, steps in step_number order, nutrition, allergens and dietary_audit. The final two fields are arrays of zero or one row. |
| POST /shopping-list | items and optional prices | Unit-specific shopping lines, unresolved source lines, priced_subtotal_usd, total_cost_usd, cost_complete |
| POST /meal-plan | items | requested_servings, nutrition_totals, issues and estimated_recipe_cost_usd |

**Search.** Send omitted optional values or JSON null when a filter is inactive. Q2 false diet flags also leave the filter inactive. Use canonical casing. Valid allergen keys are gluten, milk, egg, fish, shellfish, tree_nuts, sesame, soy, mustard and peanut. Search requests accept limit 1–100 (default 20), and zero-based offset (default 0). A page contains items, limit, offset and next_offset. Continue using next_offset until null. An empty page returns HTTP 200 with an empty array. Query parameters are bound by psycopg. Q1 follows the executable SQL's tie-breaks: IDF sum descending, matched share descending, ingredient count ascending, recipe ID ascending. Q2 uses rating then review count descending, then ID ascending. Q3 ranks by the unrounded score then ID, slices the hits and generates headlines for that page.

~~~json
{"wanted":["Tomato","Paneer","Cardamom"],"min_match":2,"limit":10}
~~~
~~~json
{"cuisine":"Indian","max_total_minutes":90,"max_cost_usd":10,"min_calories":200,"max_calories":600,"spice_level":"Medium","min_rating":4,"want_vegetarian":true,"want_gluten_free":true,"exclude_allergens":["peanut","shellfish"]}
~~~
~~~json
{"user_query":"chicken curry","limit":20,"offset":0}
~~~

**Details and nutrition.** Display the recalculated diet flags. The halal field is a source claim with is_halal_verifiable=false. Show source quantities and audit fields on the detail view. Display placeholder codes as text. Use total_time_minutes for recipe duration. nutrition.per_serving contains calories, protein_g, carbohydrates_g, fat_g, fiber_g, sugar_g, sodium_mg, cholesterol_mg and the four source percentage fields. A linked nutrient row provides the serving profile, anchored by nutrition.calories matching recipes.calories_per_serving. status describes field presence and that calorie comparison. missing_fields and calorie_mismatch can both be present. Missing nutrient totals stay null for that nutrient; conflicting calorie sources produce a null calorie total and an issue with the recipe ID. No nutrients are inferred from ingredient mass. Aggregated percentage fields are sums of source daily-value percentages over selected servings.

**Servings and cost.** Each item carries recipe_id and positive servings to consume. Repeated recipe IDs add together. Shopping quantities scale by requested servings / recipe yield. Monetary fields use USD; estimated_recipe_cost_usd prorates the recipe-level estimate by yield, assuming estimated_cost_usd covers one full recipe. The ingredient basket uses only optional client prices per stated unit. Return null when a complete cost cannot be determined. A priced subtotal covers priced, quantifiable items only. A nominal client test price in the example illustrates this field.

~~~json
{"items":[{"recipe_id":"RCP00001","servings":7},{"recipe_id":"RCP00002","servings":2}],"prices":[{"canonical_id":"ING_ONION","unit":"medium","usd_per_unit":0.5}]}
~~~

For /meal-plan send only items from this example. The resulting nine servings have 4,028 source kcal and a recipe-level estimate of $19.99. On /shopping-list the four medium onions have a $2.00 subtotal at the supplied price. Total basket cost is null. Salt appears under unresolved with raw text “to taste” and quantity null. Keys for the same ingredient may repeat across units. Cleaned quantities unify kg/g in grams and compatible volume units in ml. Keep pieces, medium-size items and cloves in their respective count units. A source row merged across incompatible units stays unresolved; show its raw quantities. Separate source lines of different dimensions retain separate totals. Line totals use cleaned and potentially clipped quantities as supplied by A. Round monetary outputs after aggregating.

**Failure states.** HTTP 422 includes detail describing invalid fields or ranges; HTTP 404 returns detail.unknown_recipe_ids when any requested recipe is absent. Show an unavailable state on database HTTP 503. While loading, keep the previous page or show a loading indicator. The included evidence/http_checks.json records actual requests, status, response excerpts and elapsed time. The OpenAPI snapshot in this package describes every recipe, nutrition, ingredient and audit field, including nullability.



## Combined search and pantry

POST /browse accepts this request. Put limit and offset in search. filters accepts only Q2 criteria. When search supplies wanted, rank by ingredient overlap and apply within_ingredients_text if present. When search supplies user_query, rank by full text. For standalone filter-only requests use POST /search/filter. Read next_offset until null.

~~~json
{"search":{"wanted":["Tomato","Paneer","Cardamom"],"min_match":2,"limit":4,"offset":0},"filters":{"cuisine":"Indian","max_total_minutes":90,"exclude_allergens":["peanut"]},"within_ingredients_text":"curry"}
~~~

Use GET /ingredients?term=all-purpose%20flour to resolve an alias to Wheat Flour. Q1 still uses canonical names as in Part B. GET /recipes/RCP00001?pantry=ING_ONION&pantry=ING_GARLIC returns pantry.owned (two IDs) and pantry.missing (nine IDs) in recipe order. Omitting pantry gives null, meaning the caller has supplied no inventory. The recipe yield and ingredient amounts refer to the full recipe.

From another Python process, run python part_c/client_example.py --base http://127.0.0.1:8503. A browser client can call the same JSON contract:

~~~javascript
const response = await fetch("http://127.0.0.1:8503/search/text", {
  method: "POST",
  headers: {"Content-Type": "application/json"},
  body: JSON.stringify({user_query: "chicken curry", limit: 4})
});
if (!response.ok) throw new Error("Search failed: " + response.status);
const {items, next_offset} = await response.json();
~~~

The default listener and Docker port mappings use loopback. Run the team's checkout on the client machine for local development. A remote client requires a separately hosted, reachable service with access control. CORS config controls browser origins; it supplies no user authentication.
