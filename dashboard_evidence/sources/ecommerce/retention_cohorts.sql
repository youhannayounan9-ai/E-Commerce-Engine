SELECT
    cohort_month,
    month_num,
    cohort_size,
    active_users,
    CAST(retention_pct AS DOUBLE) AS retention_pct
FROM read_parquet('../data/marts/mart_retention_cohorts.parquet')
ORDER BY cohort_month, month_num
