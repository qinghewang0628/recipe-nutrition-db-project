FROM recipes r
JOIN recipe_allergens a USING (recipe_id)

CROSS JOIN (
    SELECT %(cuisine)s::text AS cuisine,
           %(category)s::text AS category,
           %(max_total_minutes)s::int AS max_total_minutes,
           %(max_cost_usd)s::numeric AS max_cost_usd,
           %(min_calories)s::int AS min_calories,
           %(max_calories)s::int AS max_calories,
           %(spice_level)s::text AS spice_level,
           %(difficulty)s::text AS difficulty,
           %(min_rating)s::numeric AS min_rating,
           %(want_vegetarian)s::boolean AS want_vegetarian,
           %(want_vegan)s::boolean AS want_vegan,
           %(want_gluten_free)s::boolean AS want_gluten_free,
           %(exclude_allergens)s::text[] AS exclude_allergens
) p
WHERE (p.cuisine           IS NULL OR r.cuisine       =  p.cuisine)
  AND (p.category          IS NULL OR r.category      =  p.category)
  AND (p.spice_level       IS NULL OR r.spice_level   =  p.spice_level)
  AND (p.difficulty        IS NULL OR r.difficulty    =  p.difficulty)
  AND (p.max_total_minutes IS NULL OR r.total_time_minutes <= p.max_total_minutes)
  AND (p.max_cost_usd      IS NULL OR r.estimated_cost_usd <= p.max_cost_usd)
  AND (p.min_calories      IS NULL OR r.calories_per_serving >= p.min_calories)
  AND (p.max_calories      IS NULL OR r.calories_per_serving <= p.max_calories)
  AND (p.min_rating        IS NULL OR r.rating               >= p.min_rating)
  AND (p.want_vegetarian   IS NOT TRUE OR r.is_vegetarian)
  AND (p.want_vegan        IS NOT TRUE OR r.is_vegan)
  AND (p.want_gluten_free  IS NOT TRUE OR r.is_gluten_free)
  AND NOT EXISTS (
        SELECT 1
        FROM unnest(COALESCE(p.exclude_allergens, ARRAY[]::text[])) AS x (tag)
        WHERE CASE x.tag
                  WHEN 'gluten'    THEN a.has_gluten
                  WHEN 'milk'      THEN a.has_milk
                  WHEN 'egg'       THEN a.has_egg
                  WHEN 'fish'      THEN a.has_fish
                  WHEN 'shellfish' THEN a.has_shellfish
                  WHEN 'tree_nuts' THEN a.has_tree_nuts
                  WHEN 'sesame'    THEN a.has_sesame
                  WHEN 'soy'       THEN a.has_soy
                  WHEN 'mustard'   THEN a.has_mustard
                  WHEN 'peanut'    THEN a.has_peanut
                  ELSE false
              END
      )

  AND (
    (%(min_protein_g)s::numeric IS NULL AND %(max_protein_g)s::numeric IS NULL
     AND %(min_fat_g)s::numeric IS NULL AND %(max_fat_g)s::numeric IS NULL)
    OR EXISTS (
      SELECT 1 FROM nutrition n WHERE n.recipe_id = r.recipe_id
        AND (%(min_protein_g)s::numeric IS NULL OR n.protein_g >= %(min_protein_g)s)
        AND (%(max_protein_g)s::numeric IS NULL OR n.protein_g <= %(max_protein_g)s)
        AND (%(min_fat_g)s::numeric IS NULL OR n.fat_g >= %(min_fat_g)s)
        AND (%(max_fat_g)s::numeric IS NULL OR n.fat_g <= %(max_fat_g)s)
    )
  )
