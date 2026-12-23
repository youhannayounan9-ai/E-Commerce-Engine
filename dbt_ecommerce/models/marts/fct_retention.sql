-- Month-0 to Month-6 customer retention cohort mart ported from sql/07_advanced_patterns.sql

WITH delivered_activity AS (
    SELECT DISTINCT
        customer_id,
        order_month AS activity_month
    FROM {{ ref('stg_orders') }}
    WHERE status = 'delivered'
),
customer_cohorts AS (
    SELECT
        customer_id,
        MIN(activity_month) AS cohort_month
    FROM delivered_activity
    GROUP BY customer_id
),
cohort_counts AS (
    SELECT
        c.cohort_month,
        DATE_DIFF('month', c.cohort_month, a.activity_month) AS month_num,
        COUNT(DISTINCT a.customer_id)                        AS active_users
    FROM customer_cohorts c
    JOIN delivered_activity a
        ON c.customer_id = a.customer_id
    WHERE DATE_DIFF('month', c.cohort_month, a.activity_month) BETWEEN 0 AND 6
    GROUP BY c.cohort_month, DATE_DIFF('month', c.cohort_month, a.activity_month)
),
cohort_sizes AS (
    SELECT
        cohort_month,
        active_users AS cohort_size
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
JOIN cohort_sizes  cs
    ON cc.cohort_month = cs.cohort_month
ORDER BY cc.cohort_month, cc.month_num
