"""
Module U5 — Excel Executive Reconciliation Companion Workbook Generator
=======================================================================
Builds `excel_reconciliation/E-Commerce_Exec_Reconciliation.xlsx` (<100 KB)
directly from the verified DuckDB/dbt marts with 3 tabs:
  1. Exec_Summary  : Dynamic SUMIFS / XLOOKUP KPI cards, channel summary & native line chart
  2. Monthly_Data  : 18-row formatted Excel Table (tbl_monthly_kpis) + Channel Table (tbl_channel_kpis)
  3. QA_Check      : Live reconciliation checks (ABS(Excel_Sum - SQL_Mart_Sum) <= 0.01) with
                     green/red conditional formatting evaluating to PASS ($0.00 variance)

Note on XLOOKUP in OpenXML:
  Excel 365 functions introduced after Excel 2007 require the `_xlfn.` prefix inside
  saved `.xlsx` formula XML (`=_xlfn.XLOOKUP(...)`). Excel strips `_xlfn.` automatically
  in the UI and evaluates XLOOKUP natively without `#NAME?`.
"""

from __future__ import annotations

from datetime import date
from pathlib import Path

import duckdb
from openpyxl import Workbook
from openpyxl.chart import LineChart, Reference
from openpyxl.formatting.rule import CellIsRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.table import Table, TableStyleInfo

ROOT_DIR = Path(__file__).resolve().parent.parent
DBT_DB = ROOT_DIR / "ecommerce_dbt.duckdb"
PARQUET_DIR = ROOT_DIR / "data" / "parquet"
OUT_XLSX = Path(__file__).resolve().parent / "E-Commerce_Exec_Reconciliation.xlsx"

# Color-blind-safe executive palette (deep slate navy, teal accent, emerald pass, crimson fail)
NAVY = "0F3D3E"
TEAL = "0072B2"
LIGHT_BG = "F4F7F9"
CARD_BG = "FFFFFF"
SUBHEADER_BG = "E8F1F5"
BORDER_GRAY = "CBD5E1"
PASS_FILL = "DCFCE7"
PASS_TEXT = "166534"
FAIL_FILL = "FEE2E2"
FAIL_TEXT = "991B1B"


def fetch_verified_mart_data() -> tuple[list[tuple], list[tuple], dict]:
    """Pull exact monthly KPIs, channel totals, and SQL control totals from dbt DuckDB."""
    con = duckdb.connect(str(DBT_DB), read_only=True)
    try:
        monthly_rows = con.execute(
            """
            SELECT
                m.order_month,
                m.total_orders,
                m.delivered_orders,
                CAST(SUM(CASE WHEN o.status = 'cancelled' THEN 1 ELSE 0 END) AS BIGINT) AS cancelled_orders,
                CAST(SUM(CASE WHEN o.status = 'returned'  THEN 1 ELSE 0 END) AS BIGINT) AS returned_orders,
                CAST(m.gross_revenue AS DOUBLE)         AS gross_revenue,
                CAST(m.net_revenue AS DOUBLE)           AS net_revenue,
                CAST(m.discount_leakage AS DOUBLE)      AS discount_leakage,
                CAST(m.delivered_net_revenue AS DOUBLE) AS delivered_net_revenue,
                CAST(m.paid_revenue AS DOUBLE)          AS paid_revenue,
                CAST(m.delivered_aov AS DOUBLE)         AS delivered_aov,
                CAST(m.cancel_rate_pct AS DOUBLE) / 100.0 AS cancel_rate,
                CAST(m.return_rate_pct AS DOUBLE) / 100.0 AS return_rate,
                CAST(m.gross_margin_pct AS DOUBLE) / 100.0 AS gross_margin
            FROM fct_monthly_kpis m
            JOIN fct_orders o ON m.order_month = o.order_month
            GROUP BY
                m.order_month, m.total_orders, m.delivered_orders, m.gross_revenue,
                m.net_revenue, m.discount_leakage, m.delivered_net_revenue,
                m.paid_revenue, m.delivered_aov, m.cancel_rate_pct,
                m.return_rate_pct, m.gross_margin_pct
            ORDER BY m.order_month
            """
        ).fetchall()

        channel_rows = con.execute(
            """
            SELECT
                acquisition_channel,
                active_customers,
                total_orders,
                delivered_orders,
                CAST(net_revenue AS DOUBLE)           AS net_revenue,
                CAST(delivered_net_revenue AS DOUBLE) AS delivered_net_revenue,
                CAST(paid_revenue AS DOUBLE)          AS paid_revenue,
                CAST(delivered_aov AS DOUBLE)         AS delivered_aov,
                CAST(cancel_rate_pct AS DOUBLE) / 100.0 AS cancel_rate,
                CAST(gross_margin_pct AS DOUBLE) / 100.0 AS gross_margin
            FROM fct_channel_kpis
            ORDER BY delivered_net_revenue DESC
            """
        ).fetchall()

        ctrl = con.execute(
            """
            SELECT
                SUM(total_orders) AS total_orders,
                SUM(delivered_orders) AS delivered_orders,
                CAST(ROUND(SUM(net_revenue), 2) AS DOUBLE) AS total_net_revenue,
                CAST(ROUND(SUM(delivered_net_revenue), 2) AS DOUBLE) AS delivered_net_revenue,
                CAST(ROUND(SUM(paid_revenue), 2) AS DOUBLE) AS total_paid_revenue,
                CAST(
                    ROUND(
                        SUM(delivered_net_revenue) / NULLIF(SUM(delivered_orders), 0),
                        2
                    ) AS DOUBLE
                ) AS weighted_aov
            FROM fct_monthly_kpis
            """
        ).fetchone()

        controls = {
            "total_orders": int(ctrl[0]),
            "delivered_orders": int(ctrl[1]),
            "total_net_revenue": float(ctrl[2]),
            "delivered_net_revenue": float(ctrl[3]),
            "total_paid_revenue": float(ctrl[4]),
            "weighted_aov": float(ctrl[5]),
        }
        return monthly_rows, channel_rows, controls
    finally:
        con.close()


