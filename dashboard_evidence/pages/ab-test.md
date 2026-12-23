---
title: Checkout Redesign A/B Test Readout
full_width: true
---

<p class="text-sm text-gray-500 -mt-2 mb-4">
  Deterministic 50/50 User-Hashed Split (SHA-256 on 25,000 Users) · Pre-Test MDE Power Analysis · SRM Chi-Square Check · Two-Proportion Z-Test · Welch's t-Test AOV Guardrail
</p>

```sql ab_arms
SELECT
    arm,
    users,
    conversions,
    cvr_pct / 100.0 AS cvr_rate,
    delivered_orders,
    aov_usd
FROM ecommerce.ab_test_results
ORDER BY arm ASC
```

```sql ab_headline
SELECT
    absolute_lift_pp / 100.0       AS lift_rate,
    ci_95_low_pp / 100.0           AS ci_low_rate,
    ci_95_high_pp / 100.0          AS ci_high_rate,
    z_stat,
    cvr_p_value,
    srm_p_value,
    welch_p_value,
    achieved_power,
    projected_annual_lift_usd,
    decision
FROM ecommerce.ab_test_results
WHERE arm = 'Treatment (B)'
```

## Experiment Decision Gate

<Alert status="positive">
  <strong>RECOMMENDATION — SHIP TO 100% TRAFFIC:</strong> Treatment (B) delivered a statistically significant <strong>+1.01 pp conversion lift</strong> (11.08% to 12.09%, 95% CI [+0.22 pp, +1.80 pp], Z = 2.50, p = 0.0125) after passing Sample Ratio Mismatch (p = 0.9798) and Welch's t-test AOV guardrail validation ($390.73 vs. $391.23, p = 0.8404), projecting <strong>$65,927</strong> in incremental first-order annual revenue.
</Alert>

<Grid cols=4>
  <BigValue
    data={ab_headline}
    value=lift_rate
    title="Conversion Lift (Abs)"
    fmt=pct2
  />
  <BigValue
    data={ab_headline}
    value=cvr_p_value
    title="Z-Test p-Value"
    fmt=num4
  />
  <BigValue
    data={ab_headline}
    value=srm_p_value
    title="SRM Check p-Value (>0.01)"
    fmt=num4
  />
  <BigValue
    data={ab_headline}
    value=projected_annual_lift_usd
    title="Projected Annual Lift"
    fmt=usd0
  />
</Grid>

## Primary Conversion Metric vs. AOV Guardrail

<Grid cols=2>
  <BarChart
    data={ab_arms}
    x=arm
    y=cvr_rate
    sort=false
    title="Redesign Lifted Conversion +1.01 pp (p = 0.0125)"
    subtitle="Purchase CVR: 11.08% -> 12.09% (95% CI [+0.22, +1.80] pp · Power 84.2%)"
    yAxisTitle="Purchase Conversion Rate"
    yFmt=pct1
    yMin=0
  />

  <BarChart
    data={ab_arms}
    x=arm
    y=aov_usd
    sort=false
    title="Guardrail Passed: Zero AOV Erosion (Welch p = 0.84)"
    subtitle="Delivered Order AOV: Control $390.73 vs. Treatment $391.23 (+$0.51)"
    yAxisTitle="Delivered AOV ($)"
    yFmt=usd0
    yMin=0
  />
</Grid>

### Experiment Arm Summary Table

<DataTable data={ab_arms} rows=2 search=false>
  <Column id=arm title="Experiment Arm" />
  <Column id=users title="Randomized Users" fmt=num0 />
  <Column id=conversions title="Converted Users" fmt=num0 />
  <Column id=cvr_rate title="Conversion Rate" fmt=pct2 />
  <Column id=delivered_orders title="Delivered Orders" fmt=num0 />
  <Column id=aov_usd title="Guardrail AOV" fmt=usd2 />
</DataTable>

### Statistical Rigor Checklist

- **Pre-Test Sample Sizing (No Peeking):** Target MDE = `+1.2 pp` at `alpha = 0.05` (two-sided), `80%` power required `11,172` users/arm; actual split exceeded threshold (`12,502` Control / `12,498` Treatment → `84.2%` power).
- **Sample Ratio Mismatch (SRM):** Pearson `chi2 = 0.0006`, `p = 0.9798` (`> 0.01`) — randomization integrity verified.
- **Formula Hand-Check Parity:** Pooled two-proportion Z-statistic (`Z = 2.50`) and Wald 95% CI (`[+0.22 pp, +1.80 pp]`) reconciled against closed-form hand equations to `< 1e-9` precision in `analytics_py/ab_test_and_eda.py`.
