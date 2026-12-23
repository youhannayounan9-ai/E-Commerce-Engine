-- Staging model for orders with UTC calendar features ported from sql/06_date_string_cleaning.sql

WITH source AS (
    SELECT * FROM {{ source('raw_ecommerce', 'orders') }}
)
SELECT
    CAST(order_id AS INTEGER)                                            AS order_id,
    CAST(customer_id AS INTEGER)                                         AS customer_id,
    CAST(order_ts AS TIMESTAMP)                                          AS order_ts,
    CAST(order_ts AS DATE)                                               AS order_date,
    CAST(DATE_TRUNC('month', order_ts) AS DATE)                          AS order_month,
    TRIM(LOWER(status))                                                  AS status,
    CAST(shipping_fee AS DECIMAL(10, 2))                                 AS shipping_fee,
    CAST(EXTRACT(DOW FROM order_ts) AS INTEGER)                          AS order_dow,
    CASE
        WHEN EXTRACT(DOW FROM order_ts) IN (0, 6) THEN TRUE
        ELSE FALSE
    END                                                                  AS is_weekend,
    DATE_DIFF(
        'day',
        LAG(order_ts) OVER (PARTITION BY customer_id ORDER BY order_ts, order_id),
        order_ts
    )                                                                    AS days_since_prev_order
FROM source
