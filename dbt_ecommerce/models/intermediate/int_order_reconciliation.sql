-- Intermediate order-grain reconciliation model ported from sql/03_joins_reconciliation.sql
-- Prevents 1:N x 1:N Cartesian fan-out (+187.57% payment inflation) by pre-aggregating
-- both order_items and payments to order_id grain BEFORE joining to orders.

WITH item_grain AS (
    SELECT
        oi.order_id,
        COUNT(*)                                      AS item_count,
        SUM(oi.quantity)                              AS total_units,
        SUM(oi.gross_line_amount)                     AS gross_revenue,
        SUM(oi.net_line_amount)                       AS net_revenue,
        SUM(oi.quantity * p.unit_cost)                AS cogs
    FROM {{ ref('stg_order_items') }} oi
    JOIN {{ ref('stg_products') }}    p
        ON oi.product_id = p.product_id
    GROUP BY oi.order_id
),
payment_grain AS (
    SELECT
        order_id,
        COUNT(*)                                      AS payment_count,
        SUM(paid_amount)                              AS paid_amount
    FROM {{ ref('stg_payments') }}
    GROUP BY order_id
)
SELECT
    o.order_id,
    o.customer_id,
    o.order_ts,
    o.order_date,
    o.order_month,
    o.status,
    o.is_weekend,
    o.days_since_prev_order,
    i.item_count,
    i.total_units,
    i.gross_revenue,
    i.net_revenue,
    i.gross_revenue - i.net_revenue                   AS discount_leakage,
    i.cogs,
    o.shipping_fee,
    i.net_revenue + o.shipping_fee                    AS expected_order_total,
    p.paid_amount,
    p.payment_count,
    CASE WHEN p.payment_count > 1 THEN TRUE ELSE FALSE END AS is_split_payment,
    ABS((i.net_revenue + o.shipping_fee) - p.paid_amount)  AS reconciliation_diff
FROM {{ ref('stg_orders') }} o
JOIN item_grain    i ON o.order_id = i.order_id
JOIN payment_grain p ON o.order_id = p.order_id
