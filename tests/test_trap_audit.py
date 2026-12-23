"""
Module U7 — Automated pytest SQL Trap Audit & Production Guardrail Suite
========================================================================
Proves that our test harness deterministically catches 3 subtle, realistic
AI-generated SQL antipatterns BEFORE corrupted numbers reach stakeholders,
while confirming our production dbt marts, AI executive memo, Polars A/B test,
and Excel reconciliation workbook all pass with zero variance:

  * Trap 1: M:N Fan-Out Join (orders x order_items x payments) inflating paid revenue (+187%+)
  * Trap 2: Wrong AOV Denominator (dividing delivered revenue by COUNT(*) including cancelled/returned)
  * Trap 3: NOT IN (subquery) silently returning 0 rows due to NULLs in events.product_id
  * Guardrail 4: AI Executive Memo numeric parity checker catches hallucinated dollar values
  * Guardrail 5: Polars EDA + Checkout A/B test SRM, Z-test & Welch AOV guardrail integrity
  * Guardrail 6: Excel Executive Reconciliation Workbook live XLOOKUP/SUMIFS & zero error audit
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import duckdb
import openpyxl
import pytest

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from ai_digest.generate_exec_memo import (
    draft_deterministic_memo,
    extract_verified_kpis,
    verify_memo_numbers,
)
from analytics_py.ab_test_and_eda import run_checkout_ab_test, run_polars_eda

PARQUET_DIR = ROOT_DIR / "data" / "parquet"
DBT_DB = ROOT_DIR / "ecommerce_dbt.duckdb"
EXCEL_PATH = ROOT_DIR / "excel_reconciliation" / "E-Commerce_Exec_Reconciliation.xlsx"


@pytest.fixture(scope="module")
def parquet_con() -> duckdb.DuckDBPyConnection:
    con = duckdb.connect(":memory:")
    for tbl in ("customers", "products", "orders", "order_items", "payments", "events"):
        p = (PARQUET_DIR / f"{tbl}.parquet").as_posix()
        con.execute(f"CREATE VIEW {tbl} AS SELECT * FROM read_parquet('{p}')")
    yield con
    con.close()


@pytest.fixture(scope="module")
def dbt_con() -> duckdb.DuckDBPyConnection:
    assert DBT_DB.exists(), f"Missing {DBT_DB}. Run `dbt build --profiles-dir .` inside dbt_ecommerce/ first."
    con = duckdb.connect(str(DBT_DB), read_only=True)
    yield con
    con.close()


# =============================================================================
# TRAP 1: Naive M:N Fan-Out Join (orders JOIN order_items JOIN payments)
# =============================================================================
def test_trap_1_fanout_join_detected_and_dbt_passes(parquet_con: duckdb.DuckDBPyConnection, dbt_con: duckdb.DuckDBPyConnection) -> None:
    """
    Deliberately buggy AI-generated SQL joins 1:N order_items directly to 1:N payments,
    inflating reported paid revenue by ~+187% and multiplying order rows by ~2.5x.
    Assert our audit catches the inflation AND our production dbt mart reconciles to $0.00.
    """
    # Planted AI Bug #1: Naive M:N join without pre-aggregation
    buggy_rows, buggy_paid_rev = parquet_con.execute(
        """
        SELECT
            COUNT(*)                       AS inflated_rows,
            ROUND(SUM(p.paid_amount), 2)   AS inflated_paid_revenue
        FROM orders o
        JOIN order_items oi ON o.order_id = oi.order_id
        JOIN payments    p  ON o.order_id = p.order_id
        """
    ).fetchone()

    # Ground truth directly from payments table & orders table
    true_orders = parquet_con.execute("SELECT COUNT(*) FROM orders").fetchone()[0]
    true_paid_rev = float(parquet_con.execute("SELECT ROUND(SUM(paid_amount), 2) FROM payments").fetchone()[0])

    # Production dbt mart (fct_monthly_kpis + fct_orders)
    dbt_orders, dbt_paid_rev = dbt_con.execute(
        """
        SELECT
            SUM(total_orders)                 AS dbt_orders,
            CAST(ROUND(SUM(paid_revenue), 2) AS DOUBLE) AS dbt_paid_revenue
        FROM fct_monthly_kpis
        """
    ).fetchone()

    inflation_pct = (float(buggy_paid_rev) - true_paid_rev) / true_paid_rev * 100.0

    # Assert Trap 1 is decisively caught (massive row & revenue fan-out)
    assert buggy_rows > true_orders * 2.0, f"Expected M:N row explosion, got {buggy_rows} vs {true_orders}"
    assert inflation_pct > 150.0, f"Expected >150% fan-out inflation (~187%), got {inflation_pct:.2f}%"

    # Assert production dbt model passes with exact 1:1 row grain & $0.00 reconciliation variance
    assert int(dbt_orders) == int(true_orders)
    assert abs(float(dbt_paid_rev) - true_paid_rev) <= 0.01, (
        f"Production dbt paid_revenue drifted: dbt={dbt_paid_rev} vs true={true_paid_rev}"
    )


# =============================================================================
# TRAP 2: Wrong AOV Denominator (COUNT(*) including cancelled & returned orders)
# =============================================================================
def test_trap_2_wrong_aov_denominator_detected_and_dbt_passes(parquet_con: duckdb.DuckDBPyConnection, dbt_con: duckdb.DuckDBPyConnection) -> None:
    """
    Deliberately buggy AI-generated SQL computes delivered AOV by dividing delivered
    revenue by COUNT(*) across ALL orders (including 9% cancelled and 7% returned),
    silently understating AOV by ~16%.
    Assert our audit catches this bug AND production dbt weighted AOV passes within $0.01.
    """
    # Planted AI Bug #2: Dividing delivered revenue by COUNT(*) of all orders
    buggy_aov = float(
        parquet_con.execute(
            """
            WITH order_net AS (
                SELECT order_id, SUM(quantity * unit_price * (1 - discount_pct)) AS net_rev
                FROM order_items
                GROUP BY order_id
            )
            SELECT ROUND(
                SUM(CASE WHEN o.status = 'delivered' THEN n.net_rev ELSE 0 END) * 1.0 / COUNT(*),
                2
            ) AS buggy_aov
            FROM orders o
            JOIN order_net n ON o.order_id = n.order_id
            """
        ).fetchone()[0]
    )

    # Exact ground-truth weighted delivered AOV
    true_aov = float(
        parquet_con.execute(
            """
            WITH order_net AS (
                SELECT order_id, SUM(quantity * unit_price * (1 - discount_pct)) AS net_rev
                FROM order_items
                GROUP BY order_id
            )
            SELECT ROUND(
                SUM(n.net_rev) * 1.0 / COUNT(*),
                2
            ) AS true_delivered_aov
            FROM orders o
            JOIN order_net n ON o.order_id = n.order_id
            WHERE o.status = 'delivered'
            """
        ).fetchone()[0]
    )

    # Production dbt weighted AOV from fct_monthly_kpis
    dbt_aov = float(
        dbt_con.execute(
            """
            SELECT CAST(
                ROUND(SUM(delivered_net_revenue) * 1.0 / SUM(delivered_orders), 2)
                AS DOUBLE
            )
            FROM fct_monthly_kpis
            """
        ).fetchone()[0]
    )

    aov_understatement_pct = (true_aov - buggy_aov) / true_aov * 100.0

    # Assert Trap 2 is decisively caught (~16% systematic AOV understatement)
    assert aov_understatement_pct > 12.0, (
        f"Expected >12% AOV denominator understatement (~16%), got {aov_understatement_pct:.2f}%"
    )

    # Assert production dbt model matches exact weighted AOV within $0.01
    assert abs(dbt_aov - true_aov) <= 0.01, f"dbt AOV mismatch: {dbt_aov} vs {true_aov}"


# =============================================================================
# TRAP 3: NOT IN (subquery) Silently Returning 0 Rows Due to Leaked NULLs
# =============================================================================
def test_trap_3_not_in_null_propagation_detected_and_prod_passes(parquet_con: duckdb.DuckDBPyConnection, dbt_con: duckdb.DuckDBPyConnection) -> None:
    """
    Deliberately buggy AI-generated SQL tries to list catalog SKUs with zero purchase
    events in the last 7 days using `WHERE product_id NOT IN (SELECT product_id FROM events ...)`.
    Because ~45% of purchase events have `product_id IS NULL` (cart-level telemetry),
    SQL three-valued logic evaluates every row to UNKNOWN and silently returns 0 rows.
    Assert our audit catches the 0-row failure AND `NOT EXISTS` returns exact unpurchased SKUs.
    """
    # Confirm events table actually contains NULL product_ids in the target window
    null_purchase_events = parquet_con.execute(
        """
        SELECT COUNT(*)
        FROM events
        WHERE event_type = 'purchase'
          AND event_ts >= TIMESTAMP '2026-06-24 00:00:00'
          AND product_id IS NULL
        """
    ).fetchone()[0]
    assert null_purchase_events > 0, "Expected NULL product_ids in cart-level purchase events"

    # Planted AI Bug #3: NOT IN (subquery) with leaked NULLs -> silently returns 0 rows!
    buggy_unpurchased_cnt = parquet_con.execute(
        """
        SELECT COUNT(*)
        FROM products
        WHERE product_id NOT IN (
            SELECT product_id
            FROM events
            WHERE event_type = 'purchase'
              AND event_ts >= TIMESTAMP '2026-06-24 00:00:00'
        )
        """
    ).fetchone()[0]

    # Production-safe anti-join via NOT EXISTS (immune to NULL propagation)
    safe_unpurchased_cnt = parquet_con.execute(
        """
        SELECT COUNT(*)
        FROM products p
        WHERE NOT EXISTS (
            SELECT 1
            FROM events e
            WHERE e.product_id = p.product_id
              AND e.event_type = 'purchase'
              AND e.event_ts >= TIMESTAMP '2026-06-24 00:00:00'
        )
        """
    ).fetchone()[0]

    # Cross-check against explicit IS NOT NULL subquery filter
    explicit_nonnull_cnt = parquet_con.execute(
        """
        SELECT COUNT(*)
        FROM products
        WHERE product_id NOT IN (
            SELECT product_id
            FROM events
            WHERE event_type = 'purchase'
              AND event_ts >= TIMESTAMP '2026-06-24 00:00:00'
              AND product_id IS NOT NULL
        )
        """
    ).fetchone()[0]

    # Assert Trap 3 silently fails with 0 rows while production-safe SQL recovers all unpurchased SKUs
    assert buggy_unpurchased_cnt == 0, f"Expected NOT IN trap to return 0 rows, got {buggy_unpurchased_cnt}"
    assert safe_unpurchased_cnt > 100, f"Expected >100 unpurchased SKUs in final 7 days, got {safe_unpurchased_cnt}"
    assert safe_unpurchased_cnt == explicit_nonnull_cnt


# =============================================================================
# GUARDRAIL 4: AI Executive Memo Numeric Parity & Hallucination Rejection
# =============================================================================
def test_ai_memo_numeric_parity_and_hallucination_rejection() -> None:
    """
    Verify that every quoted dollar figure in the AI executive memo reconciles to
    source dbt marts within $0.01 AND that injecting a +$100 hallucination fails the gate.
    """
    kpis = extract_verified_kpis()
    memo_text = draft_deterministic_memo(kpis)
    audit = verify_memo_numbers(memo_text, kpis, tolerance_usd=0.01)

    assert audit["passed"], f"Grounded memo failed numeric parity check: {audit['mismatched']}"
    assert audit["total_dollar_figures_checked"] >= 10

    # Also verify committed sample_ai_memo.md against committed verified_kpis.json
    committed_memo = ROOT_DIR / "ai_digest" / "sample_ai_memo.md"
    committed_kpis = ROOT_DIR / "ai_digest" / "verified_kpis.json"
    if committed_memo.exists() and committed_kpis.exists():
        saved_kpis = json.loads(committed_kpis.read_text(encoding="utf-8"))
        saved_audit = verify_memo_numbers(committed_memo.read_text(encoding="utf-8"), saved_kpis, tolerance_usd=0.01)
        assert saved_audit["passed"], f"Committed sample_ai_memo.md drifted: {saved_audit['mismatched']}"

    # Prove the gate catches a subtle LLM numeric hallucination
    hallucinated_memo = memo_text + "\nHallucinated forecast: $9,876,543.21 incremental bonus."
    hallucinated_audit = verify_memo_numbers(hallucinated_memo, kpis, tolerance_usd=0.01)
    assert not hallucinated_audit["passed"], "Numeric gate failed to catch injected hallucinated dollar figure!"
    assert any(item["token"] == "$9,876,543.21" for item in hallucinated_audit["mismatched"])


# =============================================================================
# GUARDRAIL 5: Polars EDA & Checkout A/B Test Integrity (< 3s, SRM Pass)
# =============================================================================
def test_polars_eda_and_ab_test_guardrails() -> None:
    """Verify Polars lazy EDA and Checkout A/B test pass SRM, hand-check formulas & AOV guardrail."""
    eda = run_polars_eda()
    ab = run_checkout_ab_test(simulated_lift_pp=1.2)

    assert eda["q4_seasonality"]["q4_vs_baseline_lift_pct"] > 10.0
    assert ab["srm_check"]["passed"] is True
    assert ab["srm_check"]["p_value"] > 0.01
    assert ab["primary_metric_cvr"]["formula_handcheck_verified"] is True
    assert ab["guardrail_metric_aov"]["guardrail_passed"] is True


# =============================================================================
# GUARDRAIL 6: Excel Executive Reconciliation Workbook Audit
# =============================================================================
def test_excel_workbook_structure_formulas_and_zero_errors() -> None:
    """Verify 3 tabs, live XLOOKUP/SUMIFS formulas, zero error tokens, and PASS status."""
    assert EXCEL_PATH.exists(), f"Missing workbook {EXCEL_PATH}"
    assert EXCEL_PATH.stat().st_size < 100 * 1024, "Workbook should stay lightweight (<100 KB)"

    wb_formulas = openpyxl.load_workbook(EXCEL_PATH, data_only=False)
    assert wb_formulas.sheetnames == ["Exec_Summary", "Monthly_Data", "QA_Check"]

    all_formulas = []
    for ws in wb_formulas.worksheets:
        for row in ws.iter_rows(values_only=True):
            for val in row:
                if isinstance(val, str) and val.startswith("="):
                    all_formulas.append(val)

    assert any("XLOOKUP" in f for f in all_formulas), "Expected live XLOOKUP formulas in workbook"
    assert any("SUMIFS" in f for f in all_formulas), "Expected live SUMIFS formulas in workbook"
    assert not any("VLOOKUP" in f for f in all_formulas), "Use XLOOKUP/SUMIFS instead of VLOOKUP"

    # Verify evaluated cached values (saved by Excel 365) contain zero formula errors & all PASS
    wb_vals = openpyxl.load_workbook(EXCEL_PATH, data_only=True)
    error_tokens = ("#REF!", "#VALUE!", "#DIV/0!", "#NAME?", "#N/A", "#NUM!", "#NULL!")
    for ws in wb_vals.worksheets:
        for row in ws.iter_rows(values_only=True):
            for val in row:
                if isinstance(val, str):
                    assert not any(err in val for err in error_tokens), f"Excel error found in {ws.title}: {val}"

    qa_ws = wb_vals["QA_Check"]
    for r in range(5, 12):
        assert qa_ws.cell(row=r, column=6).value == "PASS", f"QA_Check row {r} did not evaluate to PASS"
    assert qa_ws.cell(row=13, column=6).value == "PASS"