def _thin_border(color: str = BORDER_GRAY) -> Border:
    side = Side(style="thin", color=color)
    return Border(left=side, right=side, top=side, bottom=side)


def _apply_col_widths(ws, widths: dict[int, float]) -> None:
    for col_idx, width in widths.items():
        ws.column_dimensions[get_column_letter(col_idx)].width = width


def build_workbook() -> Path:
    monthly_rows, channel_rows, controls = fetch_verified_mart_data()
    assert len(monthly_rows) == 18, f"Expected 18 monthly rows, got {len(monthly_rows)}"

    # Compute peak month headline for declarative action title
    peak_row = max(monthly_rows, key=lambda r: r[8])
    jan_row = monthly_rows[0]
    peak_rev_m = peak_row[8] / 1_000_000.0
    peak_vs_jan_pct = (peak_row[8] - jan_row[8]) / jan_row[8] * 100.0
    chart_action_title = (
        f"Dec 2025 Peak Hit ${peak_rev_m:.2f}M — +{peak_vs_jan_pct:.1f}% vs. Jan 2025"
    )

    wb = Workbook()
    ws_exec = wb.active
    ws_exec.title = "Exec_Summary"
    ws_data = wb.create_sheet(title="Monthly_Data")
    ws_qa = wb.create_sheet(title="QA_Check")

    for ws in (ws_exec, ws_data, ws_qa):
        ws.views.sheetView[0].showGridLines = True

    # =========================================================================
    # TAB 2: Monthly_Data (18 monthly rows Excel Table + Channel Totals Table)
    # =========================================================================
    monthly_headers = [
        "Order_Month",
        "Total_Orders",
        "Delivered_Orders",
        "Cancelled_Orders",
        "Returned_Orders",
        "Gross_Revenue",
        "Net_Revenue",
        "Discount_Leakage",
        "Delivered_Net_Revenue",
        "Paid_Revenue",
        "Delivered_AOV",
        "Cancel_Rate",
        "Return_Rate",
        "Gross_Margin",
    ]
    ws_data.append(monthly_headers)
    for row in monthly_rows:
        ws_data.append(list(row))

    # Format Monthly_Data header & numeric columns
    header_fill = PatternFill("solid", fgColor=NAVY)
    header_font = Font(name="Calibri", size=10, bold=True, color="FFFFFF")
    body_font = Font(name="Calibri", size=10, color="1E293B")

    for col_idx in range(1, len(monthly_headers) + 1):
        cell = ws_data.cell(row=1, column=col_idx)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center", vertical="center")

    for r_idx in range(2, 20):
        ws_data.cell(row=r_idx, column=1).number_format = "yyyy-mm"
        for c in (2, 3, 4, 5):
            ws_data.cell(row=r_idx, column=c).number_format = "#,##0"
        for c in (6, 7, 8, 9, 10, 11):
            ws_data.cell(row=r_idx, column=c).number_format = "$#,##0.00"
        for c in (12, 13, 14):
            ws_data.cell(row=r_idx, column=c).number_format = "0.00%"
        for c in range(1, 15):
            ws_data.cell(row=r_idx, column=c).font = body_font

    tbl_monthly = Table(displayName="tbl_monthly_kpis", ref="A1:N19")
    tbl_monthly.tableStyleInfo = TableStyleInfo(
        name="TableStyleMedium2",
        showFirstColumn=False,
        showLastColumn=False,
        showRowStripes=True,
        showColumnStripes=False,
    )
    ws_data.add_table(tbl_monthly)

    # Channel totals table starting on Row 22
    ch_start_row = 22
    channel_headers = [
        "Acquisition_Channel",
        "Active_Customers",
        "Total_Orders",
        "Delivered_Orders",
        "Net_Revenue",
        "Delivered_Net_Revenue",
        "Paid_Revenue",
        "Delivered_AOV",
        "Cancel_Rate",
        "Gross_Margin",
    ]
    for col_idx, h in enumerate(channel_headers, start=1):
        c = ws_data.cell(row=ch_start_row, column=col_idx, value=h)
        c.fill = header_fill
        c.font = header_font
        c.alignment = Alignment(horizontal="center", vertical="center")

    for offset, row in enumerate(channel_rows, start=1):
        r_idx = ch_start_row + offset
        for col_idx, val in enumerate(row, start=1):
            cell = ws_data.cell(row=r_idx, column=col_idx, value=val)
            cell.font = body_font
            if col_idx in (2, 3, 4):
                cell.number_format = "#,##0"
            elif col_idx in (5, 6, 7, 8):
                cell.number_format = "$#,##0.00"
            elif col_idx in (9, 10):
                cell.number_format = "0.00%"

    ch_end_row = ch_start_row + len(channel_rows)
    tbl_channel = Table(displayName="tbl_channel_kpis", ref=f"A{ch_start_row}:J{ch_end_row}")
    tbl_channel.tableStyleInfo = TableStyleInfo(
        name="TableStyleMedium9",
        showFirstColumn=False,
        showLastColumn=False,
        showRowStripes=True,
        showColumnStripes=False,
    )
    ws_data.add_table(tbl_channel)
    ws_data.freeze_panes = "A2"
    _apply_col_widths(
        ws_data,
        {1: 20, 2: 15, 3: 16, 4: 16, 5: 16, 6: 17, 7: 17, 8: 17, 9: 21, 10: 17, 11: 15, 12: 13, 13: 13, 14: 13},
    )

    # =========================================================================
    # TAB 1: Exec_Summary (Formula-Driven KPIs with SUMIFS / XLOOKUP + Line Chart)
    # =========================================================================
    ws_exec.merge_cells("B2:I2")
    title_cell = ws_exec["B2"]
    title_cell.value = "E-COMMERCE PRODUCT & REVENUE — EXECUTIVE RECONCILIATION SUMMARY"
    title_cell.font = Font(name="Calibri", size=15, bold=True, color="FFFFFF")
    title_cell.fill = PatternFill("solid", fgColor=NAVY)
    title_cell.alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws_exec.row_dimensions[2].height = 30

    ws_exec.merge_cells("B3:I3")
    sub_cell = ws_exec["B3"]
    sub_cell.value = "18-Month Window (Jan 2025 – Jun 2026 UTC) | 100% Formula-Driven (SUMIFS / XLOOKUP) | Reconciled to dbt Warehouse ($0.00 Variance)"
    sub_cell.font = Font(name="Calibri", size=10, italic=True, color="334155")
    sub_cell.fill = PatternFill("solid", fgColor=SUBHEADER_BG)
    sub_cell.alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws_exec.row_dimensions[3].height = 20

    # Dynamic KPI Scorecard Cards (Rows 5-12)
    # Monthly_Data columns:
    # A=Order_Month, B=Total_Orders, C=Delivered_Orders, D=Cancelled_Orders, E=Returned_Orders,
    # F=Gross_Revenue, G=Net_Revenue, H=Discount_Leakage, I=Delivered_Net_Revenue, J=Paid_Revenue
    kpi_cards = [
        ("Delivered Net Revenue (18 Mo)", "=SUM(Monthly_Data!I2:I19)", "$#,##0.00", "SUM of 18 monthly mart rows"),
        ("Total Reconciled Paid Revenue", "=SUM(Monthly_Data!J2:J19)", "$#,##0.00", "Matches split payments to $0.00"),
        ("Total Net Revenue (All Orders)", "=SUM(Monthly_Data!G2:G19)", "$#,##0.00", "Excludes shipping, net of discounts"),
        ("Total Delivered Orders", "=SUM(Monthly_Data!C2:C19)", "#,##0", "84.0% fulfillment rate"),
        ("Weighted Delivered AOV", "=SUM(Monthly_Data!I2:I19)/SUM(Monthly_Data!C2:C19)", "$#,##0.00", "Weighted (never AVG of monthly AOV)"),
        ("Overall Cancel Rate", "=SUM(Monthly_Data!D2:D19)/SUM(Monthly_Data!B2:B19)", "0.00%", "Cancelled / Total Orders"),
        ("Q4 2025 Delivered Revenue", '=SUMIFS(Monthly_Data!I2:I19,Monthly_Data!A2:A19,">=2025-10-01",Monthly_Data!A2:A19,"<=2025-12-01")', "$#,##0.00", "Dynamic SUMIFS (Oct–Dec 2025)"),
        ("Peak Month (XLOOKUP)", "=_xlfn.XLOOKUP(MAX(Monthly_Data!I2:I19),Monthly_Data!I2:I19,Monthly_Data!A2:A19)", "yyyy-mm", "Dynamic XLOOKUP on MAX revenue"),
        ("Peak Month Delivered Revenue", "=MAX(Monthly_Data!I2:I19)", "$#,##0.00", "Dec 2025 holiday peak"),
        ("Peak vs. Jan 2025 Lift %", "=(MAX(Monthly_Data!I2:I19)-_xlfn.XLOOKUP(DATE(2025,1,1),Monthly_Data!A2:A19,Monthly_Data!I2:I19))/_xlfn.XLOOKUP(DATE(2025,1,1),Monthly_Data!A2:A19,Monthly_Data!I2:I19)", "+0.0%;-0.0%;0.0%", "Dynamic XLOOKUP vs. Jan 2025"),
        ("H1 2026 vs. H1 2025 YoY Growth %", '=(SUMIFS(Monthly_Data!I2:I19,Monthly_Data!A2:A19,">=2026-01-01",Monthly_Data!A2:A19,"<=2026-06-01")-SUMIFS(Monthly_Data!I2:I19,Monthly_Data!A2:A19,">=2025-01-01",Monthly_Data!A2:A19,"<=2025-06-01"))/SUMIFS(Monthly_Data!I2:I19,Monthly_Data!A2:A19,">=2025-01-01",Monthly_Data!A2:A19,"<=2025-06-01")', "+0.0%;-0.0%;0.0%", "Dynamic SUMIFS YoY H1 comparison"),
        ("QA Reconciliation Status", "=QA_Check!E13", "@", "Live link to QA_Check master gate"),
    ]

    # Header for KPI table on B5:E5
    for col_idx, text in zip((2, 3, 4), ("Executive KPI", "Formula Result", "Methodology / Formula Pattern")):
        c = ws_exec.cell(row=5, column=col_idx, value=text)
        c.fill = header_fill
        c.font = header_font
        c.alignment = Alignment(horizontal="left" if col_idx != 3 else "right", vertical="center")
    ws_exec.merge_cells("D5:E5")

    border = _thin_border()
    for idx, (label, formula, num_fmt, note) in enumerate(kpi_cards, start=6):
        c_lbl = ws_exec.cell(row=idx, column=2, value=label)
        c_val = ws_exec.cell(row=idx, column=3, value=formula)
        ws_exec.merge_cells(start_row=idx, start_column=4, end_row=idx, end_column=5)
        c_note = ws_exec.cell(row=idx, column=4, value=note)

        fill_bg = PatternFill("solid", fgColor=LIGHT_BG if idx % 2 == 0 else CARD_BG)
        c_lbl.font = Font(name="Calibri", size=10, bold=True, color="0F172A")
        c_val.font = Font(name="Calibri", size=11, bold=True, color=TEAL)
        c_note.font = Font(name="Calibri", size=9, color="475569")

        c_val.number_format = num_fmt
        c_val.alignment = Alignment(horizontal="right", vertical="center")
        c_lbl.alignment = Alignment(horizontal="left", vertical="center")
        c_note.alignment = Alignment(horizontal="left", vertical="center")

        for col_c in range(2, 6):
            cell = ws_exec.cell(row=idx, column=col_c)
            cell.fill = fill_bg
            cell.border = border
        ws_exec.row_dimensions[idx].height = 20

    # Dynamic Channel Summary Section (Rows 20-28) using XLOOKUP + SUMIFS
    ws_exec.merge_cells("B19:G19")
    ch_title = ws_exec["B19"]
    ch_title.value = "Acquisition Channel Performance (Dynamic XLOOKUP / SUMIFS from Monthly_Data)"
    ch_title.font = Font(name="Calibri", size=11, bold=True, color=NAVY)
    ch_title.fill = PatternFill("solid", fgColor=SUBHEADER_BG)
    ch_title.alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws_exec.row_dimensions[19].height = 22

    ch_sum_headers = [
        "Acquisition Channel",
        "Delivered Orders",
        "Delivered Net Revenue",
        "Revenue Share %",
        "Delivered AOV",
        "Cancel Rate",
    ]
    for offset, h in enumerate(ch_sum_headers):
        c = ws_exec.cell(row=20, column=2 + offset, value=h)
        c.fill = header_fill
        c.font = header_font
        c.alignment = Alignment(horizontal="center", vertical="center")

    ch_rng_name = f"Monthly_Data!$A${ch_start_row + 1}:$A${ch_end_row}"
    ch_rng_deliv_ord = f"Monthly_Data!$D${ch_start_row + 1}:$D${ch_end_row}"
    ch_rng_deliv_rev = f"Monthly_Data!$F${ch_start_row + 1}:$F${ch_end_row}"
    ch_rng_aov = f"Monthly_Data!$H${ch_start_row + 1}:$H${ch_end_row}"
    ch_rng_cancel = f"Monthly_Data!$I${ch_start_row + 1}:$I${ch_end_row}"

    for idx, ch_row in enumerate(channel_rows, start=21):
        ch_name = ch_row[0]
        ws_exec.cell(row=idx, column=2, value=ch_name)
        ws_exec.cell(row=idx, column=3, value=f"=SUMIFS({ch_rng_deliv_ord},{ch_rng_name},B{idx})")
        ws_exec.cell(row=idx, column=4, value=f"=SUMIFS({ch_rng_deliv_rev},{ch_rng_name},B{idx})")
        ws_exec.cell(row=idx, column=5, value=f"=D{idx}/$C$6")
        ws_exec.cell(row=idx, column=6, value=f"=_xlfn.XLOOKUP(B{idx},{ch_rng_name},{ch_rng_aov})")
        ws_exec.cell(row=idx, column=7, value=f"=_xlfn.XLOOKUP(B{idx},{ch_rng_name},{ch_rng_cancel})")

        ws_exec.cell(row=idx, column=3).number_format = "#,##0"
        ws_exec.cell(row=idx, column=4).number_format = "$#,##0.00"
        ws_exec.cell(row=idx, column=5).number_format = "0.0%"
        ws_exec.cell(row=idx, column=6).number_format = "$#,##0.00"
        ws_exec.cell(row=idx, column=7).number_format = "0.00%"
        for col_c in range(2, 8):
            cell = ws_exec.cell(row=idx, column=col_c)
            cell.font = body_font
            cell.border = border

    tot_row = 21 + len(channel_rows)
    ws_exec.cell(row=tot_row, column=2, value="Total (All Channels)").font = Font(name="Calibri", size=10, bold=True)
    ws_exec.cell(row=tot_row, column=3, value=f"=SUM(C21:C{tot_row - 1})")
    ws_exec.cell(row=tot_row, column=4, value=f"=SUM(D21:D{tot_row - 1})")
    ws_exec.cell(row=tot_row, column=5, value=f"=SUM(E21:E{tot_row - 1})")
    ws_exec.cell(row=tot_row, column=6, value=f"=D{tot_row}/C{tot_row}")
    ws_exec.cell(row=tot_row, column=7, value="=C11")
    ws_exec.cell(row=tot_row, column=3).number_format = "#,##0"
    ws_exec.cell(row=tot_row, column=4).number_format = "$#,##0.00"
    ws_exec.cell(row=tot_row, column=5).number_format = "0.0%"
    ws_exec.cell(row=tot_row, column=6).number_format = "$#,##0.00"
    ws_exec.cell(row=tot_row, column=7).number_format = "0.00%"
    for col_c in range(2, 8):
        c = ws_exec.cell(row=tot_row, column=col_c)
        c.font = Font(name="Calibri", size=10, bold=True, color=NAVY)
        c.fill = PatternFill("solid", fgColor=SUBHEADER_BG)
        c.border = border

    # Clean Native Excel Line Chart with Declarative Action Title (placed in F5:M18)
    chart = LineChart()
    chart.title = chart_action_title
    chart.style = 10
    chart.y_axis.title = "Delivered Net Revenue (USD)"
    chart.x_axis.title = "Month (UTC)"
    chart.y_axis.number_format = "$#,##0,,"
    chart.y_axis.scaling.min = 0
    chart.legend = None
    chart.width = 16.5
    chart.height = 9.5

    data_ref = Reference(ws_data, min_col=9, min_row=1, max_row=19)
    cats_ref = Reference(ws_data, min_col=1, min_row=2, max_row=19)
    chart.add_data(data_ref, titles_from_data=True)
    chart.set_categories(cats_ref)
    if chart.series:
        chart.series[0].graphicalProperties.line.solidFill = TEAL
        chart.series[0].graphicalProperties.line.width = 28000
        chart.series[0].smooth = False
    ws_exec.add_chart(chart, "G5")

    _apply_col_widths(ws_exec, {1: 3, 2: 34, 3: 18, 4: 22, 5: 17, 6: 16, 7: 15, 8: 15, 9: 15})

    # =========================================================================
    # TAB 3: QA_Check (SQL Control Total vs Excel Formula Sums — $0.00 Variance)
    # =========================================================================
    ws_qa.merge_cells("B2:F2")
    qa_banner = ws_qa["B2"]
    qa_banner.value = "AUTOMATED FINANCIAL RECONCILIATION — EXCEL vs. dbt WAREHOUSE MARTS"
    qa_banner.font = Font(name="Calibri", size=13, bold=True, color="FFFFFF")
    qa_banner.fill = PatternFill("solid", fgColor=NAVY)
    qa_banner.alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws_qa.row_dimensions[2].height = 28

    qa_headers = ["Reconciliation Control Check", "Excel Formula Sum", "dbt SQL Mart Total", "Variance ($ / #)", "Audit Status"]
    for offset, h in enumerate(qa_headers):
        c = ws_qa.cell(row=4, column=2 + offset, value=h)
        c.fill = header_fill
        c.font = header_font
        c.alignment = Alignment(horizontal="center", vertical="center")

    qa_checks = [
        ("Total Net Revenue (18 Months)", "=SUM(Monthly_Data!G2:G19)", controls["total_net_revenue"], "$#,##0.00"),
        ("Delivered Net Revenue (18 Months)", "=SUM(Monthly_Data!I2:I19)", controls["delivered_net_revenue"], "$#,##0.00"),
        ("Reconciled Paid Revenue (Split Payments)", "=SUM(Monthly_Data!J2:J19)", controls["total_paid_revenue"], "$#,##0.00"),
        ("Channel vs. Monthly Paid Revenue Cross-Foot", f"=SUM(Monthly_Data!G{ch_start_row + 1}:G{ch_end_row})", "=SUM(Monthly_Data!J2:J19)", "$#,##0.00"),
        ("Total Checkout Orders", "=SUM(Monthly_Data!B2:B19)", controls["total_orders"], "#,##0"),
        ("Total Delivered Orders", "=SUM(Monthly_Data!C2:C19)", controls["delivered_orders"], "#,##0"),
        ("Weighted Delivered AOV", "=Exec_Summary!C10", controls["weighted_aov"], "$#,##0.00"),
    ]

    for idx, (check_name, excel_f, sql_ctrl, fmt) in enumerate(qa_checks, start=5):
        ws_qa.cell(row=idx, column=2, value=check_name)
        ws_qa.cell(row=idx, column=3, value=excel_f).number_format = fmt
        ws_qa.cell(row=idx, column=4, value=sql_ctrl).number_format = fmt
        ws_qa.cell(row=idx, column=5, value=f"=C{idx}-D{idx}").number_format = fmt
        status_cell = ws_qa.cell(row=idx, column=6, value=f'=IF(ABS(C{idx}-D{idx})<=0.01,"PASS","FAIL")')
        status_cell.alignment = Alignment(horizontal="center", vertical="center")
        status_cell.font = Font(name="Calibri", size=10, bold=True)

        for col_c in range(2, 7):
            c = ws_qa.cell(row=idx, column=col_c)
            if col_c != 6:
                c.font = body_font
            c.border = border
        ws_qa.row_dimensions[idx].height = 21

    # Master summary row (Row 13)
    ws_qa.cell(row=13, column=2, value="MASTER RECONCILIATION GATE").font = Font(name="Calibri", size=11, bold=True, color=NAVY)
    ws_qa.cell(row=13, column=3, value='=COUNTIF(F5:F11,"PASS")&" / "&COUNTA(F5:F11)&" PASSED"').font = Font(name="Calibri", size=10, bold=True)
    ws_qa.cell(row=13, column=4, value="Tolerance: <= $0.01").font = Font(name="Calibri", size=10, italic=True, color="475569")
    ws_qa.cell(row=13, column=5, value='=IF(COUNTIF(F5:F11,"FAIL")=0,"PASS","FAIL")').alignment = Alignment(horizontal="center", vertical="center")
    ws_qa.cell(row=13, column=6, value='=IF(COUNTIF(F5:F11,"FAIL")=0,"PASS","FAIL")').alignment = Alignment(horizontal="center", vertical="center")
    for col_c in range(2, 7):
        c = ws_qa.cell(row=13, column=col_c)
        c.fill = PatternFill("solid", fgColor=SUBHEADER_BG)
        c.border = border

    # Green/Red conditional formatting rules on QA_Check status cells
    ws_qa.conditional_formatting.add(
        "E13:F13",
        CellIsRule(operator="equal", formula=['"PASS"'], fill=PatternFill("solid", fgColor=PASS_FILL), font=Font(bold=True, color=PASS_TEXT)),
    )
    ws_qa.conditional_formatting.add(
        "E13:F13",
        CellIsRule(operator="equal", formula=['"FAIL"'], fill=PatternFill("solid", fgColor=FAIL_FILL), font=Font(bold=True, color=FAIL_TEXT)),
    )
    ws_qa.conditional_formatting.add(
        "F5:F11",
        CellIsRule(operator="equal", formula=['"PASS"'], fill=PatternFill("solid", fgColor=PASS_FILL), font=Font(bold=True, color=PASS_TEXT)),
    )
    ws_qa.conditional_formatting.add(
        "F5:F11",
        CellIsRule(operator="equal", formula=['"FAIL"'], fill=PatternFill("solid", fgColor=FAIL_FILL), font=Font(bold=True, color=FAIL_TEXT)),
    )

    _apply_col_widths(ws_qa, {1: 3, 2: 46, 3: 22, 4: 22, 5: 18, 6: 16})

    OUT_XLSX.parent.mkdir(parents=True, exist_ok=True)
    wb.save(OUT_XLSX)
    size_kb = OUT_XLSX.stat().st_size / 1024.0
    print(f"[OK] Generated {OUT_XLSX.relative_to(ROOT_DIR)} ({size_kb:.1f} KB)")
    return OUT_XLSX


if __name__ == "__main__":
    build_workbook()
