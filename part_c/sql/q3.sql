WITH input AS (
    SELECT %(user_query)s::text AS user_query,
           %(row_limit)s::int AS row_limit
),
query AS (
    SELECT plainto_tsquery('english', user_query) AS tsq
    FROM input
),
hits AS (
    SELECT d.recipe_id,
           ts_rank(to_tsvector('english', d.search_document), q.tsq, 32) AS rank
    FROM recipe_search_document d
    CROSS JOIN query q
    WHERE to_tsvector('english', d.search_document) @@ q.tsq
{eligibility}
    ORDER BY rank DESC, d.recipe_id
    LIMIT (SELECT row_limit FROM input) OFFSET %(offset)s
)
SELECT r.recipe_id,
       r.recipe_name,
       r.cuisine,
       r.category,
       r.total_time_minutes,
       round(h.rank::numeric, 5) AS rank,
       ts_headline('english', d.search_document, q.tsq,
                   'StartSel=<b>, StopSel=</b>, MaxWords=25, MinWords=8') AS headline
FROM hits h
JOIN recipes r                ON r.recipe_id = h.recipe_id
JOIN recipe_search_document d ON d.recipe_id = h.recipe_id
CROSS JOIN query q
ORDER BY h.rank DESC, r.recipe_id;
