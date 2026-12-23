-- =============================================================================
-- Master Verification Script: sql/00_data_quality_tests.sql (DuckDB)
-- =============================================================================
-- Every test below is a failure-catcher: passing means bad_rows = 0 for all
-- 4 assertion tests (PK uniqueness, pricing/discount bounds, FK integrity,
-- and exact order-level revenue reconciliation against split payments).
-- =============================================================================

-- Test 1: Primary key uniqueness on orders & customers
SELECT 'FAIL: duplicate order_id' AS status, COUNT(*) AS bad_rows
FROM (SELECT order_id FROM orders GROUP BY order_id HAVING COUNT(*) > 1)
UNION ALL
SELECT 'FAIL: duplicate customer_id', COUNT(*)
FROM (SELECT customer_id FROM customers GROUP BY customer_id HAVING COUNT(*) > 1)

-- Test 2: Zero negative prices or invalid discounts
UNION ALL
SELECT 'FAIL: invalid item pricing', COUNT(*)
FROM order_items
WHERE unit_price <= 0 OR quantity <= 0 OR discount_pct < 0 OR discount_pct > 1

-- Test 3: Orphan foreign key check (every order belongs to a real customer)
UNION ALL
SELECT 'FAIL: orphan order customer_id', COUNT(*)
FROM orders o
LEFT JOIN customers c ON o.customer_id = c.customer_id
WHERE c.customer_id IS NULL

-- Test 4: Exact revenue reconciliation (items + shipping == payments)
UNION ALL
SELECT 'FAIL: revenue mismatch > $0.01', COUNT(*)
FROM (
    WITH item_tot AS (
        SELECT order_id, SUM(quantity * unit_price * (1 - discount_pct)) AS items_net
        FROM order_items
        GROUP BY order_id
    ),
    pay_tot AS (
        SELECT order_id, SUM(paid_amount) AS paid_sum
        FROM payments
        GROUP BY order_id
    )
    SELECT o.order_id
    FROM orders o
    JOIN item_tot i ON o.order_id = i.order_id
    JOIN pay_tot  p ON o.order_id = p.order_id
    WHERE o.status = 'delivered'
      AND ABS((i.items_net + o.shipping_fee) - p.paid_sum) > 0.01
);
