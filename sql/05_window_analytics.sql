-- =============================================================================
-- Module 2.5 — Window Functions (sql/05_window_analytics.sql)
-- =============================================================================
-- Covers:
--   (a) Top-3 products per category using QUALIFY + ROW_NUMBER / RANK / DENSE_RANK
--   (b) Daily revenue on a complete calendar spine with 7-day moving average
--       (ROWS BETWEEN 6 PRECEDING AND CURRENT ROW) & cumulative YTD revenue
--   (c) Month-over-Month (MoM) revenue growth % using LAG() (NULL first month)
--   (d) Repeat-buyer inter-order gap analysis using LAG()
--
-- Watch-out: Always build rolling ROWS frames on a complete calendar spine so
-- missing calendar days never distort "6 PRECEDING" into >7 calendar days.
-- =============================================================================

-- Output (a1): Top-3 Products per Category (exact 3 x 8 categories = 24 rows)
-- Compares ROW_NUMBER(), RANK(), and DENSE_RANK() side-by-side and filters with QUALIFY.
WITH product_sales AS (
    SELECT
        p.category,
        p.product_id,
        p.product_name,
        SUM(oi.quantity)                                                   AS units_sold,
        ROUND(SUM(oi.quantity * oi.unit_price * (1 - oi.discount_pct)), 2) AS net_revenue
    FROM orders o
    JOIN order_items oi ON o.order_id = oi.order_id
    JOIN products    p  ON oi.product_id = p.product_id
    WHERE o.status = 'delivered'
    GROUP BY p.category, p.product_id, p.product_name
)
SELECT
    category,
    product_id,
    product_name,
    units_sold,
    net_revenue,
    ROW_NUMBER() OVER (PARTITION BY category ORDER BY net_revenue DESC, product_id ASC) AS rn,
    RANK()       OVER (PARTITION BY category ORDER BY net_revenue DESC)                 AS rnk,
    DENSE_RANK() OVER (PARTITION BY category ORDER BY net_revenue DESC)                 AS dense_rnk
FROM product_sales
QUALIFY ROW_NUMBER() OVER (PARTITION BY category ORDER BY net_revenue DESC, product_id ASC) <= 3
ORDER BY category, rn;

-- Output (a2): Side-by-Side Tie Behavior Demo (ROW_NUMBER vs RANK vs DENSE_RANK on integer units_sold ties)
WITH sku_units AS (
    SELECT
        p.category,
        p.product_id,
        p.product_name,
        SUM(oi.quantity) AS units_sold
    FROM orders o
    JOIN order_items oi ON o.order_id = oi.order_id
    JOIN products    p  ON oi.product_id = p.product_id
    WHERE o.status = 'delivered'
    GROUP BY p.category, p.product_id, p.product_name
),
ranked_ties AS (
    SELECT
        category,
        product_id,
        product_name,
        units_sold,
        ROW_NUMBER() OVER (PARTITION BY category ORDER BY units_sold DESC, product_id ASC) AS rn,
        RANK()       OVER (PARTITION BY category ORDER BY units_sold DESC)                 AS rnk,
        DENSE_RANK() OVER (PARTITION BY category ORDER BY units_sold DESC)                 AS dense_rnk,
        COUNT(*)     OVER (PARTITION BY category, units_sold)                              AS tie_group_size
    FROM sku_units
)
SELECT
    category,
    product_id,
    product_name,
    units_sold,
    rn,
    rnk,
    dense_rnk
FROM ranked_ties
WHERE tie_group_size > 1
ORDER BY category, rn
LIMIT 15;

-- Output (b): Daily Delivered Revenue on Complete Calendar Spine (7-Day Moving Avg & Cumulative YTD)
WITH calendar_spine AS (
    SELECT CAST(d AS DATE) AS cal_date
    FROM generate_series(DATE '2025-01-01', DATE '2026-06-30', INTERVAL 1 DAY) AS t(d)
),
daily_rev AS (
    SELECT
        CAST(o.order_ts AS DATE)                                           AS order_date,
        COUNT(DISTINCT o.order_id)                                         AS delivered_orders,
        ROUND(SUM(oi.quantity * oi.unit_price * (1 - oi.discount_pct)), 2) AS daily_net_revenue
    FROM orders o
    JOIN order_items oi ON o.order_id = oi.order_id
    WHERE o.status = 'delivered'
    GROUP BY CAST(o.order_ts AS DATE)
),
daily_series AS (
    SELECT
        cs.cal_date,
        EXTRACT(YEAR FROM cs.cal_date)                                     AS rev_year,
        COALESCE(dr.delivered_orders, 0)                                   AS delivered_orders,
        COALESCE(dr.daily_net_revenue, 0.00)                               AS daily_net_revenue
    FROM calendar_spine cs
    LEFT JOIN daily_rev dr ON cs.cal_date = dr.order_date
),
windowed_daily AS (
    SELECT
        cal_date,
        rev_year,
        delivered_orders,
        daily_net_revenue,
        ROUND(
            SUM(daily_net_revenue) OVER (
                ORDER BY cal_date
                ROWS BETWEEN 6 PRECEDING AND CURRENT ROW
            ),
            2
        ) AS rolling_7d_revenue,
        ROUND(
            AVG(daily_net_revenue) OVER (
                ORDER BY cal_date
                ROWS BETWEEN 6 PRECEDING AND CURRENT ROW
            ),
            2
        ) AS moving_avg_7d,
        ROUND(
            SUM(daily_net_revenue) OVER (
                PARTITION BY rev_year
                ORDER BY cal_date
                ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
            ),
            2
        ) AS cumulative_ytd_revenue
    FROM daily_series
)
-- Show final 14 days of each year-period (2025 year-end & 2026 horizon)
SELECT *
FROM windowed_daily
WHERE cal_date IN (DATE '2025-01-01', DATE '2025-01-07', DATE '2025-11-28', DATE '2025-12-31', DATE '2026-01-01', DATE '2026-06-30')
ORDER BY cal_date;

