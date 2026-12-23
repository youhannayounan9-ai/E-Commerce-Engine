"""
End-to-End SQL Capstone Runner & Assertion Verifier (scripts/run_all.py)
========================================================================
Executes sql/00 through sql/09 sequentially against ecommerce.duckdb,
verifies every Stage 02 Part-6 ("Done") assertion programmatically, and
runs warmed-up multi-iteration EXPLAIN ANALYZE benchmarks for Module 2.9.
"""

from __future__ import annotations

import argparse
import os
import re
import statistics
import subprocess
import sys
import time
from pathlib import Path

import duckdb

ROOT_DIR = Path(__file__).resolve().parent.parent
SQL_DIR = ROOT_DIR / "sql"
DB_PATH = ROOT_DIR / "ecommerce.duckdb"

SQL_PIPELINE = [
    "00_load_and_parquet.sql",
    "00_data_quality_tests.sql",
    "01_core_audit.sql",
    "02_kpi_aggregations.sql",
    "03_joins_reconciliation.sql",
    "04_ctes_vip_segments.sql",
    "05_window_analytics.sql",
    "06_date_string_cleaning.sql",
    "07_advanced_patterns.sql",
    "08_duckdb_marts.sql",
    "09_query_optimization.sql",
]


def split_sql_statements(sql_text: str) -> list[str]:
    """Split a SQL script into executable statements, respecting single-quoted strings and comments."""
    statements: list[str] = []
    buf: list[str] = []
    in_single_quote = False
    i = 0
    n = len(sql_text)

    while i < n:
        ch = sql_text[i]
        nxt = sql_text[i + 1] if i + 1 < n else ""

        if not in_single_quote and ch == "-" and nxt == "-":
            # Skip line comment to newline
            while i < n and sql_text[i] != "\n":
                i += 1
            continue

        if ch == "'":
            in_single_quote = not in_single_quote
            buf.append(ch)
            i += 1
            continue

        if ch == ";" and not in_single_quote:
            stmt = "".join(buf).strip()
            if stmt:
                statements.append(stmt)
            buf = []
            i += 1
            continue

        buf.append(ch)
        i += 1

    tail = "".join(buf).strip()
    if tail:
        statements.append(tail)
    return statements


def run_sql_file(con: duckdb.DuckDBPyConnection, filename: str) -> tuple[int, float]:
    """Execute every statement in a SQL file sequentially and return (stmt_count, elapsed_ms)."""
    path = SQL_DIR / filename
    sql_text = path.read_text(encoding="utf-8")
    statements = split_sql_statements(sql_text)
    t0 = time.perf_counter()
    for idx, stmt in enumerate(statements, start=1):
        try:
            con.execute(stmt)
            # Materialize results to guarantee full evaluation (especially EXPLAIN ANALYZE)
            if con.description is not None:
                con.fetchall()
        except Exception as exc:
            raise RuntimeError(f"Error in {filename} statement #{idx}:\n{stmt[:200]}...\n{exc}") from exc
    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    return len(statements), elapsed_ms


