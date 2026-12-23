-- Singular reconciliation test: must return 0 rows!
-- Verifies:
--   1. Every reconciled order matches items_net + shipping_fee == paid_amount within <= $0.01
--   2. Exact unrounded order-grain net_revenue matches raw stg_order_items to $0.00
--   3. Sum of fct_monthly_kpis.paid_revenue matches raw stg_payments to $0.00
--   4. Sum of 18 rounded monthly net_revenue rows reconciles within 18-bucket rounding tolerance (<= $0.09; $0.00 on full scale)
--   5. Every retention cohort starts at exactly M0 = 100.00%

WITH order_level_failures AS (
    SELECT
        'order_reconciliation_mismatch' AS failure_type,
        CAST(order_id AS VARCHAR)       AS detail,
        CAST(reconciliation_diff AS DOUBLE) AS diff_amount
    FROM {{ ref('int_order_reconciliation') }}
    WHERE reconciliation_diff > 0.01
),
exact_net_rev_diff AS (
    SELECT
        'order_grain_net_revenue_mismatch' AS failure_type,
        'int_order_reconciliation vs stg_order_items' AS detail,
        CAST(
            ABS(
                (SELECT SUM(net_revenue) FROM {{ ref('int_order_reconciliation') }})
                - (SELECT SUM(net_line_amount) FROM {{ ref('stg_order_items') }})
            ) AS DOUBLE
        ) AS diff_amount
),
monthly_net_rev_diff AS (
    SELECT
        'monthly_net_revenue_mismatch' AS failure_type,
        'fct_monthly_kpis vs stg_order_items' AS detail,
        CAST(
            ABS(
                (SELECT SUM(net_revenue) FROM {{ ref('fct_monthly_kpis') }})
                - (SELECT SUM(net_line_amount) FROM {{ ref('stg_order_items') }})
            ) AS DOUBLE
        ) AS diff_amount
),
monthly_paid_rev_diff AS (
    SELECT
        'monthly_paid_revenue_mismatch' AS failure_type,
        'fct_monthly_kpis vs stg_payments' AS detail,
        CAST(
            ABS(
                (SELECT SUM(paid_revenue) FROM {{ ref('fct_monthly_kpis') }})
                - (SELECT SUM(paid_amount) FROM {{ ref('stg_payments') }})
            ) AS DOUBLE
        ) AS diff_amount
),
m0_retention_failures AS (
    SELECT
        'm0_retention_not_100'          AS failure_type,
        CAST(cohort_month AS VARCHAR)   AS detail,
        CAST(ABS(retention_pct - 100.00) AS DOUBLE) AS diff_amount
    FROM {{ ref('fct_retention') }}
    WHERE month_num = 0
      AND retention_pct != 100.00
)
SELECT * FROM order_level_failures
UNION ALL
SELECT * FROM exact_net_rev_diff WHERE ROUND(diff_amount, 2) > 0.00
UNION ALL
SELECT * FROM monthly_net_rev_diff WHERE diff_amount > 0.09
UNION ALL
SELECT * FROM monthly_paid_rev_diff WHERE ROUND(diff_amount, 2) > 0.00
UNION ALL
SELECT * FROM m0_retention_failures
