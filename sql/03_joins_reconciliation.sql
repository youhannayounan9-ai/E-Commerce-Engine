-- =============================================================================
-- Module 2.3 — Joins & Fan-Out Reconciliation (sql/03_joins_reconciliation.sql)
-- =============================================================================
-- Demonstrates:
--   (a) Anti-join (LEFT JOIN ... WHERE o.order_id IS NULL) for zero-order users
--   (b) Intentional M:N fan-out trap joining order_items (1:N) x payments (1:N)
--       directly vs. pre-aggregating both child tables to order_id grain first
--   (c) Self-join finding distinct pairs of customers in the same city
--
-- Watch-out: Putting right-table filters (e.g. o.status = 'delivered') inside
-- WHERE silently turns a LEFT JOIN into an INNER JOIN — always place them in ON.
-- =============================================================================

-- Query (a): Exact Count & Percentage of Zero-Order Customers (~15% = 3,750 users)
SELECT
    COUNT(*)                                                                AS zero_order_customers,
    (SELECT COUNT(*) FROM customers)                                        AS total_customers,
    ROUND(COUNT(*) * 100.0 / (SELECT COUNT(*) FROM customers), 2)           AS zero_order_pct
FROM customers c
LEFT JOIN orders o
    ON c.customer_id = o.customer_id
WHERE o.order_id IS NULL;

-- Query (b1): Intentional "Broken" Fan-Out Demo vs. Reconciled Ground Truth
-- Joining raw order_items directly to raw payments multiplies rows on the 10%
-- split-payment orders AND inflates payment totals on multi-item orders!
WITH broken_fanout AS (
    SELECT
        'BROKEN (Naive M:N Join)'                                       AS method,
        COUNT(*)                                                        AS result_rows,
        ROUND(SUM(oi.quantity * oi.unit_price * (1 - oi.discount_pct)), 2) AS reported_items_net,
        ROUND(SUM(p.paid_amount), 2)                                    AS reported_payments_sum
    FROM orders o
    JOIN order_items oi ON o.order_id = oi.order_id
    JOIN payments    p  ON o.order_id = p.order_id
),
item_grain AS (
    SELECT
        order_id,
        SUM(quantity * unit_price * (1 - discount_pct)) AS items_net
    FROM order_items
    GROUP BY order_id
),
payment_grain AS (
    SELECT
        order_id,
        SUM(paid_amount) AS payments_total
    FROM payments
    GROUP BY order_id
),
fixed_reconciled AS (
    SELECT
        'FIXED (Pre-Aggregated Order Grain)'            AS method,
        COUNT(*)                                        AS result_rows,
        ROUND(SUM(i.items_net), 2)                      AS reported_items_net,
        ROUND(SUM(p.payments_total), 2)                 AS reported_payments_sum
    FROM orders o
    JOIN item_grain    i ON o.order_id = i.order_id
    JOIN payment_grain p ON o.order_id = p.order_id
)
SELECT
    b.method,
    b.result_rows,
    b.reported_items_net,
    b.reported_payments_sum,
    ROUND((b.reported_items_net - f.reported_items_net) * 100.0 / f.reported_items_net, 2)       AS items_inflation_pct,
    ROUND((b.reported_payments_sum - f.reported_payments_sum) * 100.0 / f.reported_payments_sum, 2) AS payments_inflation_pct
FROM broken_fanout b
CROSS JOIN fixed_reconciled f
UNION ALL
SELECT
    f.method,
    f.result_rows,
    f.reported_items_net,
    f.reported_payments_sum,
    0.00 AS items_inflation_pct,
    0.00 AS payments_inflation_pct
FROM fixed_reconciled f;

-- Query (b2): Strict Order-Grain Reconciliation Assertion (All 120,000 orders)
-- Must return reconciled_orders = 120,000 and orders_with_discrepancy_gt_1c = 0
WITH item_grain AS (
    SELECT
        order_id,
        SUM(quantity * unit_price * (1 - discount_pct)) AS items_total
    FROM order_items
    GROUP BY order_id
),
payment_grain AS (
    SELECT
        order_id,
        SUM(paid_amount) AS payments_total
    FROM payments
    GROUP BY order_id
),
reconciled AS (
    SELECT
        o.order_id,
        i.items_total,
        o.shipping_fee,
        i.items_total + o.shipping_fee                  AS expected_total,
        p.payments_total,
        ABS((i.items_total + o.shipping_fee) - p.payments_total) AS abs_diff
    FROM orders o
    JOIN item_grain    i ON o.order_id = i.order_id
    JOIN payment_grain p ON o.order_id = p.order_id
)
SELECT
    COUNT(*)                                                        AS reconciled_orders,
    SUM(CASE WHEN abs_diff > 0.01 THEN 1 ELSE 0 END)                AS orders_with_discrepancy_gt_1c,
    ROUND(MAX(abs_diff), 4)                                         AS max_abs_diff_usd,
    ROUND(SUM(expected_total), 2)                                   AS total_expected_usd,
    ROUND(SUM(payments_total), 2)                                   AS total_paid_usd
FROM reconciled;

-- Query (c): Self-Join Finding Pairs of Customers in the Same Cleaned City
-- Uses a.customer_id < b.customer_id to avoid self-pairs and mirrored duplicates (A,B vs B,A).
WITH clean_city_sample AS (
    SELECT
        customer_id,
        TRIM(REGEXP_REPLACE(LOWER(city_raw), '\s+', ' ', 'g')) AS city_norm,
        acquisition_channel
    FROM customers
    WHERE customer_id <= 100
)
SELECT
    a.city_norm                 AS shared_city,
    a.customer_id               AS customer_a,
    b.customer_id               AS customer_b,
    a.acquisition_channel       AS channel_a,
    b.acquisition_channel       AS channel_b
FROM clean_city_sample a
JOIN clean_city_sample b
    ON a.city_norm = b.city_norm
   AND a.customer_id < b.customer_id
ORDER BY shared_city, customer_a, customer_b
LIMIT 20;