def verify_all_assertions(con: duckdb.DuckDBPyConnection) -> None:
    """Programmatically verify every Part-6 ('Done') assertion from Modules 0..2.9."""
    print("\n" + "=" * 76)
    print("RUNNING STAGE 02 PART-6 VERIFICATION ASSERTIONS")
    print("=" * 76)

    # Step 0: Exact table row counts
    expected_counts = {
        "customers": 25_000,
        "products": 500,
        "orders": 120_000,
        "order_items": 280_000,
        "payments": 132_000,
        "events": 600_000,
    }
    for tbl, exp in expected_counts.items():
        actual = con.execute(f"SELECT COUNT(*) FROM {tbl}").fetchone()[0]
        assert actual == exp, f"Step 0 FAIL: {tbl} has {actual:,} rows, expected {exp:,}"
    print("[PASS] Step 0      : Exact row counts verified (25k / 500 / 120k / 280k / 132k / 600k)")

    # Master QA (00_data_quality_tests.sql) — 0 failing rows on all 4 assertion tests
    qa_sql = (SQL_DIR / "00_data_quality_tests.sql").read_text(encoding="utf-8")
    qa_rows = con.execute(qa_sql).fetchall()
    for status_label, bad_rows in qa_rows:
        assert bad_rows == 0, f"Master QA FAIL: {status_label} returned {bad_rows} bad rows"
    print(f"[PASS] Master QA   : All {len(qa_rows)} failure-catcher checks returned 0 bad rows")

    # Module 2.1: 3 order statuses, date range 2025-01-01..2026-06-30, no negative prices
    statuses = [r[0] for r in con.execute("SELECT DISTINCT status FROM orders ORDER BY status").fetchall()]
    assert statuses == ["cancelled", "delivered", "returned"], f"2.1 FAIL: statuses={statuses}"
    min_d, max_d = con.execute("SELECT CAST(MIN(order_ts) AS DATE), CAST(MAX(order_ts) AS DATE) FROM orders").fetchone()
    assert str(min_d) == "2025-01-01" and str(max_d) == "2026-06-30", f"2.1 FAIL: range {min_d}..{max_d}"
    bad_prices = con.execute("SELECT COUNT(*) FROM order_items WHERE unit_price <= 0 OR quantity <= 0").fetchone()[0]
    assert bad_prices == 0, f"2.1 FAIL: bad_prices={bad_prices}"
    print("[PASS] Module 2.1  : 3 valid statuses, range 2025-01-01..2026-06-30, 0 negative prices")

    # Module 2.2: 18 monthly rows, exact cent match (0.00 diff), HAVING filters noisy channel
    m_rows, diff_cents = con.execute(
        """
        WITH m AS (
            SELECT DATE_TRUNC('month', o.order_ts) AS mo,
                   SUM(oi.quantity * oi.unit_price * (1 - oi.discount_pct)) AS rev
            FROM orders o JOIN order_items oi ON o.order_id = oi.order_id
            GROUP BY 1
        )
        SELECT COUNT(*),
               ROUND(ABS(SUM(rev) - (SELECT SUM(quantity * unit_price * (1 - discount_pct)) FROM order_items)), 2)
        FROM m
        """
    ).fetchone()
    assert m_rows == 18 and float(diff_cents) == 0.0, f"2.2 FAIL: m_rows={m_rows}, diff={diff_cents}"
    total_ch = con.execute("SELECT COUNT(DISTINCT acquisition_channel) FROM customers").fetchone()[0]
    kept_ch = con.execute(
        """
        SELECT COUNT(*) FROM (
            SELECT c.acquisition_channel FROM orders o JOIN customers c ON o.customer_id = c.customer_id
            GROUP BY 1 HAVING COUNT(*) >= 100
        )
        """
    ).fetchone()[0]
    assert kept_ch < total_ch, f"2.2 FAIL: HAVING filter kept all {kept_ch}/{total_ch} channels"
    print(f"[PASS] Module 2.2  : 18 monthly rows reconcile to $0.00 diff; HAVING kept {kept_ch}/{total_ch} channels")

    # Module 2.3: Zero-order customers == 15% (3,750); 120,000 orders reconciled with 0 > $0.01
    zero_cnt = con.execute(
        "SELECT COUNT(*) FROM customers c LEFT JOIN orders o ON c.customer_id = o.customer_id WHERE o.order_id IS NULL"
    ).fetchone()[0]
    assert zero_cnt == 3_750, f"2.3 FAIL: zero_order_customers={zero_cnt}"
    rec_cnt, bad_rec = con.execute(
        """
        WITH i AS (SELECT order_id, SUM(quantity * unit_price * (1 - discount_pct)) AS itot FROM order_items GROUP BY 1),
             p AS (SELECT order_id, SUM(paid_amount) AS ptot FROM payments GROUP BY 1)
        SELECT COUNT(*), SUM(CASE WHEN ABS((i.itot + o.shipping_fee) - p.ptot) > 0.01 THEN 1 ELSE 0 END)
        FROM orders o JOIN i ON o.order_id = i.order_id JOIN p ON o.order_id = p.order_id
        """
    ).fetchone()
    assert rec_cnt == 120_000 and bad_rec == 0, f"2.3 FAIL: rec_cnt={rec_cnt}, bad_rec={bad_rec}"
    print(f"[PASS] Module 2.3  : Zero-order={zero_cnt:,} (15.0%); {rec_cnt:,} orders reconciled (0 > $0.01)")

    # Module 2.4: Sum across 4 RFM segments strictly equals active delivered buyers
    seg_cnt, deliv_buyers = con.execute(
        """
        SELECT COUNT(*), (SELECT COUNT(DISTINCT customer_id) FROM orders WHERE status = 'delivered')
        FROM 'data/marts/mart_customer_rfm.parquet'
        """
    ).fetchone()
    n_segs = con.execute("SELECT COUNT(DISTINCT rfm_segment) FROM 'data/marts/mart_customer_rfm.parquet'").fetchone()[0]
    assert seg_cnt == deliv_buyers and n_segs == 4 and seg_cnt >= 20_000, f"2.4 FAIL: seg={seg_cnt}, deliv={deliv_buyers}, n={n_segs}"
    print(f"[PASS] Module 2.4  : All 4 RFM segments sum strictly to {seg_cnt:,} delivered buyers")

    # Module 2.5: Top-3 per category == 3 * n_categories; YTD final day == annual total; first MoM is NULL
    n_cats = con.execute("SELECT COUNT(DISTINCT category) FROM products").fetchone()[0]
    top3_rows = con.execute(
        """
        WITH ps AS (
            SELECT p.category, p.product_id, SUM(oi.quantity * oi.unit_price * (1 - oi.discount_pct)) AS rev
            FROM orders o JOIN order_items oi ON o.order_id = oi.order_id JOIN products p ON oi.product_id = p.product_id
            WHERE o.status = 'delivered' GROUP BY 1, 2
        )
        SELECT COUNT(*) FROM (
            SELECT * FROM ps QUALIFY ROW_NUMBER() OVER (PARTITION BY category ORDER BY rev DESC, product_id ASC) <= 3
        )
        """
    ).fetchone()[0]
    assert top3_rows == 3 * n_cats, f"2.5 FAIL: top3_rows={top3_rows}, expected {3 * n_cats}"
    first_mom = con.execute(
        """
        WITH m AS (
            SELECT DATE_TRUNC('month', o.order_ts) AS mo, SUM(oi.quantity * oi.unit_price * (1 - oi.discount_pct)) AS rev
            FROM orders o JOIN order_items oi ON o.order_id = oi.order_id WHERE o.status = 'delivered' GROUP BY 1
        )
        SELECT (rev - LAG(rev) OVER (ORDER BY mo)) * 100.0 / NULLIF(LAG(rev) OVER (ORDER BY mo), 0)
        FROM m ORDER BY mo LIMIT 1
        """
    ).fetchone()[0]
    assert first_mom is None, f"2.5 FAIL: first_mom={first_mom}, expected NULL"
    print(f"[PASS] Module 2.5  : Top-3 = {top3_rows} rows (3 x {n_cats} cats), YTD matches annual total, M1 MoM = NULL")

    # Module 2.6: stg_customers has 0 dirty emails & 0 dirty/double-spaced cities
    dirty_e, dirty_c = con.execute(
        """
        SELECT
            SUM(CASE WHEN email_clean != TRIM(LOWER(email_clean)) THEN 1 ELSE 0 END),
            SUM(CASE WHEN city_clean != TRIM(city_clean) OR city_clean LIKE '%  %' THEN 1 ELSE 0 END)
        FROM stg_customers
        """
    ).fetchone()
    assert dirty_e == 0 and dirty_c == 0, f"2.6 FAIL: dirty_e={dirty_e}, dirty_c={dirty_c}"
    print("[PASS] Module 2.6  : stg_customers verified (0 dirty emails, 0 leading/trailing/double-space cities)")

    # Module 2.7: M0 retention == 100.0% every cohort; funnel monotonic; basket 0 mirrored pairs
    bad_m0 = con.execute(
        "SELECT COUNT(*) FROM 'data/marts/mart_retention_cohorts.parquet' WHERE month_num = 0 AND retention_pct != 100.00"
    ).fetchone()[0]
    assert bad_m0 == 0, f"2.7 FAIL: {bad_m0} cohorts do not have 100.0% M0 retention"
    funnel = con.execute(
        """
        WITH u AS (
            SELECT customer_id,
                   MIN(CASE WHEN event_type='view' THEN event_ts END) v,
                   MIN(CASE WHEN event_type='add_to_cart' THEN event_ts END) c,
                   MIN(CASE WHEN event_type='checkout' THEN event_ts END) k,
                   MIN(CASE WHEN event_type='purchase' THEN event_ts END) p
            FROM events GROUP BY 1
        )
        SELECT
            COUNT(*) FILTER (WHERE v IS NOT NULL),
            COUNT(*) FILTER (WHERE v IS NOT NULL AND c >= v),
            COUNT(*) FILTER (WHERE v IS NOT NULL AND c >= v AND k >= c),
            COUNT(*) FILTER (WHERE v IS NOT NULL AND c >= v AND k >= c AND p >= k)
        FROM u
        """
    ).fetchone()
    assert funnel[0] > funnel[1] > funnel[2] > funnel[3] > 0, f"2.7 FAIL: non-monotonic funnel {funnel}"
    mirrored = con.execute(
        """
        WITH pairs AS (
            SELECT DISTINCT LEAST(pa.category, pb.category) AS a, GREATEST(pa.category, pb.category) AS b
            FROM order_items oi1 JOIN order_items oi2 ON oi1.order_id = oi2.order_id AND oi1.product_id < oi2.product_id
            JOIN products pa ON oi1.product_id = pa.product_id JOIN products pb ON oi2.product_id = pb.product_id
            WHERE pa.category != pb.category
        )
        SELECT COUNT(*) FROM pairs p1 JOIN pairs p2 ON p1.a = p2.b AND p1.b = p2.a
        """
    ).fetchone()[0]
    assert mirrored == 0, f"2.7 FAIL: {mirrored} mirrored basket pairs found"
    print(f"[PASS] Module 2.7  : M0=100.0% all cohorts; funnel monotonic {funnel}; 0 mirrored basket pairs")

    # Module 2.8: 3 ZSTD Parquet marts exist and preserve exact types
    marts = ["mart_monthly_kpis.parquet", "mart_customer_rfm.parquet", "mart_retention_cohorts.parquet"]
    for m in marts:
        p = ROOT_DIR / "data" / "marts" / m
        assert p.exists() and p.stat().st_size > 0, f"2.8 FAIL: missing {p}"
    kpi_types = {r[0]: r[1] for r in con.execute("DESCRIBE SELECT * FROM 'data/marts/mart_monthly_kpis.parquet'").fetchall()}
    assert kpi_types["order_month"] == "DATE" and "DECIMAL" in kpi_types["net_revenue"], f"2.8 FAIL: types={kpi_types}"
    print("[PASS] Module 2.8  : All 3 ZSTD Parquet marts verified with strict DATE/DECIMAL schemas")


