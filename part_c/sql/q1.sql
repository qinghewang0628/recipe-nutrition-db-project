WITH input AS (
    SELECT %(wanted)s::text[] AS wanted,
           %(min_match)s::int AS min_match,
           %(row_limit)s::int AS row_limit
),
wanted AS (
    SELECT m.canonical_id,
           m.canonical_name,
           s.idf
    FROM ingredient_master m
    JOIN ingredient_stats  s USING (canonical_id)
    CROSS JOIN input       p
    WHERE m.canonical_name = ANY (p.wanted)
),
matched AS (


    SELECT i.recipe_id, w.canonical_id, w.idf
    FROM ingredients i
    JOIN wanted w USING (canonical_id)
    GROUP BY i.recipe_id, w.canonical_id, w.idf
),
scored AS (
    SELECT m.recipe_id,
           count(*)                                   AS matched_ingredients,
           sum(m.idf)                                 AS weighted_score,
           sum(m.idf) / NULLIF((SELECT sum(idf) FROM wanted), 0) AS coverage
    FROM matched m
    GROUP BY m.recipe_id
    HAVING count(*) >= (SELECT min_match FROM input)
)
SELECT r.recipe_id,
       r.recipe_name,
       r.cuisine,
       r.category,
       r.total_time_minutes,
       r.calories_per_serving,
       s.matched_ingredients,
       r.ingredient_count,
       round(s.matched_ingredients::numeric / r.ingredient_count, 3) AS matched_share,
       round(s.weighted_score, 3) AS weighted_score,
       round(s.coverage, 3)       AS coverage
FROM scored s
JOIN recipes r USING (recipe_id)
{eligibility}
ORDER BY s.weighted_score DESC,
         s.matched_ingredients::numeric / r.ingredient_count DESC,
         r.ingredient_count,
         r.recipe_id
LIMIT (SELECT row_limit FROM input) OFFSET %(offset)s;
