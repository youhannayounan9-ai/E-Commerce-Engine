-- =============================================================================
-- Module 2.7 — Advanced Analyst Patterns (sql/07_advanced_patterns.sql)
-- =============================================================================
-- Solves the 4 flagship product & e-commerce analytics questions in pure SQL:
--   1. 4-Step Clickstream Conversion Funnel with step-to-step % (view -> purchase)
--   2. Month-0 to Month-6 Customer Retention Cohort Matrix
--   3. 30-Minute Idle-Gap Clickstream Sessionization (gaps-and-islands with LAG)
--   4. Top-10 Co-Purchased Product Category Pairs (Market Basket self-join `<`)
-- =============================================================================

-- Pattern 1: 4-Step Clickstream Conversion Funnel (Distinct Users & Step-to-Step %)
WITH user_funnel_stages AS (
    SELECT
        customer_id,
        MIN(CASE WHEN event_type = 'view'        THEN event_ts END) AS view_ts,
        MIN(CASE WHEN event_type = 'add_to_cart' THEN event_ts END) AS cart_ts,
        MIN(CASE WHEN event_type = 'checkout'    THEN event_ts END) AS checkout_ts,
        MIN(CASE WHEN event_type = 'purchase'    THEN event_ts END) AS purchase_ts
    FROM events
    GROUP BY customer_id
),
funnel_counts AS (
    SELECT 1 AS step_order, 'view'        AS funnel_step, COUNT(*) AS users
    FROM user_funnel_stages WHERE view_ts IS NOT NULL
    UNION ALL
    SELECT 2,               'add_to_cart',                 COUNT(*)
    FROM user_funnel_stages WHERE view_ts IS NOT NULL AND cart_ts >= view_ts
    UNION ALL
    SELECT 3,               'checkout',                    COUNT(*)
    FROM user_funnel_stages WHERE view_ts IS NOT NULL AND cart_ts >= view_ts AND checkout_ts >= cart_ts
    UNION ALL
    SELECT 4,               'purchase',                    COUNT(*)
    FROM user_funnel_stages WHERE view_ts IS NOT NULL AND cart_ts >= view_ts AND checkout_ts >= cart_ts AND purchase_ts >= checkout_ts
)
SELECT
    step_order,
    funnel_step,
    users,
    ROUND(users * 100.0 / FIRST_VALUE(users) OVER (ORDER BY step_order), 2)            AS overall_conv_pct,
    ROUND(users * 100.0 / NULLIF(LAG(users) OVER (ORDER BY step_order), 0), 2)         AS step_to_step_conv_pct
FROM funnel_counts
ORDER BY step_order;

-- Pattern 2: Month-0 to Month-6 Customer Retention Cohort Matrix (Delivered Orders)
WITH delivered_activity AS (
    SELECT DISTINCT
        customer_id,
        DATE_TRUNC('month', order_ts) AS activity_month
    FROM orders
    WHERE status = 'delivered'
),
customer_cohorts AS (
    SELECT
        customer_id,
        MIN(activity_month) AS cohort_month
    FROM delivered_activity
    GROUP BY customer_id
),
cohort_offsets AS (
    SELECT
        c.cohort_month,
        DATE_DIFF('month', c.cohort_month, a.activity_month) AS month_num,
        COUNT(DISTINCT a.customer_id)                        AS active_users
    FROM customer_cohorts c
    JOIN delivered_activity a ON c.customer_id = a.customer_id
    WHERE DATE_DIFF('month', c.cohort_month, a.activity_month) BETWEEN 0 AND 6
    GROUP BY c.cohort_month, DATE_DIFF('month', c.cohort_month, a.activity_month)
),
cohort_sizes AS (
    SELECT cohort_month, active_users AS cohort_size
    FROM cohort_offsets
    WHERE month_num = 0
)
SELECT
    STRFTIME(s.cohort_month, '%Y-%m')                                                              AS cohort_month,
    s.cohort_size,
    ROUND(MAX(CASE WHEN o.month_num = 0 THEN o.active_users * 100.0 / s.cohort_size END), 1)       AS m0_pct,
    ROUND(MAX(CASE WHEN o.month_num = 1 THEN o.active_users * 100.0 / s.cohort_size END), 1)       AS m1_pct,
    ROUND(MAX(CASE WHEN o.month_num = 2 THEN o.active_users * 100.0 / s.cohort_size END), 1)       AS m2_pct,
    ROUND(MAX(CASE WHEN o.month_num = 3 THEN o.active_users * 100.0 / s.cohort_size END), 1)       AS m3_pct,
    ROUND(MAX(CASE WHEN o.month_num = 4 THEN o.active_users * 100.0 / s.cohort_size END), 1)       AS m4_pct,
    ROUND(MAX(CASE WHEN o.month_num = 5 THEN o.active_users * 100.0 / s.cohort_size END), 1)       AS m5_pct,
    ROUND(MAX(CASE WHEN o.month_num = 6 THEN o.active_users * 100.0 / s.cohort_size END), 1)       AS m6_pct
