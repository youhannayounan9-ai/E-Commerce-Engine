-- Order-grain analytical fact table feeding downstream KPIs and MetricFlow semantic models

SELECT
    r.order_id,
    r.customer_id,
    r.order_ts,
    r.order_date,
    r.order_month,
    r.status,
    CASE WHEN r.status = 'delivered' THEN 1 ELSE 0 END                          AS is_delivered,
    CASE WHEN r.status = 'cancelled' THEN 1 ELSE 0 END                          AS is_cancelled,
    CASE WHEN r.status = 'returned'  THEN 1 ELSE 0 END                          AS is_returned,
    r.is_weekend,
    r.is_split_payment,
    c.acquisition_channel,
    c.city_clean,
    c.state_clean,
    r.item_count,
    r.total_units,
    CAST(ROUND(r.gross_revenue, 2) AS DECIMAL(14, 2))                           AS gross_revenue,
    CAST(ROUND(r.net_revenue, 2) AS DECIMAL(14, 2))                             AS net_revenue,
    CAST(ROUND(r.discount_leakage, 2) AS DECIMAL(14, 2))                        AS discount_leakage,
    CAST(ROUND(r.cogs, 2) AS DECIMAL(14, 2))                                    AS cogs,
    r.shipping_fee,
    CAST(r.paid_amount AS DECIMAL(14, 2))                                       AS paid_revenue,
    CAST(
        ROUND(CASE WHEN r.status = 'delivered' THEN r.net_revenue ELSE 0 END, 2)
        AS DECIMAL(14, 2)
    )                                                                           AS delivered_net_revenue,
    CAST(
        CASE WHEN r.status = 'delivered' THEN r.paid_amount ELSE 0 END
        AS DECIMAL(14, 2)
    )                                                                           AS delivered_paid_revenue
FROM {{ ref('int_order_reconciliation') }} r
JOIN {{ ref('stg_customers') }}            c
    ON r.customer_id = c.customer_id
