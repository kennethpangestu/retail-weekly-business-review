-- Products that moved net sales the most versus the same ISO week last year.
-- Parameter :week_start is the Monday of the reporting week (YYYY-MM-DD).

WITH product_week AS (
    SELECT stock_code,
           week_start,
           SUM(CASE WHEN line_type = 'sale' THEN line_value ELSE 0 END)
         + SUM(CASE WHEN line_type = 'cancellation' THEN line_value ELSE 0 END) AS net_sales,
           SUM(CASE WHEN line_type = 'sale' THEN quantity ELSE 0 END)          AS units
    FROM fact_sales_line
    WHERE week_start IN (:week_start, date(:week_start, '-364 days'))
    GROUP BY stock_code, week_start
),
pivoted AS (
    SELECT stock_code,
           SUM(CASE WHEN week_start = :week_start THEN net_sales ELSE 0 END) AS net_sales_cw,
           SUM(CASE WHEN week_start <> :week_start THEN net_sales ELSE 0 END) AS net_sales_ly,
           SUM(CASE WHEN week_start = :week_start THEN units ELSE 0 END)     AS units_cw,
           SUM(CASE WHEN week_start <> :week_start THEN units ELSE 0 END)    AS units_ly
    FROM product_week
    GROUP BY stock_code
)
SELECT p.stock_code,
       d.description,
       ROUND(p.net_sales_cw, 2)                    AS net_sales_cw,
       ROUND(p.net_sales_ly, 2)                    AS net_sales_ly,
       ROUND(p.net_sales_cw - p.net_sales_ly, 2)   AS change,
       p.units_cw,
       p.units_ly,
       CASE WHEN p.net_sales_ly = 0 THEN 'new vs LY' ELSE '' END AS note
FROM pivoted p
JOIN dim_product d ON d.stock_code = p.stock_code
ORDER BY ABS(p.net_sales_cw - p.net_sales_ly) DESC;
