---
title: E-Commerce Product & Revenue Executive Overview
full_width: true
---

<p class="text-sm text-gray-500 -mt-2 mb-4">
  18-Month Analytical Window (Jan 2025 – Jun 2026 UTC) · Powered by DuckDB ZSTD Parquet Marts &amp; dbt + MetricFlow · 100% Reconciled ($0.00 Split-Payment Variance)
</p>

```sql exec_kpis
SELECT
    p.total_paid_revenue                                                      AS paid_revenue,
    p.delivered_net_revenue                                                   AS delivered_net_revenue,
    p.delivered_orders                                                        AS delivered_orders,
    p.weighted_aov                                                            AS weighted_aov,
    (SELECT COUNT(*) FILTER (WHERE frequency >= 2) * 1.0 / COUNT(*) FROM ecommerce.customer_rfm) AS repeat_buyer_rate
FROM ecommerce.paid_summary p
```

```sql monthly_trend
SELECT
    order_month,
    delivered_net_revenue,
    net_revenue,
    delivered_orders,
    delivered_aov,
    cancel_rate_pct / 100.0 AS cancel_rate,
    gross_margin_pct / 100.0 AS gross_margin
FROM ecommerce.monthly_kpis
ORDER BY order_month
```

```sql channel_perf
SELECT
    acquisition_channel,
    delivered_orders,
    delivered_net_revenue,
    delivered_aov,
    gross_margin_pct / 100.0 AS gross_margin
FROM ecommerce.channel_kpis
WHERE is_major_channel = true
ORDER BY delivered_net_revenue DESC
```

## Tier 1 · Executive Scorecard

<Grid cols=4>
  <BigValue
    data={exec_kpis}
    value=paid_revenue
    title="Reconciled Paid Revenue"
    fmt=usd2m
  />
  <BigValue
    data={exec_kpis}
    value=delivered_orders
    title="Delivered Orders"
    fmt=num0
  />
  <BigValue
    data={exec_kpis}
    value=weighted_aov
    title="Weighted Delivered AOV"
    fmt=usd2
  />
  <BigValue
    data={exec_kpis}
    value=repeat_buyer_rate
    title="Repeat Buyer Rate"
    fmt=pct1
  />
</Grid>

## Tier 2 · Revenue Trajectory & Channel Contribution

<Grid cols=2>
  <LineChart
    data={monthly_trend}
    x=order_month
    y=delivered_net_revenue
    title="Q4 Holiday Surge Drove $3.46M Peak in Dec 2025"
    subtitle="Monthly delivered net revenue (+169.8% vs. Jan 2025 · H1 2026 +67.2% YoY)"
    yAxisTitle="Delivered Net Revenue ($)"
    yFmt=usd1m
    yMin=0
    markers=true
  />

  <BarChart
    data={channel_perf}
    x=acquisition_channel
    y=delivered_net_revenue
    swapXY=true
    title="Organic Search & Paid Social Drive 49.9% of Revenue"
    subtitle="Major channels (>=100 orders; excludes 34-order Offline Event)"
    yAxisTitle="Delivered Net Revenue ($)"
    yFmt=usd0m
    yMin=0
  />
</Grid>

## Tier 3 · Action-Oriented Executive Insights

<Alert status="info">
  <strong>1. Lock In Q4 Capacity &amp; Inventory Early:</strong> Q4 2025 averaged <strong>$2.92M/mo</strong> in delivered net revenue (+43% above non-Q4 months), peaking at <strong>$3.46M in Dec 2025</strong> while holding gross margin steady at 40.5%. Pre-stock top Electronics &amp; Accessories bundles before October.
</Alert>

<Alert status="positive">
  <strong>2. Ship Checkout Redesign for Immediate Conversion Lift:</strong> Our 25,000-user A/B test passed SRM (p=0.98) and lifted purchase conversion by <strong>+1.01 pp</strong> (p=0.0125) with zero AOV erosion — see <a href="/ab-test">A/B Test Results</a> for the full statistical readout.
</Alert>

<Alert status="warning">
  <strong>3. Target 5,972 At-Risk Buyers &amp; Re-Activate Zero-Order Signups:</strong> 29.1% of delivered buyers ($7.07M historical spend) have lapsed past 245 avg days recency — inspect <a href="/cohorts">Cohorts &amp; RFM</a> to prioritize win-back campaigns.
</Alert>

### Monthly KPI Detail Table

<DataTable data={monthly_trend} rows=18>
  <Column id=order_month title="Month" fmt=yyyy-mm />
  <Column id=delivered_orders title="Delivered Orders" fmt=num0 />
  <Column id=delivered_net_revenue title="Delivered Net Rev" fmt=usd0 />
  <Column id=delivered_aov title="Weighted AOV" fmt=usd2 />
  <Column id=cancel_rate title="Cancel Rate" fmt=pct2 />
  <Column id=gross_margin title="Gross Margin" fmt=pct2 />
</DataTable>
