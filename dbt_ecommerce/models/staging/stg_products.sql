-- Staging model for product catalog

WITH source AS (
    SELECT * FROM {{ source('raw_ecommerce', 'products') }}
)
SELECT
    CAST(product_id AS INTEGER)                                          AS product_id,
    TRIM(product_name)                                                   AS product_name,
    TRIM(category)                                                       AS category,
    CAST(list_price AS DECIMAL(10, 2))                                   AS list_price,
    CAST(unit_cost AS DECIMAL(10, 2))                                    AS unit_cost,
    CAST(list_price - unit_cost AS DECIMAL(10, 2))                       AS unit_margin
FROM source
