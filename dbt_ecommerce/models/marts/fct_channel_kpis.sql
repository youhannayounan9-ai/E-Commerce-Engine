-- Acquisition channel KPI mart (preserves full revenue reconciliation while flagging major channels >= 100 orders)

SELECT
    c.acquisition_channel,
    COUNT(DISTINCT r.customer_id)                                                            AS active_customers,
    COUNT(*)                                                                                 AS total_orders,
    SUM(CASE WHEN r.status = 'delivered' THEN 1 ELSE 0 END)                                  AS delivered_orders,
    CAST(ROUND(SUM(r.gross_revenue), 2) AS DECIMAL(14, 2))                                   AS gross_revenue,
    CAST(ROUND(SUM(r.net_revenue), 2)   AS DECIMAL(14, 2))                                   AS net_revenue,
    CAST(
        ROUND(SUM(CASE WHEN r.status = 'delivered' THEN r.net_revenue ELSE 0 END), 2)
        AS DECIMAL(14, 2)
    )                                                                                        AS delivered_net_revenue,
    CAST(ROUND(SUM(r.paid_amount), 2) AS DECIMAL(14, 2))                                     AS paid_revenue,
    CAST(
        ROUND(
            SUM(CASE WHEN r.status = 'delivered' THEN r.net_revenue ELSE 0 END) * 1.0
            / NULLIF(SUM(CASE WHEN r.status = 'delivered' THEN 1 ELSE 0 END), 0),
            2
        ) AS DECIMAL(10, 2)
    )                                                                                        AS delivered_aov,
    CAST(
        ROUND(SUM(CASE WHEN r.status = 'cancelled' THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 2)
        AS DECIMAL(5, 2)
    )                                                                                        AS cancel_rate_pct,
    CAST(
        ROUND(SUM(CASE WHEN r.status = 'returned'  THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 2)
        AS DECIMAL(5, 2)
    )                                                                                        AS return_rate_pct,
    CAST(
        ROUND(
            SUM(CASE WHEN r.status = 'delivered' THEN r.net_revenue - r.cogs ELSE 0 END) * 100.0
            / NULLIF(SUM(CASE WHEN r.status = 'delivered' THEN r.net_revenue ELSE 0 END), 0),
            2
        ) AS DECIMAL(5, 2)
    )                                                                                        AS gross_margin_pct,
    CASE WHEN COUNT(*) >= 100 THEN TRUE ELSE FALSE END                                       AS is_major_channel
FROM {{ ref('int_order_reconciliation') }} r
JOIN {{ ref('stg_customers') }}            c
    ON r.customer_id = c.customer_id
GROUP BY c.acquisition_channel
ORDER BY delivered_net_revenue DESC
