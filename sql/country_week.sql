-- Net sales by country and week, for the Excel pivot and the Tableau extract.
SELECT f.week_start,
       w.iso_year,
       f.country,
       k.is_domestic,
       ROUND(SUM(f.line_value), 2)                                            AS net_sales,
       COUNT(DISTINCT CASE WHEN f.line_type = 'sale' THEN f.invoice END)     AS orders,
       COUNT(DISTINCT CASE WHEN f.line_type = 'sale' THEN f.customer_id END) AS active_customers
FROM fact_sales_line f
JOIN dim_week w    ON w.week_start = f.week_start
JOIN dim_country k ON k.country = f.country
WHERE w.is_complete = 1
GROUP BY f.week_start, w.iso_year, f.country, k.is_domestic
ORDER BY f.week_start, net_sales DESC;
