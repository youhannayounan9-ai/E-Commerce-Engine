SELECT
    customer_id,
    signup_date,
    city_clean,
    state,
    acquisition_channel,
    first_order_date,
    last_order_date,
    recency_days,
    frequency,
    CAST(monetary_usd AS DOUBLE) AS monetary_usd,
    rfm_segment
FROM read_parquet('../data/marts/mart_customer_rfm.parquet')
