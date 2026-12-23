-- =============================================================================
-- Step 0: DuckDB Bootstrap & 6-Table Parquet Lake (sql/00_load_and_parquet.sql)
-- =============================================================================
-- Loads all 6 raw CSVs from data/raw/ with explicit, strict relational types
-- into the local ecommerce.duckdb catalog, then exports Snappy-compressed
-- Parquet files to data/parquet/ (including Hive-partitioned events by
-- event_month for Module 2.8 & Module 2.9 benchmarks).
--
-- Note: All timestamps are stored as UTC (TIMESTAMP) with midnight boundaries
-- evaluated in UTC consistently across all modules.
-- =============================================================================

-- 1. Customers (25,000 rows)
CREATE OR REPLACE TABLE customers AS
SELECT
    CAST(customer_id AS INTEGER)        AS customer_id,
    CAST(signup_date AS DATE)           AS signup_date,
    CAST(email_raw AS VARCHAR)          AS email_raw,
    CAST(city_raw AS VARCHAR)           AS city_raw,
    CAST(state AS VARCHAR)              AS state,
    CAST(acquisition_channel AS VARCHAR) AS acquisition_channel
FROM read_csv(
    'data/raw/customers.csv',
    header = true,
    auto_detect = false,
    columns = {
        'customer_id': 'INTEGER',
        'signup_date': 'DATE',
        'email_raw': 'VARCHAR',
        'city_raw': 'VARCHAR',
        'state': 'VARCHAR',
        'acquisition_channel': 'VARCHAR'
    }
);

-- 2. Products (500 rows)
CREATE OR REPLACE TABLE products AS
SELECT
    CAST(product_id AS INTEGER)         AS product_id,
    CAST(product_name AS VARCHAR)       AS product_name,
    CAST(category AS VARCHAR)           AS category,
    CAST(list_price AS DECIMAL(10, 2))  AS list_price,
    CAST(unit_cost AS DECIMAL(10, 2))   AS unit_cost
FROM read_csv(
    'data/raw/products.csv',
    header = true,
    auto_detect = false,
    columns = {
        'product_id': 'INTEGER',
        'product_name': 'VARCHAR',
        'category': 'VARCHAR',
        'list_price': 'DECIMAL(10,2)',
        'unit_cost': 'DECIMAL(10,2)'
    }
);

-- 3. Orders (120,000 rows)
CREATE OR REPLACE TABLE orders AS
SELECT
    CAST(order_id AS INTEGER)           AS order_id,
    CAST(customer_id AS INTEGER)        AS customer_id,
    CAST(order_ts AS TIMESTAMP)         AS order_ts,
    CAST(status AS VARCHAR)             AS status,
    CAST(shipping_fee AS DECIMAL(10,2)) AS shipping_fee
FROM read_csv(
    'data/raw/orders.csv',
    header = true,
    auto_detect = false,
    columns = {
        'order_id': 'INTEGER',
        'customer_id': 'INTEGER',
        'order_ts': 'TIMESTAMP',
        'status': 'VARCHAR',
        'shipping_fee': 'DECIMAL(10,2)'
    }
);

-- 4. Order Items (280,000 rows)
CREATE OR REPLACE TABLE order_items AS
SELECT
    CAST(item_id AS INTEGER)            AS item_id,
    CAST(order_id AS INTEGER)           AS order_id,
    CAST(product_id AS INTEGER)         AS product_id,
    CAST(quantity AS INTEGER)           AS quantity,
    CAST(unit_price AS DECIMAL(10,2))   AS unit_price,
    CAST(discount_pct AS DECIMAL(5,2))  AS discount_pct
FROM read_csv(
    'data/raw/order_items.csv',
    header = true,
    auto_detect = false,
    columns = {
        'item_id': 'INTEGER',
        'order_id': 'INTEGER',
        'product_id': 'INTEGER',
        'quantity': 'INTEGER',
        'unit_price': 'DECIMAL(10,2)',
        'discount_pct': 'DECIMAL(5,2)'
    }
);

