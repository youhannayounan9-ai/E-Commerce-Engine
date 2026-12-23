---
title: Customer Retention Cohorts & RFM Segmentation
full_width: true
---

<p class="text-sm text-gray-500 -mt-2 mb-4">
  Delivered-Order Cohort Retention (M0–M6) &amp; 4-Tier RFM Value Concentration across 20,520 Active Delivered Buyers
</p>

```sql rfm_summary
SELECT
    rfm_segment,
    COUNT(*)                                                                  AS customers,
    COUNT(*) * 1.0 / SUM(COUNT(*)) OVER ()                                    AS customer_share,
    ROUND(AVG(recency_days), 1)                                               AS avg_recency_days,
    ROUND(AVG(frequency), 2)                                                  AS avg_orders,
    ROUND(AVG(monetary_usd), 2)                                               AS avg_spend_usd,
    ROUND(SUM(monetary_usd), 2)                                               AS total_revenue_usd,
    SUM(monetary_usd) * 1.0 / SUM(SUM(monetary_usd)) OVER ()                  AS revenue_share
FROM ecommerce.customer_rfm
GROUP BY rfm_segment
ORDER BY total_revenue_usd DESC
```

```sql cohort_heatmap
SELECT
    STRFTIME(cohort_month, '%Y-%m')                                           AS cohort_month,
    MAX(cohort_size)                                                          AS cohort_size,
    MAX(CASE WHEN month_num = 0 THEN retention_pct / 100.0 END)               AS m0,
    MAX(CASE WHEN month_num = 1 THEN retention_pct / 100.0 END)               AS m1,
    MAX(CASE WHEN month_num = 2 THEN retention_pct / 100.0 END)               AS m2,
    MAX(CASE WHEN month_num = 3 THEN retention_pct / 100.0 END)               AS m3,
    MAX(CASE WHEN month_num = 4 THEN retention_pct / 100.0 END)               AS m4,
    MAX(CASE WHEN month_num = 5 THEN retention_pct / 100.0 END)               AS m5,
    MAX(CASE WHEN month_num = 6 THEN retention_pct / 100.0 END)               AS m6
FROM ecommerce.retention_cohorts
WHERE cohort_month <= DATE '2025-12-01'
GROUP BY cohort_month
ORDER BY cohort_month
```

```sql avg_retention_curve
SELECT
    CAST(month_num AS INTEGER)                         AS month_num,
    'M' || CAST(CAST(month_num AS INTEGER) AS VARCHAR) AS month_label,
    AVG(retention_pct) / 100.0                         AS avg_retention_rate
FROM ecommerce.retention_cohorts
WHERE cohort_month <= DATE '2025-12-01'
GROUP BY CAST(month_num AS INTEGER)
ORDER BY month_num
```

## Month-0 to Month-6 Customer Retention Heatmap

Early 2025 cohorts retain **49–51% in M1** and stabilize near **28–34% by M6**, while Q4 holiday-acquired cohorts (Nov–Dec 2025) exhibit faster M1 drop-off (`37.0%` M1 for Dec 2025) — highlighting a clear post-holiday retention lever.

<DataTable data={cohort_heatmap} rows=12 search=false>
  <Column id=cohort_month title="Cohort" />
  <Column id=cohort_size title="Cohort Size" fmt=num0 />
  <Column id=m0 title="M0" fmt=pct1 contentType=colorscale colorScale=positive colorMin=0.2 colorMax=1.0 />
  <Column id=m1 title="M1" fmt=pct1 contentType=colorscale colorScale=positive colorMin=0.2 colorMax=0.6 />
  <Column id=m2 title="M2" fmt=pct1 contentType=colorscale colorScale=positive colorMin=0.2 colorMax=0.6 />
  <Column id=m3 title="M3" fmt=pct1 contentType=colorscale colorScale=positive colorMin=0.2 colorMax=0.6 />
  <Column id=m4 title="M4" fmt=pct1 contentType=colorscale colorScale=positive colorMin=0.2 colorMax=0.6 />
  <Column id=m5 title="M5" fmt=pct1 contentType=colorscale colorScale=positive colorMin=0.2 colorMax=0.6 />
  <Column id=m6 title="M6" fmt=pct1 contentType=colorscale colorScale=positive colorMin=0.2 colorMax=0.6 />
</DataTable>

## Retention Decay & RFM Value Concentration

<Grid cols=2>
  <LineChart
    data={avg_retention_curve}
    x=month_label
    y=avg_retention_rate
    sort=false
    title="Retention Stabilizes Near 28% After M3 Drop-Off"
    subtitle="Average M0–M6 active buyer retention across all 12 full-horizon 2025 cohorts"
    yAxisTitle="Active Buyer Retention %"
    yFmt=pct0
    yMin=0
    yMax=1
    markers=true
  />

  <BarChart
    data={rfm_summary}
    x=rfm_segment
    y=total_revenue_usd
    title="Top 17.5% VIP Buyers Generate 47.4% of Revenue ($18.69M)"
    subtitle="Delivered net revenue by RFM segment (20,520 active delivered buyers)"
    yAxisTitle="Total Delivered Revenue ($)"
    yFmt=usd1m
    yMin=0
  />
</Grid>

### RFM Customer Segment Breakdown

<DataTable data={rfm_summary} rows=4 search=false>
  <Column id=rfm_segment title="RFM Segment" />
  <Column id=customers title="Buyers" fmt=num0 />
  <Column id=customer_share title="Buyer Share" fmt=pct1 />
  <Column id=avg_recency_days title="Avg Recency (Days)" fmt=num1 />
  <Column id=avg_orders title="Avg Orders" fmt=num2 />
  <Column id=avg_spend_usd title="Avg LTV Spend" fmt=usd2 />
  <Column id=total_revenue_usd title="Segment Revenue" fmt=usd0 />
  <Column id=revenue_share title="Rev Share" fmt=pct1 />
</DataTable>

<Alert status="info">
  <strong>Retention Playbook:</strong> Launch a 30-day post-purchase replenishment trigger for Q4 cohorts (targeting the M1 drop from 49% to 37%) and deploy a VIP early-access tier to protect the 3,600 VIP customers driving $18.69M in delivered revenue.
</Alert>
