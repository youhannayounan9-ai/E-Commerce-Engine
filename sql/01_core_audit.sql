-- =============================================================================
-- Module 2.1 — Core Querying & Initial Data Audit (sql/01_core_audit.sql)
-- =============================================================================
-- Logical SQL execution order reminder:
--   FROM -> WHERE -> SELECT -> ORDER BY -> LIMIT
-- Note: Never reference a SELECT column alias inside WHERE because WHERE is
-- evaluated before SELECT. Always use IS NULL / IS NOT NULL for null checks.
-- =============================================================================

-- Audit 1: Valid order status domain & distinct acquisition channels
SELECT DISTINCT status
FROM orders
ORDER BY status;

SELECT DISTINCT acquisition_channel
FROM customers
ORDER BY acquisition_channel;

-- Audit 2: Date range boundaries (orders & events) + negative/zero price audit
SELECT
    'orders'                    AS table_name,
    COUNT(*)                    AS total_rows,
    MIN(order_ts)               AS min_ts,
    MAX(order_ts)               AS max_ts,
    SUM(CASE WHEN order_ts NOT BETWEEN TIMESTAMP '2025-01-01 00:00:00'
                                   AND TIMESTAMP '2026-06-30 23:59:59'
             THEN 1 ELSE 0 END) AS out_of_range_rows
FROM orders
UNION ALL
SELECT
    'events'                    AS table_name,
    COUNT(*)                    AS total_rows,
    MIN(event_ts)               AS min_ts,
    MAX(event_ts)               AS max_ts,
    SUM(CASE WHEN event_ts NOT BETWEEN TIMESTAMP '2025-01-01 00:00:00'
                                   AND TIMESTAMP '2026-06-30 23:59:59'
             THEN 1 ELSE 0 END) AS out_of_range_rows
FROM events;

-- Confirm zero negative or non-positive prices across products and order_items
SELECT
    'products_bad_price' AS price_check,
    COUNT(*)             AS bad_rows
FROM products
WHERE list_price <= 0 OR unit_cost <= 0 OR unit_cost >= list_price
UNION ALL
SELECT
    'order_items_bad_price',
    COUNT(*)
FROM order_items
WHERE unit_price <= 0 OR quantity <= 0;

-- Audit 3: Top 20 largest delivered/returned line items in the 18-month window
SELECT
    oi.item_id,
    oi.order_id,
    o.status,
    o.order_ts,
    oi.product_id,
    oi.quantity,
    oi.unit_price,
    oi.discount_pct,
    ROUND(oi.quantity * oi.unit_price * (1 - oi.discount_pct), 2) AS net_line_total
FROM order_items oi
JOIN orders o
    ON oi.order_id = o.order_id
WHERE o.status IN ('delivered', 'returned')
  AND o.order_ts BETWEEN TIMESTAMP '2025-01-01 00:00:00' AND TIMESTAMP '2026-06-30 23:59:59'
  AND oi.unit_price > 0
ORDER BY net_line_total DESC, oi.item_id ASC
LIMIT 20;

-- Audit 4: Suspicious & QA/test records (deep discounts > 50% or '%test%' emails)
SELECT
    'high_discount_items (>50%)' AS audit_flag,
    COUNT(*)                     AS flagged_rows,
    MIN(discount_pct)            AS min_val,
    MAX(discount_pct)            AS max_val
FROM order_items
WHERE discount_pct > 0.50
   OR unit_price <= 0;

SELECT
    customer_id,
    signup_date,
    email_raw,
    city_raw,
    acquisition_channel
FROM customers
WHERE LOWER(email_raw) LIKE '%test%'
   OR email_raw IS NULL
ORDER BY customer_id
LIMIT 25;