FROM cohort_sizes s
JOIN cohort_offsets o ON s.cohort_month = o.cohort_month
GROUP BY s.cohort_month, s.cohort_size
ORDER BY cohort_month;

-- Pattern 3: 30-Minute Idle-Gap Clickstream Sessionization (600,000 events)
WITH event_gaps AS (
    SELECT
        event_id,
        customer_id,
        event_ts,
        event_type,
        LAG(event_ts) OVER (PARTITION BY customer_id ORDER BY event_ts, event_id) AS prev_event_ts
    FROM events
),
session_flags AS (
    SELECT
        event_id,
        customer_id,
        event_ts,
        event_type,
        CASE
            WHEN prev_event_ts IS NULL
              OR DATE_DIFF('minute', prev_event_ts, event_ts) > 30
            THEN 1
            ELSE 0
        END AS is_new_session
    FROM event_gaps
),
sessionized_events AS (
    SELECT
        event_id,
        customer_id,
        event_ts,
        event_type,
        SUM(is_new_session) OVER (
            PARTITION BY customer_id
            ORDER BY event_ts, event_id
            ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
        ) AS session_num
    FROM session_flags
),
sessions AS (
    SELECT
        customer_id,
        session_num,
        MIN(event_ts)                                                      AS session_start,
        MAX(event_ts)                                                      AS session_end,
        COUNT(*)                                                           AS events_in_session,
        ROUND(DATE_DIFF('second', MIN(event_ts), MAX(event_ts)) / 60.0, 2) AS duration_minutes,
        MAX(CASE WHEN event_type = 'add_to_cart' THEN 1 ELSE 0 END)        AS has_add_to_cart,
        MAX(CASE WHEN event_type = 'checkout'    THEN 1 ELSE 0 END)        AS has_checkout,
        MAX(CASE WHEN event_type = 'purchase'    THEN 1 ELSE 0 END)        AS has_purchase
    FROM sessionized_events
    GROUP BY customer_id, session_num
)
SELECT
    COUNT(*)                                                               AS total_sessions,
    COUNT(DISTINCT customer_id)                                            AS unique_users,
    ROUND(AVG(events_in_session), 2)                                       AS avg_events_per_session,
    ROUND(AVG(duration_minutes), 2)                                        AS avg_duration_min,
    ROUND(MEDIAN(duration_minutes), 2)                                     AS median_duration_min,
    ROUND(SUM(CASE WHEN events_in_session = 1 THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 2) AS single_event_bounce_pct,
    ROUND(SUM(has_add_to_cart) * 100.0 / COUNT(*), 2)                      AS session_cart_pct,
    ROUND(SUM(has_checkout)    * 100.0 / COUNT(*), 2)                      AS session_checkout_pct,
    ROUND(SUM(has_purchase)    * 100.0 / COUNT(*), 2)                      AS session_purchase_pct
FROM sessions;

-- Pattern 4: Market Basket — Top-10 Co-Purchased Product Category Pairs
-- Uses strict `<` inequality on self-join so every pair (A, B) appears once with
-- zero mirrored duplicates (never !=, which double-counts Shoes+Socks and Socks+Shoes).
WITH order_item_pairs AS (
    -- Exact SKU-level self-join using a.product_id < b.product_id
    SELECT
        a.order_id,
        LEAST(pa.category, pb.category)    AS category_a,
        GREATEST(pa.category, pb.category) AS category_b
    FROM order_items a
    JOIN order_items b
        ON a.order_id = b.order_id
       AND a.product_id < b.product_id
    JOIN products pa ON a.product_id = pa.product_id
    JOIN products pb ON b.product_id = pb.product_id
    WHERE pa.category != pb.category
),
distinct_order_cat_pairs AS (
    SELECT DISTINCT order_id, category_a, category_b
    FROM order_item_pairs
),
total_multi_item_orders AS (
    SELECT COUNT(*) AS n_orders
    FROM (
        SELECT order_id
        FROM order_items
        GROUP BY order_id
        HAVING COUNT(*) >= 2
    )
)
SELECT
    p.category_a,
    p.category_b,
    COUNT(*)                                                               AS co_purchased_orders,
    ROUND(COUNT(*) * 100.0 / t.n_orders, 2)                                AS pct_of_multi_item_orders
FROM distinct_order_cat_pairs p
CROSS JOIN total_multi_item_orders t
GROUP BY p.category_a, p.category_b, t.n_orders
ORDER BY co_purchased_orders DESC, p.category_a, p.category_b
LIMIT 10;
