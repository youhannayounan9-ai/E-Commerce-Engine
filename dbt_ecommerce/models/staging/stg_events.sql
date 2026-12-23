-- Staging model for clickstream events (nullable product_id preserved for funnel & trap audit)

WITH source AS (
    SELECT * FROM {{ source('raw_ecommerce', 'events') }}
)
SELECT
    CAST(event_id AS BIGINT)                                             AS event_id,
    CAST(customer_id AS INTEGER)                                         AS customer_id,
    CAST(event_ts AS TIMESTAMP)                                          AS event_ts,
    CAST(event_ts AS DATE)                                               AS event_date,
    STRFTIME(event_ts, '%Y-%m')                                          AS event_month,
    TRIM(LOWER(event_type))                                              AS event_type,
    CAST(product_id AS INTEGER)                                          AS product_id
FROM source