-- Verification Check (b): Final-day cumulative YTD strictly matches total annual delivered revenue
WITH calendar_spine AS (
    SELECT CAST(d AS DATE) AS cal_date
    FROM generate_series(DATE '2025-01-01', DATE '2026-06-30', INTERVAL 1 DAY) AS t(d)
),
daily_rev AS (
    SELECT
        CAST(o.order_ts AS DATE) AS order_date,
        SUM(oi.quantity * oi.unit_price * (1 - oi.discount_pct)) AS daily_net_revenue
    FROM orders o
    JOIN order_items oi ON o.order_id = oi.order_id
    WHERE o.status = 'delivered'
    GROUP BY CAST(o.order_ts AS DATE)
),
ytd_calc AS (
    SELECT
        cs.cal_date,
        EXTRACT(YEAR FROM cs.cal_date) AS rev_year,
        SUM(COALESCE(dr.daily_net_revenue, 0)) OVER (
            PARTITION BY EXTRACT(YEAR FROM cs.cal_date)
            ORDER BY cs.cal_date
            ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
        ) AS cumulative_ytd
    FROM calendar_spine cs
    LEFT JOIN daily_rev dr ON cs.cal_date = dr.order_date
),
annual_totals AS (
    SELECT
        EXTRACT(YEAR FROM o.order_ts) AS rev_year,
        SUM(oi.quantity * oi.unit_price * (1 - oi.discount_pct)) AS annual_delivered_rev
    FROM orders o
    JOIN order_items oi ON o.order_id = oi.order_id
    WHERE o.status = 'delivered'
    GROUP BY EXTRACT(YEAR FROM o.order_ts)
)
SELECT
    y.rev_year,
    y.cal_date                                                    AS final_day,
    ROUND(y.cumulative_ytd, 2)                                    AS final_day_running_total,
    ROUND(a.annual_delivered_rev, 2)                              AS direct_annual_total,
    ROUND(ABS(y.cumulative_ytd - a.annual_delivered_rev), 2)      AS diff_usd
FROM ytd_calc y
JOIN annual_totals a ON y.rev_year = a.rev_year
WHERE y.cal_date IN (DATE '2025-12-31', DATE '2026-06-30')
ORDER BY y.rev_year;

-- Output (c): Month-over-Month (MoM) Delivered Revenue Growth % using LAG()
-- First month's MoM growth is NULL (safe NULLIF guard against divide-by-zero).
WITH monthly_rev AS (
    SELECT
        DATE_TRUNC('month', o.order_ts)                                    AS order_month_dt,
        STRFTIME(DATE_TRUNC('month', o.order_ts), '%Y-%m')                 AS order_month,
        COUNT(DISTINCT o.order_id)                                         AS delivered_orders,
        ROUND(SUM(oi.quantity * oi.unit_price * (1 - oi.discount_pct)), 2) AS net_revenue
    FROM orders o
    JOIN order_items oi ON o.order_id = oi.order_id
    WHERE o.status = 'delivered'
    GROUP BY DATE_TRUNC('month', o.order_ts)
),
with_lag AS (
    SELECT
        order_month,
        delivered_orders,
        net_revenue,
        LAG(net_revenue) OVER (ORDER BY order_month_dt) AS prev_month_revenue
    FROM monthly_rev
)
SELECT
    order_month,
    delivered_orders,
    net_revenue,
    prev_month_revenue,
    ROUND((net_revenue - prev_month_revenue) * 100.0 / NULLIF(prev_month_revenue, 0), 2) AS mom_growth_pct
FROM with_lag
ORDER BY order_month;

-- Output (d): Repeat-Buyer Gap Analysis using LAG()
WITH customer_gaps AS (
    SELECT
        customer_id,
        order_id,
        order_ts,
        LAG(order_ts) OVER (PARTITION BY customer_id ORDER BY order_ts, order_id) AS prev_order_ts,
        DATE_DIFF(
            'day',
            LAG(order_ts) OVER (PARTITION BY customer_id ORDER BY order_ts, order_id),
            order_ts
        ) AS days_between_orders
    FROM orders
    WHERE status = 'delivered'
)
SELECT
    CASE
        WHEN days_between_orders <= 7   THEN '01. 0–7 days'
        WHEN days_between_orders <= 30  THEN '02. 8–30 days'
        WHEN days_between_orders <= 60  THEN '03. 31–60 days'
        WHEN days_between_orders <= 90  THEN '04. 61–90 days'
        WHEN days_between_orders <= 180 THEN '05. 91–180 days'
        ELSE '06. 181+ days'
    END                                                                    AS repeat_gap_bucket,
    COUNT(*)                                                               AS repeat_order_count,
    ROUND(COUNT(*) * 100.0 / SUM(COUNT(*)) OVER (), 2)                     AS share_pct,
    ROUND(AVG(days_between_orders), 1)                                     AS avg_days_in_bucket,
    MEDIAN(days_between_orders)                                            AS median_days_in_bucket
FROM customer_gaps
WHERE days_between_orders IS NOT NULL
GROUP BY repeat_gap_bucket
ORDER BY repeat_gap_bucket;
