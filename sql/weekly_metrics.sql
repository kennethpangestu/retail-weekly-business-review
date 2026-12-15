-- Weekly business review metrics.
-- v_weekly_metrics: one row per ISO week with the raw counts and sums.
--                   Large orders are invoices of 5,000 GBP or more (wholesale-size, about
--                   15% of sales); core sales = gross sales without them.
-- v_weekly_wbr:     adds ratios plus week-over-week (WoW) and year-over-year (YoY) changes.
--                   YoY compares to the same ISO week one year earlier (364 days back),
--                   the usual retail convention, so both weeks have the same weekday mix.

DROP VIEW IF EXISTS v_weekly_metrics;
CREATE VIEW v_weekly_metrics AS
WITH cust_week AS (
    SELECT DISTINCT customer_id, week_start
    FROM fact_sales_line
    WHERE line_type = 'sale' AND customer_id IS NOT NULL
),
cust_week_type AS (
    -- New or reactivated = no order in the previous 39 weeks (273 days).
    -- 39 weeks is the longest lookback the data allows for Q4 2010, so Q4 YoY
    -- uses the same definition in both years (see docs/decisions.md).
    SELECT customer_id,
           week_start,
           CASE WHEN prev_week IS NULL
                  OR julianday(week_start) - julianday(prev_week) > 273
                THEN 'new_reactivated' ELSE 'retained' END AS customer_type
    FROM (SELECT customer_id, week_start,
                 LAG(week_start) OVER (PARTITION BY customer_id ORDER BY week_start) AS prev_week
          FROM cust_week)
),
invoice_totals AS (
    SELECT invoice, SUM(line_value) AS invoice_value
    FROM fact_sales_line
    WHERE line_type = 'sale'
    GROUP BY invoice
),
sales AS (
    SELECT f.*,
           COALESCE(t.customer_type, 'guest') AS customer_type,
           CASE WHEN c.first_order_week = f.week_start THEN 1 ELSE 0 END AS is_first_order_week,
           CASE WHEN i.invoice_value >= 5000 THEN 1 ELSE 0 END AS is_large_order  -- wholesale-size orders
    FROM fact_sales_line f
    LEFT JOIN cust_week_type t ON t.customer_id = f.customer_id AND t.week_start = f.week_start
    LEFT JOIN dim_customer c   ON c.customer_id = f.customer_id
    JOIN invoice_totals i      ON i.invoice = f.invoice
    WHERE f.line_type = 'sale'
),
sales_week AS (
    SELECT week_start,
           SUM(line_value)                                                         AS gross_sales,
           COUNT(DISTINCT invoice)                                                 AS orders,
           SUM(quantity)                                                           AS units,
           COUNT(DISTINCT customer_id)                                             AS active_customers,
           COUNT(DISTINCT CASE WHEN customer_type = 'new_reactivated' THEN customer_id END) AS new_reactivated_customers,
           COUNT(DISTINCT CASE WHEN is_first_order_week = 1 THEN customer_id END)  AS first_time_customers,
           SUM(CASE WHEN customer_type = 'new_reactivated' THEN line_value ELSE 0 END) AS new_reactivated_sales,
           SUM(CASE WHEN customer_type = 'retained' THEN line_value ELSE 0 END)    AS retained_sales,
           SUM(CASE WHEN customer_type = 'guest' THEN line_value ELSE 0 END)       AS guest_sales,
           SUM(CASE WHEN country <> 'United Kingdom' THEN line_value ELSE 0 END)   AS international_sales,
           SUM(CASE WHEN is_large_order = 1 THEN line_value ELSE 0 END)            AS large_order_sales,
           COUNT(DISTINCT CASE WHEN is_large_order = 1 THEN invoice END)           AS large_orders
    FROM sales
    GROUP BY week_start
),
cancel_week AS (
    SELECT week_start,
           -SUM(line_value)          AS cancelled_value,   -- stored as a positive number
           COUNT(DISTINCT invoice)   AS cancellation_invoices
    FROM fact_sales_line
    WHERE line_type = 'cancellation'
    GROUP BY week_start
)
SELECT w.week_start,
       w.week_end,
       w.week_label,
       w.iso_year,
       w.iso_week,
       w.trading_days,
       w.is_complete,
       w.is_short_week,
       w.lookback_complete,
       ROUND(COALESCE(s.gross_sales, 0), 2)                                  AS gross_sales,
       ROUND(COALESCE(c.cancelled_value, 0), 2)                              AS cancelled_value,
       ROUND(COALESCE(s.gross_sales, 0) - COALESCE(c.cancelled_value, 0), 2) AS net_sales,
       ROUND(COALESCE(s.gross_sales, 0) - COALESCE(s.large_order_sales, 0), 2) AS core_sales,
       ROUND(COALESCE(s.large_order_sales, 0), 2)                            AS large_order_sales,
       COALESCE(s.large_orders, 0)                                           AS large_orders,
       COALESCE(s.orders, 0)                                                 AS orders,
       COALESCE(s.units, 0)                                                  AS units,
       COALESCE(s.active_customers, 0)                                       AS active_customers,
       COALESCE(s.new_reactivated_customers, 0)                              AS new_reactivated_customers,
       COALESCE(s.active_customers, 0) - COALESCE(s.new_reactivated_customers, 0) AS retained_customers,
       COALESCE(s.first_time_customers, 0)                                   AS first_time_customers,
       ROUND(COALESCE(s.new_reactivated_sales, 0), 2)                        AS new_reactivated_sales,
       ROUND(COALESCE(s.retained_sales, 0), 2)                               AS retained_sales,
       ROUND(COALESCE(s.guest_sales, 0), 2)                                  AS guest_sales,
       ROUND(COALESCE(s.international_sales, 0), 2)                          AS international_sales,
       COALESCE(c.cancellation_invoices, 0)                                  AS cancellation_invoices
