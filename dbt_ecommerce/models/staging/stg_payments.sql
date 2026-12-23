-- Staging model for order payments (includes 10% split payments)

WITH source AS (
    SELECT * FROM {{ source('raw_ecommerce', 'payments') }}
)
SELECT
    CAST(payment_id AS INTEGER)                                          AS payment_id,
    CAST(order_id AS INTEGER)                                            AS order_id,
    TRIM(LOWER(payment_method))                                          AS payment_method,
    CAST(installments AS INTEGER)                                        AS installments,
    CAST(paid_amount AS DECIMAL(10, 2))                                  AS paid_amount
FROM source
