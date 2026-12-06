SELECT r.recipe_id,
       r.recipe_name,
       r.cuisine,
       r.category,
       r.difficulty,
       r.spice_level,
       r.total_time_minutes,
       r.estimated_cost_usd,
       r.calories_per_serving,
       r.rating,
       r.review_count,
       a.allergens
{filter_source}
ORDER BY r.rating DESC, r.review_count DESC, r.recipe_id
LIMIT %(row_limit)s OFFSET %(offset)s;
