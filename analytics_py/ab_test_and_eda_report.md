# Polars EDA, Anomaly Checks & Checkout A/B Test Readout

> **Runtime:** `0.23s` (Polars Lazy API on `600,000` events & `100,800` delivered orders)  
> **Decision:** **`SHIP`**

---

## 1. Polars Lazy-Frame EDA & Anomaly Checks

| Diagnostic | Observed Value | Interpretation |
| :--- | ---: | :--- |
| Delivered Order Value Mean / Median | `$390.98` / `$267.50` | Right-skewed basket distribution |
| Skewness / Kurtosis | `2.44` / `9.24` | Positive tail driven by multi-SKU Electronics carts |
| IQR (`Q1`–`Q3`) / Upper Fence (`Q3 + 1.5·IQR`) | `$120.78`–`$522.19` / `$1,124.30` | `5,682` high-value orders (`5.64%`) |
| Q4 2025 Avg Monthly Revenue vs. Non-Q4 Baseline | `$2,916,805.92` vs. `$2,044,039.39` | **`+42.70%` Q4 seasonal surge** |
| Peak Month (`2025-12`) vs. Jan 2025 | `$3,456,517.91` vs. `$1,281,086.97` | **`+169.81%`** peak holiday spike |
| Clickstream NULL `product_id` Events | `89,662` / `600,000` | Homepage views & cart-level events (explains SQL `NOT IN` trap) |

---

## 2. Checkout Redesign A/B Test Results

### Pre-Test Power & Sample Ratio Mismatch (SRM)

- **Required Sample Size (MDE = `+1.2 pp`, α = `0.05`, Power = `80%`):** `11,172` / arm (manual check: `11,178`) — **Actual min arm:** `12,498` (**Achieved Power = `84.2%`**).
- **SRM Chi-Square Check:** Control `12,502` (`50.01%`) vs. Treatment `12,498` (`49.99%`) · `χ² = 0.0006`, `p = 0.9798` → **`PASS`** (`p > 0.01`).

### Primary & Guardrail Metrics

| Metric | Control (A) | Treatment (B) | Difference / Lift | Test Statistic | p-Value | Status |
| :--- | ---: | ---: | ---: | ---: | ---: | :---: |
| **Conversion Rate (Primary)** | `11.08%` (`1,385/12,502`) | `12.09%` (`1,511/12,498`) | **`+1.01 pp`** (`+9.13%` rel) | `Z = 2.50` | `0.01245` | **`SIG`** |
| **95% CI for Lift** | — | — | **`[+0.22 pp, +1.80 pp]`** | Wald 2-prop | Excludes `0` | **PASS** |
| **Delivered AOV (Guardrail)** | `$390.73` (`49,785` orders) | `$391.23` (`51,015` orders) | `$+0.51` | Welch `t = 0.20` | `0.8404` | **`PASS`** |

---

## 3. Executive Recommendation

SHIP: Roll out the redesigned checkout flow to 100% of traffic after passing SRM (p=0.9798) and delivering a statistically significant +1.01 pp conversion lift (11.08% to 12.09%, 95% CI [+0.22 pp, +1.81 pp], Z=2.50, p=0.01245). Guardrail validation via Welch's t-test confirms zero AOV degradation (Control $390.73 vs. Treatment $391.23, diff $+0.51, t=0.20, p=0.8404). At the observed annual traffic run-rate (16,667 visitors/yr) and $390.98 weighted AOV, shipping is projected to generate $65,926.57 in incremental first-order annual revenue (95% CI: $14,230.57 to $117,622.57).
