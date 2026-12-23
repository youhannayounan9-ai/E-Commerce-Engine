-- =============================================================================
-- Module 2.6 — Date & String Cleaning Functions (sql/06_date_string_cleaning.sql)
-- =============================================================================
-- Builds standardized SQL staging views so BI tools and Python notebooks share
-- a single cleaned dimension & calendar-feature layer:
--   1. stg_customers: normalized emails, extracted email domains, trimmed &
--      title-cased cities with collapsed internal whitespace.
--   2. stg_orders_features: UTC month buckets, day-of-week, weekend flags,
--      and order-level days_since_prev_order.
--
-- Timezone assumption: All order_ts and event_ts values are stored and bucketed
-- strictly in UTC so midnight boundaries never drift across cohort months.
-- =============================================================================

-- 1. Create Clean Staging View: stg_customers
CREATE OR REPLACE VIEW stg_customers AS
SELECT
    customer_id,
    signup_date,
    email_raw,
    LOWER(TRIM(email_raw))                                               AS email_clean,
    SPLIT_PART(LOWER(TRIM(email_raw)), '@', 2)                           AS email_domain,
    city_raw,
    -- Trim edges, collapse multiple internal spaces via REGEXP_REPLACE, then Title-Case each word
    ARRAY_TO_STRING(
        LIST_TRANSFORM(
            STRING_SPLIT(
                TRIM(REGEXP_REPLACE(LOWER(city_raw), '\s+', ' ', 'g')),
                ' '
            ),
            lambda w: UPPER(LEFT(w, 1)) || SUBSTRING(w, 2)
        ),
        ' '
    )                                                                    AS city_clean,
    TRIM(state)                                                          AS state_clean,
    TRIM(acquisition_channel)                                            AS acquisition_channel,
    CASE
        WHEN email_raw != LOWER(TRIM(email_raw))
          OR city_raw  != ARRAY_TO_STRING(
                LIST_TRANSFORM(
                    STRING_SPLIT(
                        TRIM(REGEXP_REPLACE(LOWER(city_raw), '\s+', ' ', 'g')),
                        ' '
                    ),
                    lambda w: UPPER(LEFT(w, 1)) || SUBSTRING(w, 2)
                ),
                ' '
             )
        THEN TRUE
        ELSE FALSE
    END                                                                  AS was_dirty_record
FROM customers;

-- 2. Create Enriched Order Time-Feature View: stg_orders_features (UTC)
CREATE OR REPLACE VIEW stg_orders_features AS
SELECT
    order_id,
    customer_id,
    order_ts,
    status,
    shipping_fee,
    DATE_TRUNC('month', order_ts)                                        AS order_month,
    EXTRACT(DOW FROM order_ts)                                           AS order_dow,
    CASE
        WHEN EXTRACT(DOW FROM order_ts) IN (0, 6) THEN TRUE
        ELSE FALSE
    END                                                                  AS is_weekend,
    DATE_DIFF(
        'day',
        LAG(order_ts) OVER (PARTITION BY customer_id ORDER BY order_ts, order_id),
        order_ts
    )                                                                    AS days_since_prev_order
FROM orders;

-- 3. Before vs. After Cleaning Sample (showing dirty rows cleaned properly)
SELECT
    customer_id,
    email_raw,
    email_clean,
    email_domain,
    city_raw,
    city_clean
FROM stg_customers
WHERE was_dirty_record = TRUE
ORDER BY customer_id
LIMIT 15;

-- 4. Email Domain Distribution & Weekend vs. Weekday Order Summary
SELECT
    email_domain,
    COUNT(*)                                           AS customer_count,
    ROUND(COUNT(*) * 100.0 / SUM(COUNT(*)) OVER (), 2) AS share_pct
FROM stg_customers
GROUP BY email_domain
ORDER BY customer_count DESC;

SELECT
    is_weekend,
    COUNT(*)                                           AS total_orders,
    ROUND(COUNT(*) * 100.0 / SUM(COUNT(*)) OVER (), 2) AS order_share_pct,
    ROUND(AVG(days_since_prev_order), 1)               AS avg_days_since_prev_order
FROM stg_orders_features
GROUP BY is_weekend
ORDER BY is_weekend;

-- 5. Module 2.6 Assertion Verification Query (MUST return 0 bad rows for both checks)
SELECT
    'dirty_email_remaining' AS assertion_check,
    COUNT(*)                AS bad_rows
FROM stg_customers
WHERE email_clean != TRIM(LOWER(email_clean))
   OR email_domain = ''
   OR email_domain IS NULL
UNION ALL
SELECT
    'dirty_city_remaining',
    COUNT(*)
FROM stg_customers
WHERE city_clean != TRIM(city_clean)
   OR city_clean LIKE '%  %';
