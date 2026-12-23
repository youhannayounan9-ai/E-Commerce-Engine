SELECT
    order_month,
    total_orders,
    delivered_orders,
    CAST(gross_revenue AS DOUBLE)         AS gross_revenue,
    CAST(net_revenue AS DOUBLE)           AS net_revenue,
    CAST(discount_leakage AS DOUBLE)      AS discount_leakage,
    CAST(delivered_net_revenue AS DOUBLE) AS delivered_net_revenue,
    CAST(delivered_aov AS DOUBLE)         AS delivered_aov,
    CAST(cancel_rate_pct AS DOUBLE)       AS cancel_rate_pct,
    CAST(return_rate_pct AS DOUBLE)       AS return_rate_pct,
    CAST(gross_margin_pct AS DOUBLE)      AS gross_margin_pct
FROM read_parquet('../data/marts/mart_monthly_kpis.parquet')
ORDER BY order_month
