-- Daily calendar spine for dbt Semantic Layer / MetricFlow time-series aggregations

SELECT
    CAST(d AS DATE) AS date_day
FROM generate_series(DATE '2024-06-01', DATE '2026-12-31', INTERVAL 1 DAY) AS t(d)
