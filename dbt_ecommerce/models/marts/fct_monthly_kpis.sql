-- Monthly executive KPI mart ported from sql/02_kpi_aggregations.sql & sql/08_duckdb_marts.sql
-- Reconciles to Stage 02 SQL to the exact penny ($0.00 diff).

WITH monthly_agg AS (
    SELECT
        order_month,
        COUNT(*)                                                                             AS total_orders,
        SUM(CASE WHEN status = 'delivered' THEN 1 ELSE 0 END)                                AS delivered_orders,
        CAST(ROUND(SUM(gross_revenue), 2) AS DECIMAL(14, 2))                                 AS gross_revenue,
        CAST(ROUND(SUM(net_revenue), 2)   AS DECIMAL(14, 2))                                 AS net_revenue,
        CAST(ROUND(SUM(discount_leakage), 2) AS DECIMAL(14, 2))                              AS discount_leakage,
        CAST(
            ROUND(SUM(CASE WHEN status = 'delivered' THEN net_revenue ELSE 0 END), 2)
            AS DECIMAL(14, 2)
        )                                                                                    AS delivered_net_revenue,
        CAST(ROUND(SUM(paid_amount), 2) AS DECIMAL(14, 2))                                   AS paid_revenue,
        CAST(
            ROUND(SUM(CASE WHEN status = 'delivered' THEN paid_amount ELSE 0 END), 2)
            AS DECIMAL(14, 2)
        )                                                                                    AS delivered_paid_revenue,
        CAST(
            ROUND(
                SUM(CASE WHEN status = 'delivered' THEN net_revenue ELSE 0 END) * 1.0
                / NULLIF(SUM(CASE WHEN status = 'delivered' THEN 1 ELSE 0 END), 0),
                2
            ) AS DECIMAL(10, 2)
        )                                                                                    AS delivered_aov,
        CAST(
            ROUND(SUM(CASE WHEN status = 'cancelled' THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 2)
            AS DECIMAL(5, 2)
        )                                                                                    AS cancel_rate_pct,
        CAST(
            ROUND(SUM(CASE WHEN status = 'returned'  THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 2)
            AS DECIMAL(5, 2)
        )                                                                                    AS return_rate_pct,
        CAST(
            ROUND(
                SUM(CASE WHEN status = 'delivered' THEN net_revenue - cogs ELSE 0 END) * 100.0
                / NULLIF(SUM(CASE WHEN status = 'delivered' THEN net_revenue ELSE 0 END), 0),
                2
            ) AS DECIMAL(5, 2)
        )                                                                                    AS gross_margin_pct
    FROM {{ ref('int_order_reconciliation') }}
    GROUP BY order_month
)
SELECT
    order_month,
    total_orders,
    delivered_orders,
    gross_revenue,
    net_revenue,
    discount_leakage,
    delivered_net_revenue,
    paid_revenue,
    delivered_paid_revenue,
    delivered_aov,
    cancel_rate_pct,
    return_rate_pct,
    gross_margin_pct,
    CAST(
        ROUND(
            (delivered_net_revenue - LAG(delivered_net_revenue) OVER (ORDER BY order_month)) * 100.0
            / NULLIF(LAG(delivered_net_revenue) OVER (ORDER BY order_month), 0),
            2
        ) AS DECIMAL(6, 2)
    )                                                                                        AS mom_growth_pct
FROM monthly_agg
ORDER BY order_month