-- 5. Payments (132,000 rows)
CREATE OR REPLACE TABLE payments AS
SELECT
    CAST(payment_id AS INTEGER)         AS payment_id,
    CAST(order_id AS INTEGER)           AS order_id,
    CAST(payment_method AS VARCHAR)     AS payment_method,
    CAST(installments AS INTEGER)       AS installments,
    CAST(paid_amount AS DECIMAL(10,2))  AS paid_amount
FROM read_csv(
    'data/raw/payments.csv',
    header = true,
    auto_detect = false,
    columns = {
        'payment_id': 'INTEGER',
        'order_id': 'INTEGER',
        'payment_method': 'VARCHAR',
        'installments': 'INTEGER',
        'paid_amount': 'DECIMAL(10,2)'
    }
);

-- 6. Events (600,000 rows)
CREATE OR REPLACE TABLE events AS
SELECT
    CAST(event_id AS BIGINT)            AS event_id,
    CAST(customer_id AS INTEGER)        AS customer_id,
    CAST(event_ts AS TIMESTAMP)         AS event_ts,
    CAST(event_type AS VARCHAR)         AS event_type,
    CAST(product_id AS INTEGER)         AS product_id
FROM read_csv(
    'data/raw/events.csv',
    header = true,
    auto_detect = false,
    columns = {
        'event_id': 'BIGINT',
        'customer_id': 'INTEGER',
        'event_ts': 'TIMESTAMP',
        'event_type': 'VARCHAR',
        'product_id': 'INTEGER'
    }
);

-- =============================================================================
-- Export Snappy-compressed Parquet files to data/parquet/
-- =============================================================================
COPY customers   TO 'data/parquet/customers.parquet'   (FORMAT PARQUET, COMPRESSION SNAPPY);
COPY products    TO 'data/parquet/products.parquet'    (FORMAT PARQUET, COMPRESSION SNAPPY);
COPY orders      TO 'data/parquet/orders.parquet'      (FORMAT PARQUET, COMPRESSION SNAPPY);
COPY order_items TO 'data/parquet/order_items.parquet' (FORMAT PARQUET, COMPRESSION SNAPPY);
COPY payments    TO 'data/parquet/payments.parquet'    (FORMAT PARQUET, COMPRESSION SNAPPY);

-- Unpartitioned events Parquet (sorted by event_ts with 50k row groups for zonemap stats)
COPY (
    SELECT event_id, customer_id, event_ts, event_type, product_id
    FROM events
    ORDER BY event_ts
) TO 'data/parquet/events.parquet' (FORMAT PARQUET, COMPRESSION SNAPPY, ROW_GROUP_SIZE 50000);

-- Hive-partitioned events Parquet by event_month (YYYY-MM) for Module 2.9 partition pruning
COPY (
    SELECT
        event_id,
        customer_id,
        event_ts,
        event_type,
        product_id,
        STRFTIME(event_ts, '%Y-%m') AS event_month
    FROM events
    ORDER BY event_ts
) TO 'data/parquet/events_partitioned' (
    FORMAT PARQUET,
    COMPRESSION SNAPPY,
    PARTITION_BY (event_month),
    OVERWRITE_OR_IGNORE true
);

-- =============================================================================
-- Step 0 Verification: Exact Row Count Confirmation
-- Expected: 25,000 / 500 / 120,000 / 280,000 / 132,000 / 600,000
-- =============================================================================
SELECT 'customers'   AS table_name, COUNT(*) AS row_count FROM customers
UNION ALL
SELECT 'products',                  COUNT(*) FROM products
UNION ALL
SELECT 'orders',                    COUNT(*) FROM orders
UNION ALL
SELECT 'order_items',               COUNT(*) FROM order_items
UNION ALL
SELECT 'payments',                  COUNT(*) FROM payments
UNION ALL
SELECT 'events',                    COUNT(*) FROM events;
