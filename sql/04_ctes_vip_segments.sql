-- =============================================================================
-- Module 2.4 — Subqueries & Modular CTEs (sql/04_ctes_vip_segments.sql)
-- =============================================================================
-- Chains 4 modular, dbt-ready CTEs:
--   delivered_orders -> customer_rfm -> global_benchmarks -> segmented_customers
-- Always filters status = 'delivered' in the very first CTE so cancelled or
-- returned orders never pollute VIP customer spend.
-- Zero nested subqueries deeper than 1 level.
-- =============================================================================

-- Query 1: RFM Customer Segmentation Summary (VIP, Loyal, Standard, At-Risk)
WITH delivered_orders AS (
    -- Filter valid completed orders first to protect downstream spend metrics
    SELECT
        o.order_id,
        o.customer_id,
        o.order_ts,
        SUM(oi.quantity * oi.unit_price * (1 - oi.discount_pct)) AS order_net_spend
    FROM orders o
    JOIN order_items oi ON o.order_id = oi.order_id
    WHERE o.status = 'delivered'
    GROUP BY o.order_id, o.customer_id, o.order_ts
),
customer_rfm AS (
    -- Anchor recency to the dataset horizon (2026-06-30)
    SELECT
        customer_id,
        DATE_DIFF('day', MAX(CAST(order_ts AS DATE)), DATE '2026-06-30') AS recency_days,
        COUNT(*)                                                         AS frequency,
        ROUND(SUM(order_net_spend), 2)                                   AS monetary
    FROM delivered_orders
    GROUP BY customer_id
),
global_benchmarks AS (
    SELECT
        AVG(recency_days) AS avg_recency_days,
        AVG(frequency)    AS avg_frequency,
        AVG(monetary)     AS avg_monetary
    FROM customer_rfm
),
segmented_customers AS (
    SELECT
        r.customer_id,
        r.recency_days,
        r.frequency,
        r.monetary,
        CASE
            WHEN r.recency_days <= b.avg_recency_days
             AND r.frequency    >= b.avg_frequency
             AND r.monetary     >= b.avg_monetary * 1.50
                THEN 'VIP'
            WHEN r.recency_days <= b.avg_recency_days
             AND (r.frequency >= b.avg_frequency OR r.monetary >= b.avg_monetary)
                THEN 'Loyal'
            WHEN r.recency_days > b.avg_recency_days * 1.25
                THEN 'At-Risk'
            ELSE 'Standard'
        END AS rfm_segment
    FROM customer_rfm r
    CROSS JOIN global_benchmarks b
)
SELECT
    rfm_segment,
    COUNT(*)                                                                  AS customer_count,
    ROUND(COUNT(*) * 100.0 / SUM(COUNT(*)) OVER (), 2)                        AS customer_share_pct,
    ROUND(AVG(recency_days), 1)                                               AS avg_recency_days,
    ROUND(AVG(frequency), 2)                                                  AS avg_orders,
    ROUND(AVG(monetary), 2)                                                   AS avg_monetary_usd,
    ROUND(SUM(monetary), 2)                                                   AS total_segment_revenue
FROM segmented_customers
GROUP BY rfm_segment
ORDER BY avg_monetary_usd DESC;

-- Query 2: Verification Check — Sum of 4 segments strictly equals active delivered buyers
WITH delivered_orders AS (
    SELECT
        o.order_id,
        o.customer_id,
        o.order_ts,
        SUM(oi.quantity * oi.unit_price * (1 - oi.discount_pct)) AS order_net_spend
    FROM orders o
    JOIN order_items oi ON o.order_id = oi.order_id
    WHERE o.status = 'delivered'
    GROUP BY o.order_id, o.customer_id, o.order_ts
),
customer_rfm AS (
    SELECT
        customer_id,
        DATE_DIFF('day', MAX(CAST(order_ts AS DATE)), DATE '2026-06-30') AS recency_days,
        COUNT(*)                                                         AS frequency,
        ROUND(SUM(order_net_spend), 2)                                   AS monetary
    FROM delivered_orders
    GROUP BY customer_id
),
global_benchmarks AS (
    SELECT AVG(recency_days) AS avg_recency_days, AVG(frequency) AS avg_frequency, AVG(monetary) AS avg_monetary
    FROM customer_rfm
),
segmented_customers AS (
    SELECT
        r.customer_id,
        CASE
            WHEN r.recency_days <= b.avg_recency_days AND r.frequency >= b.avg_frequency AND r.monetary >= b.avg_monetary * 1.50 THEN 'VIP'
            WHEN r.recency_days <= b.avg_recency_days AND (r.frequency >= b.avg_frequency OR r.monetary >= b.avg_monetary) THEN 'Loyal'
            WHEN r.recency_days > b.avg_recency_days * 1.25 THEN 'At-Risk'
            ELSE 'Standard'
        END AS rfm_segment
    FROM customer_rfm r
    CROSS JOIN global_benchmarks b
)
SELECT
    COUNT(*)                                                                  AS sum_across_segments,
    (SELECT COUNT(DISTINCT customer_id) FROM orders WHERE status = 'delivered') AS total_delivered_buyers,
    COUNT(*) - (SELECT COUNT(DISTINCT customer_id) FROM orders WHERE status = 'delivered') AS discrepancy
FROM segmented_customers;

-- Query 3: Scalar Subquery Comparison (1-level) — Above-Average Revenue Categories
WITH category_sales AS (
    SELECT
        p.category,
        COUNT(DISTINCT o.order_id)                                            AS delivered_orders,
        ROUND(SUM(oi.quantity * oi.unit_price * (1 - oi.discount_pct)), 2)    AS category_net_revenue
    FROM orders o
    JOIN order_items oi ON o.order_id = oi.order_id
    JOIN products    p  ON oi.product_id = p.product_id
    WHERE o.status = 'delivered'
    GROUP BY p.category
)
SELECT
    category,
    delivered_orders,
    category_net_revenue,
    ROUND(category_net_revenue - (SELECT AVG(category_net_revenue) FROM category_sales), 2) AS variance_vs_avg
FROM category_sales
WHERE category_net_revenue > (SELECT AVG(category_net_revenue) FROM category_sales)
ORDER BY category_net_revenue DESC;
