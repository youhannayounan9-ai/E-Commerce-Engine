-- =============================================================================
-- Module 2.8 — DuckDB SQL & ZSTD Parquet Marts (sql/08_duckdb_marts.sql)
-- =============================================================================
-- Demonstrates modern DuckDB zero-copy ergonomics:
--   * Direct querying of Parquet files ('data/parquet/*.parquet') with zero
--     CREATE TABLE boilerplate
--   * GROUP BY ALL, ORDER BY ALL, EXCLUDE, and COLUMNS(...) expressions
--   * Exporting 3 strongly-typed, ZSTD-compressed analytical marts to data/marts/
--
-- Interview note: GROUP BY ALL, ORDER BY ALL, EXCLUDE, and QUALIFY are DuckDB
-- ergonomics; standard PostgreSQL requires explicit column lists / wrapper CTEs.
-- =============================================================================

-- Mart 1: data/marts/mart_monthly_kpis.parquet
COPY (
    WITH order_financials AS (
        SELECT
            oi.order_id,
            SUM(oi.quantity * oi.unit_price)                         AS gross_revenue,
            SUM(oi.quantity * oi.unit_price * (1 - oi.discount_pct)) AS net_revenue,
            SUM(oi.quantity * p.unit_cost)                           AS cogs
        FROM 'data/parquet/order_items.parquet' oi
        JOIN 'data/parquet/products.parquet'    p  ON oi.product_id = p.product_id
        GROUP BY ALL
    )
    SELECT
        CAST(DATE_TRUNC('month', o.order_ts) AS DATE)                                        AS order_month,
        COUNT(*)                                                                             AS total_orders,
        SUM(CASE WHEN o.status = 'delivered' THEN 1 ELSE 0 END)                              AS delivered_orders,
        CAST(ROUND(SUM(f.gross_revenue), 2) AS DECIMAL(14, 2))                               AS gross_revenue,
        CAST(ROUND(SUM(f.net_revenue), 2)   AS DECIMAL(14, 2))                               AS net_revenue,
        CAST(ROUND(SUM(f.gross_revenue - f.net_revenue), 2) AS DECIMAL(14, 2))               AS discount_leakage,
        CAST(
            ROUND(SUM(CASE WHEN o.status = 'delivered' THEN f.net_revenue ELSE 0 END), 2)
            AS DECIMAL(14, 2)
        )                                                                                    AS delivered_net_revenue,
        CAST(
            ROUND(
                SUM(CASE WHEN o.status = 'delivered' THEN f.net_revenue ELSE 0 END) * 1.0
                / NULLIF(SUM(CASE WHEN o.status = 'delivered' THEN 1 ELSE 0 END), 0),
                2
            ) AS DECIMAL(10, 2)
        )                                                                                    AS delivered_aov,
        CAST(
            ROUND(SUM(CASE WHEN o.status = 'cancelled' THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 2)
            AS DECIMAL(5, 2)
        )                                                                                    AS cancel_rate_pct,
        CAST(
            ROUND(SUM(CASE WHEN o.status = 'returned'  THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 2)
            AS DECIMAL(5, 2)
        )                                                                                    AS return_rate_pct,
        CAST(
            ROUND(
                SUM(CASE WHEN o.status = 'delivered' THEN f.net_revenue - f.cogs ELSE 0 END) * 100.0
                / NULLIF(SUM(CASE WHEN o.status = 'delivered' THEN f.net_revenue ELSE 0 END), 0),
                2
            ) AS DECIMAL(5, 2)
        )                                                                                    AS gross_margin_pct
    FROM 'data/parquet/orders.parquet' o
    JOIN order_financials              f ON o.order_id = f.order_id
    GROUP BY ALL
    ORDER BY ALL
) TO 'data/marts/mart_monthly_kpis.parquet' (FORMAT PARQUET, COMPRESSION ZSTD);

-- Mart 2: data/marts/mart_customer_rfm.parquet (demonstrates EXCLUDE & GROUP BY ALL)
COPY (
    WITH clean_customers AS (
        SELECT
            * EXCLUDE (email_raw, city_raw),
            LOWER(TRIM(email_raw))                                               AS email_clean,
            SPLIT_PART(LOWER(TRIM(email_raw)), '@', 2)                           AS email_domain,
            ARRAY_TO_STRING(
                LIST_TRANSFORM(
                    STRING_SPLIT(
                        TRIM(REGEXP_REPLACE(LOWER(city_raw), '\s+', ' ', 'g')),
                        ' '
                    ),
                    lambda w: UPPER(LEFT(w, 1)) || SUBSTRING(w, 2)
                ),
                ' '
            )                                                                    AS city_clean
        FROM 'data/parquet/customers.parquet'
    ),
    delivered_orders AS (
        SELECT
            o.order_id,
            o.customer_id,
            o.order_ts,
            SUM(oi.quantity * oi.unit_price * (1 - oi.discount_pct)) AS order_net_spend
        FROM 'data/parquet/orders.parquet'      o
        JOIN 'data/parquet/order_items.parquet' oi ON o.order_id = oi.order_id
        WHERE o.status = 'delivered'
        GROUP BY ALL
    ),
    customer_rfm AS (
        SELECT
            customer_id,
            MIN(CAST(order_ts AS DATE))                                      AS first_order_date,
            MAX(CAST(order_ts AS DATE))                                      AS last_order_date,
            DATE_DIFF('day', MAX(CAST(order_ts AS DATE)), DATE '2026-06-30') AS recency_days,
            COUNT(*)                                                         AS frequency,
            CAST(ROUND(SUM(order_net_spend), 2) AS DECIMAL(14, 2))           AS monetary_usd
        FROM delivered_orders
        GROUP BY ALL
    ),
    global_benchmarks AS (
        SELECT
            AVG(recency_days) AS avg_recency_days,
            AVG(frequency)    AS avg_frequency,
            AVG(monetary_usd) AS avg_monetary
        FROM customer_rfm
    )
    SELECT
        r.customer_id,
        c.signup_date,
        c.email_clean,
        c.email_domain,
        c.city_clean,
        c.state,
        c.acquisition_channel,
        r.first_order_date,
        r.last_order_date,
        r.recency_days,
        r.frequency,
        r.monetary_usd,
        CASE
            WHEN r.recency_days <= b.avg_recency_days
             AND r.frequency    >= b.avg_frequency
             AND r.monetary_usd >= b.avg_monetary * 1.50
                THEN 'VIP'
            WHEN r.recency_days <= b.avg_recency_days
             AND (r.frequency >= b.avg_frequency OR r.monetary_usd >= b.avg_monetary)
                THEN 'Loyal'
            WHEN r.recency_days > b.avg_recency_days * 1.25
                THEN 'At-Risk'
            ELSE 'Standard'
        END AS rfm_segment
    FROM customer_rfm       r
    JOIN clean_customers    c ON r.customer_id = c.customer_id
    CROSS JOIN global_benchmarks b
    ORDER BY r.customer_id
) TO 'data/marts/mart_customer_rfm.parquet' (FORMAT PARQUET, COMPRESSION ZSTD);

-- Mart 3: data/marts/mart_retention_cohorts.parquet
COPY (
    WITH delivered_activity AS (
        SELECT DISTINCT
            customer_id,
            CAST(DATE_TRUNC('month', order_ts) AS DATE) AS activity_month
        FROM 'data/parquet/orders.parquet'
        WHERE status = 'delivered'
    ),
    customer_cohorts AS (
        SELECT
            customer_id,
            MIN(activity_month) AS cohort_month
        FROM delivered_activity
        GROUP BY ALL
    ),
    cohort_counts AS (
        SELECT
            c.cohort_month,
            DATE_DIFF('month', c.cohort_month, a.activity_month) AS month_num,
            COUNT(DISTINCT a.customer_id)                        AS active_users
        FROM customer_cohorts c
        JOIN delivered_activity a ON c.customer_id = a.customer_id
        WHERE DATE_DIFF('month', c.cohort_month, a.activity_month) BETWEEN 0 AND 6
        GROUP BY ALL
    ),
    cohort_sizes AS (
        SELECT cohort_month, active_users AS cohort_size
        FROM cohort_counts
        WHERE month_num = 0
    )
    SELECT
        cc.cohort_month,
        cc.month_num,
        cs.cohort_size,
        cc.active_users,
        CAST(ROUND(cc.active_users * 100.0 / cs.cohort_size, 2) AS DECIMAL(5, 2)) AS retention_pct
    FROM cohort_counts cc
    JOIN cohort_sizes  cs ON cc.cohort_month = cs.cohort_month
    ORDER BY ALL
) TO 'data/marts/mart_retention_cohorts.parquet' (FORMAT PARQUET, COMPRESSION ZSTD);

-- =============================================================================
-- Module 2.8 Verification: Confirm all 3 ZSTD Parquet marts exist, match counts,
-- demonstrate COLUMNS(...) expression, and preserve exact date/numeric schemas
-- =============================================================================
SELECT 'mart_monthly_kpis'      AS mart_name, COUNT(*) AS row_count FROM 'data/marts/mart_monthly_kpis.parquet'
UNION ALL
SELECT 'mart_customer_rfm',                   COUNT(*) FROM 'data/marts/mart_customer_rfm.parquet'
UNION ALL
SELECT 'mart_retention_cohorts',              COUNT(*) FROM 'data/marts/mart_retention_cohorts.parquet';

-- Demonstrate DuckDB COLUMNS(...) regex selection over exported mart
SELECT
    order_month,
    COLUMNS('.*_revenue$')
FROM 'data/marts/mart_monthly_kpis.parquet'
ORDER BY order_month
LIMIT 6;

-- Verify exact preserved types via DESCRIBE
DESCRIBE SELECT * FROM 'data/marts/mart_monthly_kpis.parquet';
DESCRIBE SELECT * FROM 'data/marts/mart_customer_rfm.parquet';
DESCRIBE SELECT * FROM 'data/marts/mart_retention_cohorts.parquet';
