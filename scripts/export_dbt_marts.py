"""
Export additional dbt analytical marts to data/marts/ as ZSTD Parquet files
for direct zero-copy consumption by Evidence.dev (Module U6) and AI Digest (Module U7).
"""

from __future__ import annotations

from pathlib import Path
import duckdb

ROOT_DIR = Path(__file__).resolve().parent.parent
DBT_DB = ROOT_DIR / "ecommerce_dbt.duckdb"
MARTS_DIR = ROOT_DIR / "data" / "marts"


def export_marts() -> None:
    MARTS_DIR.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(DBT_DB), read_only=True)
    try:
        exports = {
            "mart_channel_kpis.parquet": "SELECT * FROM fct_channel_kpis ORDER BY delivered_net_revenue DESC",
            "mart_paid_summary.parquet": """
                SELECT
                    COUNT(*)                                                                 AS total_orders,
                    SUM(CASE WHEN status = 'delivered' THEN 1 ELSE 0 END)                    AS delivered_orders,
                    CAST(ROUND(SUM(net_revenue), 2) AS DECIMAL(14, 2))                       AS total_net_revenue,
                    CAST(ROUND(SUM(delivered_net_revenue), 2) AS DECIMAL(14, 2))             AS delivered_net_revenue,
                    CAST(ROUND(SUM(paid_revenue), 2) AS DECIMAL(14, 2))                      AS total_paid_revenue,
                    CAST(
                        ROUND(SUM(delivered_net_revenue) / NULLIF(SUM(CASE WHEN status = 'delivered' THEN 1 ELSE 0 END), 0), 2)
                        AS DECIMAL(10, 2)
                    )                                                                        AS weighted_aov
                FROM fct_orders
            """,
        }
        for filename, query in exports.items():
            out = (MARTS_DIR / filename).as_posix()
            con.execute(f"COPY ({query}) TO '{out}' (FORMAT PARQUET, COMPRESSION ZSTD)")
            cnt = con.execute(f"SELECT COUNT(*) FROM read_parquet('{out}')").fetchone()[0]
            print(f"  [OK] Exported {filename:<28} ({cnt:,} rows)")
    finally:
        con.close()


if __name__ == "__main__":
    export_marts()