FROM dim_week w
LEFT JOIN sales_week s  ON s.week_start = w.week_start
LEFT JOIN cancel_week c ON c.week_start = w.week_start;


DROP VIEW IF EXISTS v_weekly_wbr;
CREATE VIEW v_weekly_wbr AS
WITH m AS (
    SELECT *,
           gross_sales * 1.0 / NULLIF(orders, 0)              AS aov,
           units * 1.0 / NULLIF(orders, 0)                    AS units_per_order,
           gross_sales * 1.0 / NULLIF(units, 0)               AS avg_unit_price,
           cancelled_value * 1.0 / NULLIF(gross_sales, 0)     AS cancel_rate,
           international_sales * 1.0 / NULLIF(gross_sales, 0) AS international_share,
           guest_sales * 1.0 / NULLIF(gross_sales, 0)         AS guest_share,
           orders * 1.0 / NULLIF(active_customers, 0)         AS orders_per_customer,
           large_order_sales * 1.0 / NULLIF(gross_sales, 0)   AS large_order_share
    FROM v_weekly_metrics
)
SELECT cur.*,
       -- trailing four weeks (this week and the three before it)
       SUM(cur.net_sales) OVER (ORDER BY cur.week_start ROWS BETWEEN 3 PRECEDING AND CURRENT ROW) AS net_sales_t4w,
       -- week over week
       prev.net_sales                                                    AS net_sales_prev_week,
       cur.net_sales / NULLIF(prev.net_sales, 0) - 1                     AS net_sales_wow,
       cur.orders * 1.0 / NULLIF(prev.orders, 0) - 1                     AS orders_wow,
       cur.aov / NULLIF(prev.aov, 0) - 1                                 AS aov_wow,
       cur.active_customers * 1.0 / NULLIF(prev.active_customers, 0) - 1 AS active_customers_wow,
       -- year over year (same ISO week last year)
       ly.net_sales                                                      AS net_sales_ly,
       ly.orders                                                         AS orders_ly,
       ly.aov                                                            AS aov_ly,
       ly.active_customers                                               AS active_customers_ly,
       ly.core_sales                                                     AS core_sales_ly,
       CASE WHEN ly.lookback_complete = 1 THEN ly.new_reactivated_customers END AS new_reactivated_customers_ly,
       ly.cancel_rate                                                    AS cancel_rate_ly,
       ly.international_share                                            AS international_share_ly,
       cur.net_sales / NULLIF(ly.net_sales, 0) - 1                       AS net_sales_yoy,
       cur.orders * 1.0 / NULLIF(ly.orders, 0) - 1                       AS orders_yoy,
       cur.aov / NULLIF(ly.aov, 0) - 1                                   AS aov_yoy,
       cur.active_customers * 1.0 / NULLIF(ly.active_customers, 0) - 1   AS active_customers_yoy,
       cur.core_sales / NULLIF(ly.core_sales, 0) - 1                     AS core_sales_yoy,
       -- only comparable when last year's week had the full 39-week lookback
       CASE WHEN ly.lookback_complete = 1
            THEN cur.new_reactivated_customers * 1.0 / NULLIF(ly.new_reactivated_customers, 0) - 1
       END                                                               AS new_reactivated_customers_yoy,
       (cur.cancel_rate - ly.cancel_rate) * 10000                        AS cancel_rate_yoy_bps
FROM m cur
LEFT JOIN m prev ON prev.week_start = date(cur.week_start, '-7 days')
LEFT JOIN m ly   ON ly.week_start   = date(cur.week_start, '-364 days')
ORDER BY cur.week_start;
