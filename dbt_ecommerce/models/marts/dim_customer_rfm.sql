-- Customer RFM dimension mart ported from sql/04_ctes_vip_segments.sql & sql/08_duckdb_marts.sql
-- Filters delivered orders first; assigns VIP, Loyal, Standard, and At-Risk segments.

WITH delivered_orders AS (
    SELECT
        order_id,
        customer_id,
        order_date,
        net_revenue AS order_net_spend
    FROM {{ ref('int_order_reconciliation') }}
    WHERE status = 'delivered'
),
customer_rfm AS (
    SELECT
        customer_id,
        MIN(order_date)                                                      AS first_order_date,
        MAX(order_date)                                                      AS last_order_date,
        DATE_DIFF('day', MAX(order_date), DATE '2026-06-30')                 AS recency_days,
        COUNT(*)                                                             AS frequency,
        CAST(ROUND(SUM(order_net_spend), 2) AS DECIMAL(14, 2))               AS monetary_usd
    FROM delivered_orders
    GROUP BY customer_id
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
    c.state_clean                                                            AS state,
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
    END                                                                      AS rfm_segment
FROM customer_rfm            r
JOIN {{ ref('stg_customers') }} c ON r.customer_id = c.customer_id
CROSS JOIN global_benchmarks b
ORDER BY r.customer_id
