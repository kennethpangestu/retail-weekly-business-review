-- Monthly acquisition cohorts: share of each cohort that ordered again in later months.
-- A cohort is the month of a customer's first order. Only identified customers count.
WITH firsts AS (
    SELECT customer_id, substr(first_order_date, 1, 7) AS cohort_month
    FROM dim_customer
),
activity AS (
    SELECT DISTINCT customer_id, substr(invoice_date, 1, 7) AS order_month
    FROM fact_sales_line
    WHERE line_type = 'sale' AND customer_id IS NOT NULL
)
SELECT f.cohort_month,
       (CAST(substr(a.order_month, 1, 4) AS INTEGER) - CAST(substr(f.cohort_month, 1, 4) AS INTEGER)) * 12
     + (CAST(substr(a.order_month, 6, 2) AS INTEGER) - CAST(substr(f.cohort_month, 6, 2) AS INTEGER)) AS months_since_first,
       COUNT(DISTINCT a.customer_id) AS customers
FROM firsts f
JOIN activity a ON a.customer_id = f.customer_id
GROUP BY f.cohort_month, months_since_first
ORDER BY f.cohort_month, months_since_first;
