# E-Commerce Product & Revenue Analytics Platform

> **Full-Stack Analytics Engineering & Product Analytics Portfolio (Stages 01–08 Complete)**  
> An end-to-end, CI-tested, zero-cost analytics platform over **1,157,500 deterministic rows** across **6 normalized relational tables** — spanning **Excel 365 Reconciliation (`XLOOKUP`/`SUMIFS`)**, **DuckDB SQL & Parquet**, **dbt-duckdb + MetricFlow Semantic Layer**, **Cloud Warehouse Partitioning (MotherDuck / BigQuery)**, **Polars Lazy-Frame EDA & Checkout A/B Testing**, **Interactive Evidence.dev BI Web App**, **Grounded AI Executive Digest**, and **Automated `pytest` SQL Trap Audit Guardrails**.

[![CI Pipeline](https://github.com/youhannayounan9-ai/E-Commerce-Engine/actions/workflows/ci.yml/badge.svg)](https://github.com/youhannayounan9-ai/E-Commerce-Engine/actions/workflows/ci.yml)
[![Deploy BI Dashboard](https://github.com/youhannayounan9-ai/E-Commerce-Engine/actions/workflows/deploy-pages.yml/badge.svg)](https://github.com/youhannayounan9-ai/E-Commerce-Engine/actions/workflows/deploy-pages.yml)
[![dbt + MetricFlow](https://img.shields.io/badge/dbt--duckdb-91%2F91%20PASS%20(0%20WARN)-FF694B?logo=dbt&logoColor=white)](dbt_ecommerce/)
[![pytest Trap Audit](https://img.shields.io/badge/pytest%20Trap%20Audit-6%2F6%20PASS%20(3%2F3%20Bugs%20Caught)-0072B2?logo=pytest&logoColor=white)](tests/test_trap_audit.py)
[![Excel 365 QA](https://img.shields.io/badge/Excel%20Reconciliation-%240.00%20Variance%20(7%2F7%20PASS)-217346?logo=microsoftexcel&logoColor=white)](excel_reconciliation/E-Commerce_Exec_Reconciliation.xlsx)
[![Hosting Cost](https://img.shields.io/badge/Cloud%20%26%20Hosting-%240%2Fmo-0F3D3E)](#3-cloud-warehouse-promotion--cost-benchmark-module-u3)

### Quick Links (Recruiter 30-Second Inspection)

| Artifact | Description | Location / Live URL |
| :--- | :--- | :--- |
| **Live BI Web App (Evidence.dev)** | 3-page F-pattern interactive BI app (`Executive Overview`, `Cohorts & RFM`, `A/B Test`) | **[Open Live Dashboard](https://youhannayounan9-ai.github.io/E-Commerce-Engine/)** · Source: [`dashboard_evidence/`](dashboard_evidence/) |
| **dbt Static DAG Lineage Docs** | Self-contained dbt lineage graph & column documentation (`13` models, `78` tests, `4` MetricFlow KPIs) | **[Open Interactive dbt Lineage](https://youhannayounan9-ai.github.io/E-Commerce-Engine/dbt-lineage.html)** · Local: [`docs/static_index.html`](docs/static_index.html) |
| **Excel Executive Reconciliation** | 3-tab formula-driven workbook (`XLOOKUP` / `SUMIFS`, native line chart, `7/7 PASS`) | [`excel_reconciliation/E-Commerce_Exec_Reconciliation.xlsx`](excel_reconciliation/E-Commerce_Exec_Reconciliation.xlsx) |
| **Polars EDA & Checkout A/B Readout** | `0.23s` lazy-frame EDA, SRM check, two-proportion Z-test & Welch AOV guardrail (`SHIP`) | [`analytics_py/ab_test_and_eda_report.md`](analytics_py/ab_test_and_eda_report.md) |
| **AI Executive Stakeholder Memo** | 1-page Context → Insight → Implication → Action digest (`25/25` dollar figures verified `<= $0.01`) | [`ai_digest/sample_ai_memo.md`](ai_digest/sample_ai_memo.md) |
| **`pytest` SQL Trap Audit Suite** | Proves tests catch M:N fan-out (`+187.57%`), wrong AOV denominator (`-16.0%`), and `NOT IN` NULL bugs | [`tests/test_trap_audit.py`](tests/test_trap_audit.py) |

### Interactive BI Dashboard Previews (Evidence.dev · Okabe-Ito Color-Blind-Safe Palette)

| Executive Overview (F-Pattern Scorecard) | M0–M6 Cohort Heatmap & RFM Concentration | Checkout Redesign A/B Test Readout |
| :---: | :---: | :---: |
| ![Executive Overview Dashboard](docs/images/dashboard_overview.png) | ![Cohorts & RFM Dashboard](docs/images/dashboard_cohorts_rfm.png) | ![Checkout A/B Test Dashboard](docs/images/dashboard_ab_test.png) |

> **Synthetic Portfolio Data Disclosure:** All transactional, catalog, customer, payment, and clickstream records in this repository are **100% synthetic portfolio data** generated deterministically via [`scripts/generate_data.py`](scripts/generate_data.py) using fixed random seed `42`. No real customer PII or proprietary business records are used, and no raw data binaries (`data/`, `*.duckdb`) or secrets (`.env`, `*.json` service keys) are committed to Git.

---

## 1. End-to-End Platform Architecture & Repository Structure

```mermaid
flowchart LR
    A["Raw Synthetic Lake (1.157M rows)<br/>scripts/generate_data.py (seed=42)<br/>6 CSVs + Snappy/Hive Parquet"] --> B["U2: dbt-duckdb + MetricFlow<br/>stg_ views → int_order_reconciliation<br/>→ fct_/dim_ tables + 78 YAML/SQL tests"]
    B --> C["U3: Cloud Warehouse<br/>MotherDuck / BigQuery Sandbox<br/>94.4%–99.8% Partition Byte Cut"]
    B --> D["U4 & U5: Stats + Excel<br/>Polars Lazy EDA & A/B Test (0.23s)<br/>3-Tab Excel 365 Reconciliation ($0.00)"]
    D --> E["U6: Live BI Web App<br/>Evidence.dev (GitHub Pages)<br/>F-Pattern KPIs, Cohorts, A/B Test"]
    B --> E
    B --> F["U7: AI Memo + pytest Guardrails<br/>25/25 Numeric Parity Gate<br/>3/3 Planted AI SQL Traps Caught"]
    D --> F
    G["U1: GitHub Flow & Automated CI<br/>.github/workflows/ci.yml<br/>--quick 5% ingest → dbt build → pytest"] -.-> B
    G -.-> F
```

```text
.
├── .github/workflows/
│   ├── ci.yml                                 # [U1] Automated PR CI: git hygiene -> --quick ingest -> dbt build --warn-error -> pytest
│   └── deploy-pages.yml                       # [U6] Builds & publishes Evidence.dev BI app + dbt static lineage to GitHub Pages
├── .env.example                               # [U3/U7] Safe credential template (MOTHERDUCK_TOKEN / BigQuery / GEMINI_API_KEY)
├── .gitignore                                 # [U1] Blocks data/, *.duckdb*, .env, .venv/, dbt target/, node_modules/
├── requirements.txt                           # DuckDB, dbt-duckdb, Polars, SciPy, Statsmodels, pytest, openpyxl, python-dotenv
├── scripts/
│   ├── generate_data.py                       # Deterministic 1.157M-row generator (seed=42) + --quick / --sample 0.05 CI mode
│   ├── run_all.py                             # Stage 02 SQL capstone runner & EXPLAIN ANALYZE benchmark verifier
│   └── export_dbt_marts.py                    # Exports ZSTD Parquet marts from dbt DuckDB for Evidence.dev
├── sql/00–09_*.sql                            # Original Stage 02 DuckDB SQL Capstone archive (preserved & verified)
├── dbt_ecommerce/                             # [U2] Modular dbt-duckdb + MetricFlow Semantic Layer project
│   ├── dbt_project.yml & profiles.yml
│   ├── models/staging/                        # _sources.yml + 6 stg_*.sql views + _staging.yml tests
│   ├── models/intermediate/                   # int_order_reconciliation.sql (split-payment fan-out fix) + _intermediate.yml
│   ├── models/marts/                          # fct_orders, fct_monthly_kpis, fct_channel_kpis, dim_customer_rfm, fct_retention, metrics.yml
│   └── tests/assert_zero_rev_diff.sql         # Singular $0.00 revenue & M0=100% reconciliation test
├── cloud_warehouse/                           # [U3] Cloud warehouse promotion & partition pruning benchmarks
│   ├── promote_to_motherduck.py               # MotherDuck promoter (os.getenv("MOTHERDUCK_TOKEN")) + --local dry-run benchmark
│   ├── promote_to_bigquery.py                 # Optional BigQuery Sandbox promoter + dry-run bytes-processed check
│   └── warehouse_benchmark.json               # Recorded 94.35% file / 99.81% column-byte scan reduction metrics
├── analytics_py/                              # [U4] Polars lazy-frame EDA + Checkout A/B Test experiment
│   ├── ab_test_and_eda.py                     # End-to-end statistical pipeline (<0.3s runtime)
│   ├── ab_test_and_eda_summary.json           # Machine-readable experiment & EDA metrics
│   └── ab_test_and_eda_report.md              # Formatted executive experiment readout
├── excel_reconciliation/                      # [U5] Stage 01 Spreadsheet Companion
│   ├── build_reconciliation_workbook.py       # Reproducible openpyxl generator
│   └── E-Commerce_Exec_Reconciliation.xlsx    # 3-tab workbook (Exec_Summary, Monthly_Data, QA_Check; 15 KB; 0 errors)
├── dashboard_evidence/                        # [U6] Stage 05 Interactive BI-as-Code Web App (Evidence.dev + DuckDB)
│   ├── evidence.config.yaml                   # Okabe-Ito color-blind-safe palette & DuckDB plugin config
│   ├── sources/ecommerce/*.sql                # Direct DuckDB queries over ../data/marts/*.parquet
│   └── pages/                                 # index.md (Overview), cohorts.md (Cohorts & RFM), ab-test.md (A/B Test)
├── ai_digest/                                 # [U7] Grounded AI Executive Memo workflow
│   ├── generate_exec_memo.py                  # Deterministic DuckDB extraction + optional Gemini API + regex numeric verifier
│   ├── verified_kpis.json                     # Exact source-of-truth KPI JSON
│   └── sample_ai_memo.md                      # 1-page Context -> Insight -> Implication -> Action memo (25/25 verified)
├── tests/
│   └── test_trap_audit.py                     # [U7] pytest suite catching 3 planted AI SQL bugs + memo/A/B/Excel guardrails
└── docs/
    ├── static_index.html                      # [U2] Self-contained dbt lineage & column documentation site
    └── images/                                # [U6] Crisp Evidence.dev dashboard PNG previews
```

---

## 2. Master Verification Matrix (Stages 01–08)

| Module | Deliverable | Stages | Verified Criterion & Measured Result | Status |
| :---: | :--- | :---: | :--- | :---: |
| **U1** | Git Hygiene + GitHub Actions CI | `S7.3` | `0` raw data/secret files tracked (`git ls-files`); `.github/workflows/ci.yml` smoke-tested end-to-end in `17s` (`--quick` → `dbt build` → `pytest`) | **PASS** |
| **U2** | `dbt_ecommerce/` + MetricFlow | `S2`, `S7.2` | `dbt build --warn-error`: **`PASS=91 WARN=0 ERROR=0`** (`13` models, `78` tests, `4` MetricFlow metrics); `$0.00` diff vs. Stage 02 SQL; static docs exported | **PASS** |
| **U3** | Cloud Warehouse Promotion | `S7.1`, `S7.4` | Env-var auth (`os.getenv`), exact row counts (`18` months, `20,520` buyers, `600k` events), **`94.35%` file / `99.81%` column-byte cut** on 1-month query | **PASS** *(scripts ready for live token)* |
| **U4** | Polars EDA + Checkout A/B Test | `S3`, `S4` | **`0.23s`** runtime (`<3s`); SRM pass (`p=0.9798`); `+1.01 pp` lift (`Z=2.50`, `p=0.01245`, `95% CI [+0.22, +1.80] pp`); Welch AOV guardrail pass (`p=0.8404`) | **PASS** |
| **U5** | Excel Executive Reconciliation | `S1` | `3` tabs (`15.0 KB`), live `XLOOKUP` & `SUMIFS`, recalculated in Microsoft Excel 365: **`0` formula errors**, **`7/7 PASS`** (`$0.00` variance) | **PASS** |
| **U6** | Live Evidence.dev BI Web App | `S5` | Built & verified in headless Chrome (`<1s` load, `0` console errors); 3-tier F-pattern, action titles, zero-anchored bars, Okabe-Ito palette | **PASS** *(Pages workflow ready)* |
| **U7** | AI Executive Memo + `pytest` Audit | `S6` | `pytest -v`: **`6/6 PASS`** (`3/3` planted AI SQL traps caught + prod dbt green); **`25/25`** memo dollar figures verified within `$0.01` | **PASS** |

---

## 3. Cloud Warehouse Promotion & Cost Benchmark (Module U3)

[`cloud_warehouse/promote_to_motherduck.py`](cloud_warehouse/promote_to_motherduck.py) (and BigQuery alternative [`cloud_warehouse/promote_to_bigquery.py`](cloud_warehouse/promote_to_bigquery.py)) promotes `mart_monthly_kpis` (`18` rows), `mart_customer_rfm` (`20,520` rows), `mart_retention_cohorts` (`105` rows), and date-partitioned `events` (`600,000` rows) using zero hardcoded secrets.

### Unpartitioned Full Scan vs. 1-Month Partitioned Query (`2026-03`)

| Query Pattern (600,000 Clickstream Events) | Physical Parquet Scanned | Projected Column Bytes Scanned | Avg Latency (5 Runs) | Cost / Scan Reduction |
| :--- | ---: | ---: | ---: | :---: |
| **Unpartitioned Full Scan** (`STRFTIME(event_ts) = '2026-03'`) | `8,565.89 KB` (`8.37 MB`) | `3,988.92 KB` (`3.90 MB`) | `21.29 ms` | Baseline |
| **1-Month Partitioned Scan** (`event_month = '2026-03'`) | **`483.97 KB`** | **`7.62 KB`** | **`7.96 ms`** (`2.67x`) | **`94.35%` file / `99.81%` col cut** |

### Least-Privilege Secret & Read-Only Role Discipline

- **Never commit credentials:** `.env`, `.env.*`, `*service-account*.json`, and `*-credentials.json` are blocked by [`.gitignore`](.gitignore) and actively gated in [`.github/workflows/ci.yml`](.github/workflows/ci.yml).
- **MotherDuck (Zero-Rewrite DuckDB Cloud):** Create a write-scoped deployment token for CI/promotion (`MOTHERDUCK_TOKEN` in local `.env` or GitHub Actions Secrets) and a separate **read-only service token** (`read_scaling` / read-only share) for downstream BI queries. Connect strictly via `os.getenv("MOTHERDUCK_TOKEN")`.
- **Google BigQuery Sandbox (Alternative):** Create two separate IAM principals — a loader service account scoped only to the `ecommerce_marts` dataset (`roles/bigquery.dataEditor`) and a BI viewer account limited to `roles/bigquery.dataViewer` + `roles/bigquery.jobUser`.

---

## 4. Statistical Experimentation, AI Guardrails & Excel Verification (Modules U4, U5, U7)

### A. Polars Lazy-Frame EDA & Checkout Redesign A/B Test (`analytics_py/ab_test_and_eda.py`)

- **Runtime:** `0.23s` on `600,000` clickstream events and `100,800` delivered orders via `pl.scan_parquet(...)`.
- **Order-Value Distribution & Seasonality:** Mean `$390.98`, median `$267.50`, skewness `2.44`, IQR `$401.41` (`5,682` high-value outlier baskets `> $1,124.30`, `5.64%`); Q4 2025 averaged `$2.92M/mo` (**`+42.70%`** vs. non-Q4 baseline; Dec peak **`$3.46M`**, `+169.81%` vs. Jan 2025).
- **Checkout A/B Test (`25,000` users split 50/50 via `SHA-256(customer_id)`):**
  - **Pre-Test Power (`MDE = +1.2 pp`, `alpha = 0.05`, `80%` power):** Required `11,172` users/arm vs. `12,498` min actual arm → **`84.2%` achieved power**.
  - **SRM Chi-Square Check:** `12,502` Control vs. `12,498` Treatment (`chi2 = 0.0006`, **`p = 0.9798 > 0.01`** → **PASS**).
  - **Primary Metric (Two-Proportion Z-Test):** `11.08%` → `12.09%` (**`+1.01 pp` abs / `+9.13%` rel**, `95% CI [+0.22 pp, +1.80 pp]`, `Z = 2.50`, **`p = 0.01245`** — verified against manual closed-form equations to `< 1e-9`).
  - **Guardrail Metric (Welch's t-Test on AOV):** Control `$390.73` vs. Treatment `$391.23` (`diff +$0.51`, `t = 0.20`, **`p = 0.8404`** → **PASS**).
  - **Decision:** **`SHIP`** — projects **`$65,926.57`** in incremental first-order annual revenue (`95% CI: $14,230.57 – $117,622.57`).

### B. Formula-Driven Excel Reconciliation Companion (`excel_reconciliation/`)

Generated reproducibly via [`build_reconciliation_workbook.py`](excel_reconciliation/build_reconciliation_workbook.py) (`15.0 KB`) and recalculated/audited in Microsoft Excel 365:
- **`Exec_Summary`:** Live `SUMIFS` and `XLOOKUP` KPI scorecard (`$47,598,637.80` Paid Revenue, `$39,411,008.60` Delivered Net Revenue, `2025-12` Peak Month via `XLOOKUP(MAX(...))`, `+67.2%` H1 YoY growth via `SUMIFS`), dynamic Channel lookup table, and native line chart with action title (`"Dec 2025 Peak Hit $3.46M — +169.8% vs. Jan 2025"`).
- **`Monthly_Data`:** Formatted Excel Tables (`tbl_monthly_kpis` + `tbl_channel_kpis`).
- **`QA_Check`:** 7 automated controls (`ABS(Excel_Sum - SQL_Mart_Sum) <= 0.01`) with green/red conditional formatting — **`0` formula errors**, **`7 / 7 PASS` (`$0.00` variance)**.

### C. AI Executive Memo & `pytest` SQL Trap Audit (`ai_digest/` & `tests/test_trap_audit.py`)

All math is computed strictly in DuckDB/Polars before drafting [`ai_digest/sample_ai_memo.md`](ai_digest/sample_ai_memo.md), and a deterministic regex verifier confirms **`25 / 25`** quoted dollar figures reconcile to [`ai_digest/verified_kpis.json`](ai_digest/verified_kpis.json) within `$0.01` (while rejecting injected hallucinations).

| Planted AI SQL Antipattern (`tests/test_trap_audit.py`) | Silent Failure Mode Caught | Production dbt / SQL Safeguard Verified |
| :--- | :--- | :--- |
| **Trap 1 · Naive M:N Fan-Out Join** (`orders JOIN order_items JOIN payments`) | Inflates rows `2.57x` (`308,091`) & paid revenue **`+187.57%`** (`$136.88M` vs. `$47.60M`) | `int_order_reconciliation` pre-aggregates both child tables to `order_id` (`$0.00` variance) |
| **Trap 2 · Wrong AOV Denominator** (`SUM(delivered_rev) / COUNT(*)`) | Understates true weighted AOV by **`-16.0%`** (includes cancelled & returned orders) | `fct_monthly_kpis` + MetricFlow ratio `aov = delivered_net_revenue / delivered_orders` (`$390.98`) |
| **Trap 3 · `NOT IN (subquery)` with NULLs** (`events.product_id` is 45% NULL on purchases) | SQL 3-valued logic silently returns **`0` rows** instead of unpurchased catalog SKUs | Production `NOT EXISTS` anti-join recovers 100% of unpurchased SKUs |

---

## 5. Relational Schema, ERD & Verified Stage 02 SQL Benchmarks

```mermaid
erDiagram
    customers ||--o{ orders : "places (1:N)"
    customers ||--o{ events : "generates (1:N)"
    orders ||--|{ order_items : "contains (1:N)"
    orders ||--|{ payments : "settled by (1:N)"
    products ||--o{ order_items : "referenced in (1:N)"
    products ||--o{ events : "viewed/carted (nullable)"

    customers {
        INT customer_id PK
        DATE signup_date
        VARCHAR email_raw
        VARCHAR city_raw
        VARCHAR state
        VARCHAR acquisition_channel
    }
    products {
        INT product_id PK
        VARCHAR product_name
        VARCHAR category
        DECIMAL list_price
        DECIMAL unit_cost
    }
    orders {
        INT order_id PK
        INT customer_id FK
        TIMESTAMP order_ts
        VARCHAR status
        DECIMAL shipping_fee
    }
    order_items {
        INT item_id PK
        INT order_id FK
        INT product_id FK
        INT quantity
        DECIMAL unit_price
        DECIMAL discount_pct
    }
    payments {
        INT payment_id PK
        INT order_id FK
        VARCHAR payment_method
        INT installments
        DECIMAL paid_amount
    }
    events {
        BIGINT event_id PK
        INT customer_id FK
        TIMESTAMP event_ts
        VARCHAR event_type
        INT product_id "FK (NULLABLE)"
    }
```

### Verified Fan-Out Reconciliation & Core SQL KPIs (`sql/00–09`)

| Method (`sql/03_joins_reconciliation.sql`) | Result Rows | Reported Items Net ($) | Reported Payments Sum ($) | Payments Inflation |
| :--- | ---: | ---: | ---: | ---: |
| **BROKEN (Naive M:N Join)** | `308,091` | `$51,575,192.12` | `$136,877,519.16` | **`+187.57%`** |
| **FIXED (Pre-Aggregated Order Grain)** | **`120,000`** | **`$46,895,618.69`** | **`$47,598,637.80`** | **`0.00%`** |

- **Funnel (`600,000` events):** `view` `25,000` (`100%`) → `add_to_cart` `9,500` (`38%`) → `checkout` `4,500` (`18%`) → `purchase` `2,750` (`11%`).
- **RFM Active Delivered Buyers (`20,520`):** VIP `3,600` (`$18.69M`, `47.4%` rev) · Loyal `3,304` (`$6.85M`) · Standard `7,644` (`$6.80M`) · At-Risk `5,972` (`$7.07M`).
- **DuckDB `EXPLAIN ANALYZE` Benchmarks (`sql/09_query_optimization.sql`, 5-run avg):**
  - Column Pruning (CSV `SELECT *` → Parquet 3 cols): `251.89 ms` → **`26.43 ms`** (**`9.53x`** faster)
  - SARGable Date Filter (`EXTRACT` → `TIMESTAMP` range): `11.28 ms` → **`5.81 ms`** (**`1.94x`** faster, `1/12` row group)
  - Hive Partition Pruning (`event_month='2026-03'`): `23.59 ms` → **`8.55 ms`** (**`2.76x`** faster, **`101x`** less I/O)

---

## 6. Quickstart (Reproduce the Entire Platform Locally)

```bash
# 1. Create virtual environment & install dependencies
python -m venv .venv
# Windows PowerShell: .\.venv\Scripts\Activate.ps1
# macOS / Linux:      source .venv/bin/activate
pip install -r requirements.txt

# 2. Generate deterministic 1.157M-row synthetic dataset (or pass --quick for 5% CI mode)
python scripts/generate_data.py --export-parquet

# 3. Run Stage 02 SQL pipeline & export baseline Parquet marts
python scripts/run_all.py

# 4. Build & test dbt-duckdb + MetricFlow semantic layer (PASS=91, WARN=0, ERROR=0)
cd dbt_ecommerce
dbt build --profiles-dir . --warn-error
dbt docs generate --profiles-dir . --static
cd ..
python scripts/export_dbt_marts.py

# 5. Run Cloud Warehouse promotion benchmark (--local dry-run, or --live with MOTHERDUCK_TOKEN in .env)
python cloud_warehouse/promote_to_motherduck.py --local

# 6. Run Polars Lazy EDA & Checkout A/B Test (<0.3s) + rebuild Excel workbook + AI Executive Memo
python analytics_py/ab_test_and_eda.py
python excel_reconciliation/build_reconciliation_workbook.py
python ai_digest/generate_exec_memo.py

# 7. Execute pytest SQL Trap Audit & numeric parity guardrails (6/6 PASS)
pytest -v

# 8. Preview Evidence.dev interactive BI dashboard locally (requires Node.js 20+)
cd dashboard_evidence
npm install
npm run sources
npm run dev
```
