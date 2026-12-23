SELECT
    total_orders,
    delivered_orders,
    CAST(total_net_revenue AS DOUBLE)     AS total_net_revenue,
    CAST(delivered_net_revenue AS DOUBLE) AS delivered_net_revenue,
    CAST(total_paid_revenue AS DOUBLE)    AS total_paid_revenue,
    CAST(weighted_aov AS DOUBLE)          AS weighted_aov
FROM read_parquet('../data/marts/mart_paid_summary.parquet')