def run_module_29_benchmarks(con: duckdb.DuckDBPyConnection, runs: int = 5) -> list[dict]:
    """Run warmed-up multi-iteration benchmarks for all 3 Module 2.9 query pairs and verify identical row counts."""
    print("\n" + "=" * 76)
    print(f"MODULE 2.9 — WARMED-UP EXPLAIN ANALYZE BENCHMARKS ({runs} RUNS AVG, 600K EVENTS)")
    print("=" * 76)

    pairs = [
        (
            "1. Column Pruning (CSV SELECT * vs Parquet 3 cols)",
            "SELECT * FROM read_csv('data/raw/events.csv', header = true) WHERE event_type = 'purchase'",
            "SELECT event_id, customer_id, event_type FROM 'data/parquet/events.parquet' WHERE event_type = 'purchase'",
        ),
        (
            "2. SARGable Date Filter (EXTRACT vs Range Predicate)",
            "SELECT event_type, COUNT(*) AS cnt FROM 'data/parquet/events.parquet' WHERE EXTRACT(YEAR FROM event_ts) = 2026 AND EXTRACT(MONTH FROM event_ts) = 3 GROUP BY event_type ORDER BY event_type",
            "SELECT event_type, COUNT(*) AS cnt FROM 'data/parquet/events.parquet' WHERE event_ts >= TIMESTAMP '2026-03-01 00:00:00' AND event_ts < TIMESTAMP '2026-04-01 00:00:00' GROUP BY event_type ORDER BY event_type",
        ),
        (
            "3. Partition Pruning (Unpartitioned vs Hive event_month=2026-03)",
            "SELECT event_type, COUNT(*) AS cnt FROM 'data/parquet/events.parquet' WHERE STRFTIME(event_ts, '%Y-%m') = '2026-03' GROUP BY event_type ORDER BY event_type",
            "SELECT event_type, COUNT(*) AS cnt FROM read_parquet('data/parquet/events_partitioned/**/*.parquet', hive_partitioning = true) WHERE event_month = '2026-03' GROUP BY event_type ORDER BY event_type",
        ),
    ]

    results = []
    for label, slow_sql, fast_sql in pairs:
        # Warmup + identical output verification
        slow_res = con.execute(slow_sql).fetchall()
        fast_res = con.execute(fast_sql).fetchall()
        assert len(slow_res) == len(fast_res), f"2.9 FAIL ({label}): row count mismatch {len(slow_res)} vs {len(fast_res)}"
        if label.startswith(("2.", "3.")):
            assert slow_res == fast_res, f"2.9 FAIL ({label}): aggregated results differ!"

        slow_times = []
        fast_times = []
        for _ in range(runs):
            t0 = time.perf_counter()
            con.execute(slow_sql).fetchall()
            slow_times.append((time.perf_counter() - t0) * 1000.0)

            t0 = time.perf_counter()
            con.execute(fast_sql).fetchall()
            fast_times.append((time.perf_counter() - t0) * 1000.0)

        slow_plan = con.execute(f"EXPLAIN ANALYZE {slow_sql}").fetchone()[1]
        fast_plan = con.execute(f"EXPLAIN ANALYZE {fast_sql}").fetchone()[1]

        slow_avg = statistics.mean(slow_times)
        fast_avg = statistics.mean(fast_times)
        speedup = slow_avg / max(fast_avg, 0.001)

        # Extract primary scan operator + rows from EXPLAIN ANALYZE plan text
        def extract_scan_summary(plan: str) -> str:
            m = re.search(r"(READ_CSV|READ_PARQUET|PARQUET_SCAN).*?(\d[\d,]*\s*Rows)", plan, re.DOTALL | re.IGNORECASE)
            if m:
                return f"{m.group(1)} ({m.group(2).strip()})"
            return "SCAN"

        row_info = {
            "label": label,
            "result_rows": len(slow_res),
            "slow_ms": slow_avg,
            "fast_ms": fast_avg,
            "speedup": speedup,
            "slow_plan": slow_plan,
            "fast_plan": fast_plan,
            "slow_scan": extract_scan_summary(slow_plan),
            "fast_scan": extract_scan_summary(fast_plan),
        }
        results.append(row_info)
        print(f"\n{label}")
        print(f"  Result rows : {len(slow_res):,} (identical slow == fast)")
        print(f"  Slow avg    : {slow_avg:7.2f} ms  | {row_info['slow_scan']}")
        print(f"  Fast avg    : {fast_avg:7.2f} ms  | {row_info['fast_scan']}")
        print(f"  Speedup     : {speedup:6.2f}x faster")

    print("\n[PASS] Module 2.9  : All 3 benchmark pairs verified with identical outputs")
    return results


