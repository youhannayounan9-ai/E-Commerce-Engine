-- =============================================================================
-- Module 2.2 — Aggregation & Executive KPI Summary (sql/02_kpi_aggregations.sql)
-- =============================================================================
-- Single-pass conditional aggregation (CASE WHEN inside SUM/COUNT) after
-- pre-aggregating order_items to order_id grain so order counts, cancel/return
-- rates, and revenue metrics never suffer 1:N fan-out.
--
-- Watch-outs addressed:
--   * Multiply numerators by 1.0 / CAST(... AS DOUBLE) to avoid integer division
--   * Weighted AOV = SUM(net_rev) / COUNT(delivered orders), never AVG(monthly AOV)
-- =============================================================================

-- Query 1: 18-Row Monthly Executive KPI Table (Jan 2025 – Jun 2026)
WITH order_financials AS (
    SELECT
        oi.order_id,
        SUM(oi.quantity * oi.unit_price)                           AS gross_revenue,
        SUM(oi.quantity * oi.unit_price * (1 - oi.discount_pct))   AS net_revenue,
        SUM(oi.quantity * p.unit_cost)                             AS cogs
    FROM order_items oi
    JOIN products p ON oi.product_id = p.product_id
    GROUP BY oi.order_id
)
SELECT
    STRFTIME(DATE_TRUNC('month', o.order_ts), '%Y-%m')                                AS order_month,
    COUNT(*)                                                                          AS total_orders,
    SUM(CASE WHEN o.status = 'delivered' THEN 1 ELSE 0 END)                           AS delivered_orders,
    ROUND(SUM(f.gross_revenue), 2)                                                    AS gross_revenue,
    ROUND(SUM(f.net_revenue), 2)                                                      AS net_revenue,
    ROUND(SUM(f.gross_revenue - f.net_revenue), 2)                                    AS discount_leakage,
    ROUND(SUM(CASE WHEN o.status = 'delivered' THEN f.net_revenue ELSE 0 END), 2)     AS delivered_net_revenue,
    ROUND(
        SUM(CASE WHEN o.status = 'delivered' THEN f.net_revenue ELSE 0 END) * 1.0
        / NULLIF(SUM(CASE WHEN o.status = 'delivered' THEN 1 ELSE 0 END), 0),
        2
    )                                                                                 AS delivered_aov,
    ROUND(SUM(CASE WHEN o.status = 'cancelled' THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 2) AS cancel_rate_pct,
    ROUND(SUM(CASE WHEN o.status = 'returned'  THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 2) AS return_rate_pct,
    ROUND(
        (SUM(CASE WHEN o.status = 'delivered' THEN f.net_revenue - f.cogs ELSE 0 END) * 100.0)
        / NULLIF(SUM(CASE WHEN o.status = 'delivered' THEN f.net_revenue ELSE 0 END), 0),
        2
    )                                                                                 AS gross_margin_pct
FROM orders o
JOIN order_financials f ON o.order_id = f.order_id
GROUP BY DATE_TRUNC('month', o.order_ts)
ORDER BY order_month;

-- Query 2: Acquisition Channel Performance (filtered with HAVING COUNT(*) >= 100)
WITH order_financials AS (
    SELECT
        oi.order_id,
        SUM(oi.quantity * oi.unit_price)                           AS gross_revenue,
        SUM(oi.quantity * oi.unit_price * (1 - oi.discount_pct))   AS net_revenue,
        SUM(oi.quantity * p.unit_cost)                             AS cogs
    FROM order_items oi
    JOIN products p ON oi.product_id = p.product_id
    GROUP BY oi.order_id
)
SELECT
    c.acquisition_channel,
    COUNT(DISTINCT c.customer_id)                                                     AS active_customers,
    COUNT(*)                                                                          AS total_orders,
    ROUND(SUM(f.gross_revenue), 2)                                                    AS gross_revenue,
    ROUND(SUM(f.net_revenue), 2)                                                      AS net_revenue,
    ROUND(
        SUM(CASE WHEN o.status = 'delivered' THEN f.net_revenue ELSE 0 END) * 1.0
        / NULLIF(SUM(CASE WHEN o.status = 'delivered' THEN 1 ELSE 0 END), 0),
        2
    )                                                                                 AS delivered_aov,
    ROUND(SUM(CASE WHEN o.status = 'cancelled' THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 2) AS cancel_rate_pct,
    ROUND(SUM(CASE WHEN o.status = 'returned'  THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 2) AS return_rate_pct,
    ROUND(
        (SUM(CASE WHEN o.status = 'delivered' THEN f.net_revenue - f.cogs ELSE 0 END) * 100.0)
        / NULLIF(SUM(CASE WHEN o.status = 'delivered' THEN f.net_revenue ELSE 0 END), 0),
        2
    )                                                                                 AS gross_margin_pct
FROM orders o
JOIN customers c        ON o.customer_id = c.customer_id
JOIN order_financials f ON o.order_id = f.order_id
GROUP BY c.acquisition_channel
HAVING COUNT(*) >= 100
ORDER BY net_revenue DESC;

-- Verification Check: Sum of 18 monthly net revenues == single ungrouped SUM() to the exact cent (0.00 diff)
WITH monthly_totals AS (
    SELECT
        DATE_TRUNC('month', o.order_ts)                          AS order_month,
        SUM(oi.quantity * oi.unit_price * (1 - oi.discount_pct)) AS monthly_net_rev
    FROM orders o
    JOIN order_items oi ON o.order_id = oi.order_id
    GROUP BY DATE_TRUNC('month', o.order_ts)
),
ungrouped_total AS (
    SELECT SUM(quantity * unit_price * (1 - discount_pct)) AS global_net_rev
    FROM order_items
)
SELECT
    (SELECT COUNT(*) FROM monthly_totals)                        AS month_rows,
    ROUND((SELECT SUM(monthly_net_rev) FROM monthly_totals), 2)  AS sum_of_months_net_rev,
    ROUND((SELECT global_net_rev FROM ungrouped_total), 2)       AS ungrouped_net_rev,
    ROUND(
        ABS(
            (SELECT SUM(monthly_net_rev) FROM monthly_totals)
            - (SELECT global_net_rev FROM ungrouped_total)
        ),
        2
    )                                                            AS cent_diff;
