-- Staging model for order line items with exact line-level gross & net financials

WITH source AS (
    SELECT * FROM {{ source('raw_ecommerce', 'order_items') }}
)
SELECT
    CAST(item_id AS INTEGER)                                             AS item_id,
    CAST(order_id AS INTEGER)                                            AS order_id,
    CAST(product_id AS INTEGER)                                          AS product_id,
    CAST(quantity AS INTEGER)                                            AS quantity,
    CAST(unit_price AS DECIMAL(10, 2))                                   AS unit_price,
    CAST(discount_pct AS DECIMAL(5, 2))                                  AS discount_pct,
    CAST(quantity * unit_price AS DECIMAL(14, 4))                        AS gross_line_amount,
    CAST(quantity * unit_price * (1 - discount_pct) AS DECIMAL(14, 4))   AS net_line_amount
FROM source