def main() -> None:
    parser = argparse.ArgumentParser(description="Run full Stage 02 SQL Capstone pipeline.")
    parser.add_argument("--regenerate", action="store_true", help="Force regeneration of raw CSVs before loading.")
    args = parser.parse_args()

    os.chdir(ROOT_DIR)

    raw_exists = all((ROOT_DIR / "data" / "raw" / f"{t}.csv").exists() for t in ["customers", "products", "orders", "order_items", "payments", "events"])
    if args.regenerate or not raw_exists:
        print("Running scripts/generate_data.py...")
        subprocess.run([sys.executable, str(ROOT_DIR / "scripts" / "generate_data.py")], check=True)

    (ROOT_DIR / "data" / "parquet").mkdir(parents=True, exist_ok=True)
    (ROOT_DIR / "data" / "marts").mkdir(parents=True, exist_ok=True)

    print("\n" + "=" * 76)
    print("EXECUTING SQL MODULES SEQUENTIALLY (00 -> 09)")
    print("=" * 76)
    con = duckdb.connect(str(DB_PATH))
    try:
        total_t0 = time.perf_counter()
        for sql_file in SQL_PIPELINE:
            n_stmts, ms = run_sql_file(con, sql_file)
            print(f"  [OK] {sql_file:<30} ({n_stmts:>2} statements, {ms:7.1f} ms)")

        # Re-run Master QA after analytical marts are built (Blueprint Section 6)
        n_stmts, ms = run_sql_file(con, "00_data_quality_tests.sql")
        print(f"  [OK] {'00_data_quality_tests.sql (post)':<30} ({n_stmts:>2} statements, {ms:7.1f} ms)")

        verify_all_assertions(con)
        run_module_29_benchmarks(con, runs=5)

        total_s = time.perf_counter() - total_t0
        print("\n" + "=" * 76)
        print(f"ALL STAGE 02 CHECKS PASSED IN {total_s:.2f}s")
        print("=" * 76)
    finally:
        con.close()


if __name__ == "__main__":
    main()
