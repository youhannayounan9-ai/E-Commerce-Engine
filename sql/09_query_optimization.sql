-- =============================================================================
-- Module 2.9 — Query Optimization & EXPLAIN ANALYZE (sql/09_query_optimization.sql)
-- =============================================================================
-- Benchmarks 3 slow-vs-fast query pairs over 600,000 clickstream events using
-- EXPLAIN ANALYZE to verify:
--   Pair 1: SELECT * on CSV vs. 3 projected columns on Snappy Parquet
--   Pair 2: Non-SARGable EXTRACT(YEAR/MONTH) vs. SARGable TIMESTAMP range filter
--   Pair 3: Unpartitioned Parquet vs. Hive-partitioned Parquet (event_month=2026-03/)
--
-- Note: scripts/run_all.py runs warmup + 5-iteration averaged benchmarks on these
-- exact query pairs and confirms identical row counts before comparing latency.
-- =============================================================================

-- -----------------------------------------------------------------------------
-- Pair 1: Column Pruning & Binary Columnar Storage (CSV SELECT * vs Parquet 3 cols)
-- -----------------------------------------------------------------------------
-- Verify identical row counts first
SELECT
    (SELECT COUNT(*) FROM read_csv('data/raw/events.csv', header = true) WHERE event_type = 'purchase')
        AS csv_purchase_rows,
    (SELECT COUNT(*) FROM 'data/parquet/events.parquet' WHERE event_type = 'purchase')
        AS parquet_purchase_rows;

-- 1A (SLOW): Full-width CSV read (all 5 columns parsed from text)
EXPLAIN ANALYZE
SELECT *
FROM read_csv('data/raw/events.csv', header = true)
WHERE event_type = 'purchase';

-- 1B (FAST): Column-pruned Parquet read (only 3 needed columns decoded)
EXPLAIN ANALYZE
SELECT event_id, customer_id, event_type
FROM 'data/parquet/events.parquet'
WHERE event_type = 'purchase';

-- -----------------------------------------------------------------------------
-- Pair 2: SARGable Date Range Predicates vs. Function-Wrapped Column (EXTRACT)
-- -----------------------------------------------------------------------------
-- Verify identical row counts for March 2026
SELECT
    (SELECT COUNT(*)
     FROM 'data/parquet/events.parquet'
     WHERE EXTRACT(YEAR FROM event_ts) = 2026
       AND EXTRACT(MONTH FROM event_ts) = 3) AS extract_march_rows,
    (SELECT COUNT(*)
     FROM 'data/parquet/events.parquet'
     WHERE event_ts >= TIMESTAMP '2026-03-01 00:00:00'
       AND event_ts <  TIMESTAMP '2026-04-01 00:00:00') AS sargable_march_rows;

-- 2A (SLOW): Non-SARGable EXTRACT() disables Parquet row-group zonemap pruning
EXPLAIN ANALYZE
SELECT event_type, COUNT(*) AS event_cnt
FROM 'data/parquet/events.parquet'
WHERE EXTRACT(YEAR FROM event_ts) = 2026
  AND EXTRACT(MONTH FROM event_ts) = 3
GROUP BY event_type
ORDER BY event_type;

-- 2B (FAST): SARGable range filter pushes min/max bounds to Parquet row groups
EXPLAIN ANALYZE
SELECT event_type, COUNT(*) AS event_cnt
FROM 'data/parquet/events.parquet'
WHERE event_ts >= TIMESTAMP '2026-03-01 00:00:00'
  AND event_ts <  TIMESTAMP '2026-04-01 00:00:00'
GROUP BY event_type
ORDER BY event_type;

-- -----------------------------------------------------------------------------
-- Pair 3: Unpartitioned Parquet Scan vs. Hive-Partitioned Pruning (event_month=2026-03)
-- -----------------------------------------------------------------------------
-- Verify identical row counts between unpartitioned & Hive-partitioned Parquet
SELECT
    (SELECT COUNT(*)
     FROM 'data/parquet/events.parquet'
     WHERE STRFTIME(event_ts, '%Y-%m') = '2026-03') AS unpartitioned_march_rows,
    (SELECT COUNT(*)
     FROM read_parquet('data/parquet/events_partitioned/**/*.parquet', hive_partitioning = true)
     WHERE event_month = '2026-03') AS partitioned_march_rows;

-- 3A (SLOW): Unpartitioned Parquet with month-string filter scans all 600k rows
EXPLAIN ANALYZE
SELECT event_type, COUNT(*) AS event_cnt
FROM 'data/parquet/events.parquet'
WHERE STRFTIME(event_ts, '%Y-%m') = '2026-03'
GROUP BY event_type
ORDER BY event_type;

-- 3B (FAST): Hive-partitioned Parquet skips 17 of 18 monthly directories completely
EXPLAIN ANALYZE
SELECT event_type, COUNT(*) AS event_cnt
FROM read_parquet('data/parquet/events_partitioned/**/*.parquet', hive_partitioning = true)
WHERE event_month = '2026-03'
GROUP BY event_type
ORDER BY event_type;
