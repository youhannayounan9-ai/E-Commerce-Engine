-- Staging model ported from sql/06_date_string_cleaning.sql
-- Normalizes 8% dirty emails (whitespace + mixed case) and collapses multi-space dirty cities.

WITH source AS (
    SELECT * FROM {{ source('raw_ecommerce', 'customers') }}
),
normalized AS (
    SELECT
        CAST(customer_id AS INTEGER)                                     AS customer_id,
        CAST(signup_date AS DATE)                                        AS signup_date,
        email_raw,
        LOWER(TRIM(email_raw))                                           AS email_clean,
        SPLIT_PART(LOWER(TRIM(email_raw)), '@', 2)                       AS email_domain,
        city_raw,
        ARRAY_TO_STRING(
            LIST_TRANSFORM(
                STRING_SPLIT(
                    TRIM(REGEXP_REPLACE(LOWER(city_raw), '\s+', ' ', 'g')),
                    ' '
                ),
                lambda w: UPPER(LEFT(w, 1)) || SUBSTRING(w, 2)
            ),
            ' '
        )                                                                AS city_clean,
        TRIM(state)                                                      AS state_clean,
        TRIM(acquisition_channel)                                        AS acquisition_channel
    FROM source
)
SELECT
    customer_id,
    signup_date,
    email_raw,
    email_clean,
    email_domain,
    city_raw,
    city_clean,
    state_clean,
    acquisition_channel,
    CASE
        WHEN email_raw != email_clean OR city_raw != city_clean THEN TRUE
        ELSE FALSE
    END                                                                  AS was_dirty_record
FROM normalized
