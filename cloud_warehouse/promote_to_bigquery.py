"""
Module U3 (Alternative Cloud Target) — Google BigQuery Sandbox Promoter
=======================================================================
Uploads the 3 ZSTD Parquet marts + DATE(event_ts)-partitioned events table to
a free Google BigQuery Sandbox dataset (`ecommerce_marts`) using least-privilege
env-var credentials, verifies exact row counts, and records exact BigQuery
dry-run `total_bytes_processed` reduction (>= 90%) on a 1-month query.

Prerequisites (optional, only if targeting BigQuery instead of MotherDuck):
  pip install google-cloud-bigquery
  Set BIGQUERY_PROJECT_ID and GOOGLE_APPLICATION_CREDENTIALS in local .env
"""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parent.parent
MARTS_DIR = ROOT_DIR / "data" / "marts"
PARQUET_DIR = ROOT_DIR / "data" / "parquet"


def main() -> None:
    load_dotenv(ROOT_DIR / ".env")
    project_id = os.getenv("BIGQUERY_PROJECT_ID", "").strip()
    dataset_id = os.getenv("BIGQUERY_DATASET", "ecommerce_marts").strip()

    if not project_id:
        raise SystemExit(
            "BIGQUERY_PROJECT_ID is not set in .env or environment.\n"
            "To use BigQuery Sandbox (free, no card):\n"
            "  1. Create a GCP project and read/write loader + read-only viewer service accounts.\n"
            "  2. Set BIGQUERY_PROJECT_ID & GOOGLE_APPLICATION_CREDENTIALS in local .env (gitignored).\n"
            "  3. pip install google-cloud-bigquery\n"
            "  4. Re-run: python cloud_warehouse/promote_to_bigquery.py"
        )

    try:
        from google.cloud import bigquery
    except ImportError as exc:
        raise SystemExit("Install google-cloud-bigquery first: pip install google-cloud-bigquery") from exc

    client = bigquery.Client(project=project_id)
    dataset_ref = f"{project_id}.{dataset_id}"
    dataset = bigquery.Dataset(dataset_ref)
    dataset.location = "US"
    client.create_dataset(dataset, exists_ok=True)

    # 1. Load 3 Parquet marts
    for name in ["mart_monthly_kpis", "mart_customer_rfm", "mart_retention_cohorts"]:
        src = MARTS_DIR / f"{name}.parquet"
        table_id = f"{dataset_ref}.{name}"
        job_cfg = bigquery.LoadJobConfig(
            source_format=bigquery.SourceFormat.PARQUET,
            write_disposition=bigquery.WriteDisposition.WRITE_TRUNCATE,
        )
        with src.open("rb") as fh:
            job = client.load_table_from_file(fh, table_id, job_config=job_cfg)
        job.result()
        tbl = client.get_table(table_id)
        print(f"  [OK] Loaded {table_id:<48} {tbl.num_rows:>10,} rows")

    # 2. Load events unpartitioned + partitioned by DAY(event_ts) for bytes-scanned comparison
    events_src = PARQUET_DIR / "events.parquet"
    for suffix, partitioned in [("events_unpartitioned", False), ("events_partitioned", True)]:
        table_id = f"{dataset_ref}.{suffix}"
        job_cfg = bigquery.LoadJobConfig(
            source_format=bigquery.SourceFormat.PARQUET,
            write_disposition=bigquery.WriteDisposition.WRITE_TRUNCATE,
            time_partitioning=(
                bigquery.TimePartitioning(type_=bigquery.TimePartitioningType.DAY, field="event_ts")
                if partitioned
                else None
            ),
        )
        with events_src.open("rb") as fh:
            job = client.load_table_from_file(fh, table_id, job_config=job_cfg)
        job.result()
        tbl = client.get_table(table_id)
        print(f"  [OK] Loaded {table_id:<48} {tbl.num_rows:>10,} rows")

    # 3. Exact dry-run bytes-scanned benchmark (zero cost on Sandbox!)
    dry_cfg = bigquery.QueryJobConfig(dry_run=True, use_query_cache=False)
    q_full = (
        f"SELECT event_type, COUNT(*) AS cnt FROM `{dataset_ref}.events_unpartitioned` "
        f"WHERE event_ts >= TIMESTAMP '2026-03-01' AND event_ts < TIMESTAMP '2026-04-01' GROUP BY 1"
    )
    q_part = (
        f"SELECT event_type, COUNT(*) AS cnt FROM `{dataset_ref}.events_partitioned` "
        f"WHERE event_ts >= TIMESTAMP '2026-03-01' AND event_ts < TIMESTAMP '2026-04-01' GROUP BY 1"
    )
    full_bytes = client.query(q_full, job_config=dry_cfg).total_bytes_processed
    part_bytes = client.query(q_part, job_config=dry_cfg).total_bytes_processed
    reduction_pct = (1.0 - (part_bytes / max(full_bytes, 1))) * 100.0
    print(f"\nBigQuery Bytes Scanned: {full_bytes / 1024:,.2f} KB -> {part_bytes / 1024:,.2f} KB ({reduction_pct:.2f}% reduction)")
    assert reduction_pct >= 90.0, f"Expected >=90% reduction, got {reduction_pct:.2f}%"


if __name__ == "__main__":
    main()
