# Business Insights — Sales & Financial Analytics Dashboard

*Generated: 2026-12-09 18:02 UTC*

## Dataset

- **Source:** Tableau Sample Superstore
- **Order lines:** 10,194
- **Period:** 2023-01-03 to 2026-12-30
- **Currency:** USD
- **Unit of analysis:** order line (one product per line within an order)

## Headline KPIs (full dataset)

| Metric | Value |
| --- | --- |
| Total revenue | $2,326,534 |
| Total profit | $292,297 |
| Profit margin | 12.56% |
| Distinct orders | 5,111 |
| Average order value | $455 |
| Units sold | 38,654 |
| Unique customers | 804 |
| Revenue growth | 21.4% (2026 vs 2025) |

## Findings

### 1. Regional revenue leadership does not always match regional profitability

**Observation.** West generates the most revenue and Central has the weakest profit margin of all regions.

**Supporting evidence.**

- West: revenue $739,814 (31.8% of total), profit $110,799, margin 15.0% across 1,635 orders.
- Central: revenue $503,171, profit $39,865, margin 7.9%.
- Margin spread between the best and weakest region is 7.1%.

**Business implication.** Regional revenue targets alone can hide margin dilution; the weakest-margin region converts sales into profit less efficiently.

**Recommended action.** Review pricing, discounting and product mix in Central before allocating further growth spend there; keep the strongest-margin region as the benchmark.

**Limitation.** Regional differences may reflect product mix or shipping economics not captured in this dataset; the analysis shows association, not causation.

### 2. Technology is the profit engine of the catalogue

**Observation.** Technology contributes the largest share of total profit, while Furniture has the lowest margin.

**Supporting evidence.**

- Technology: profit $146,543 (50.1% of total profit) on revenue $839,893 at a 17.4% margin.
- Furniture: revenue $754,748, profit $19,730, margin 2.6%.

**Business implication.** Category-level margin differences are large enough that product-mix decisions materially change overall profitability.

**Recommended action.** Protect availability and margin in Technology; audit pricing and discount policy in Furniture as a priority.

**Limitation.** Category totals hide sub-category and SKU-level variation, so any action should be validated at that level.

### 3. A concentrated set of products destroys profit

**Observation.** Tables is the largest loss-making sub-category, and 302 products lose money in total.

**Supporting evidence.**

- Worst sub-category: Tables (Furniture) with profit $-17,753 on revenue $208,020 (margin -8.5%).
- Worst individual product: Cubify CubeX 3D Printer Double Head Print with profit $-8,880 on revenue $11,100.
- 1,901 of 10,194 order lines (18.6%) are loss-making, totalling $-157,039.

**Business implication.** Losses are not evenly distributed; a small number of products and discounts account for a disproportionate share of value destruction.

**Recommended action.** Review price floors and discount approvals for the worst sub-category, and evaluate discontinuing or repricing the consistently loss-making products.

**Limitation.** Some losses may be intentional traffic drivers or bundled sales that are not visible in a single order line; confirm commercial intent before delisting.

### 4. Deep discounting is associated with negative profitability

**Observation.** Order lines discounted above 40% generate a small share of revenue and lose money in aggregate, while undiscounted lines carry the highest margin.

**Supporting evidence.**

- Undiscounted lines: revenue $1,105,324 (47.5% of revenue) at a 29.6% margin.
- Lines discounted above 40%: revenue share 5.6%, profit $-100,030, aggregate margin -77.4%.
- 951 of those deeply discounted lines are loss-making.

**Business implication.** Deep discounts add volume but appear to erode profit; the relationship is associational and should be validated with cost and elasticity data.

**Recommended action.** Introduce approval thresholds for discounts above 40% and monitor margin by discount band as a standing KPI.

**Limitation.** The dataset does not record list price, competitor pricing or campaign intent, so the causal effect of discounts on volume cannot be isolated.

### 5. Revenue is seasonal across the historical window

**Observation.** 2026-11 is the strongest month and 2023-02 the weakest, with revenue well above and below the monthly average.

**Supporting evidence.**

- Peak month 2026-11: revenue $118,455 (244.4% of the average month).
- Lowest month 2023-02: revenue $4,520 (9.3% of the average month).
- Highest-revenue quarter: Q4 with $890,010.

**Business implication.** Capacity, inventory and campaign planning should follow the seasonal revenue shape rather than a flat monthly assumption.

**Recommended action.** Plan inventory and staffing ahead of the peak month and use the trough for promotions that protect margin rather than blanket discounting.

**Limitation.** The dataset covers a limited number of years and has no external demand drivers, so seasonal patterns may not repeat exactly.

### 6. The largest segment is not automatically the most profitable one

**Observation.** Consumer is the largest segment by revenue, while Home Office achieves the highest margin.

**Supporting evidence.**

- Consumer: revenue $1,170,660 (50.3% of revenue), margin 11.6%, 2,628 orders.
- Home Office: margin 14.0% on revenue $440,068.
- Top 10 customers account for 6.6% of revenue; the top 10% of customers account for 30.9%.

**Business implication.** Customer concentration is moderate, but segment margin differences justify segment-specific pricing and service levels.

**Recommended action.** Grow the higher-margin Home Office segment and protect the top-decile customers with a retention programme.

**Limitation.** The dataset has no acquisition cost, lifetime value or churn data, so retention economics cannot be quantified.

### 7. Revenue grew 21.4% year over year

**Observation.** Revenue in 2026 was $745,568, compared with $613,934 in 2025.

**Supporting evidence.**

- Year-over-year revenue change: 21.4%.
- Total profit for the full dataset: $292,297 at an overall margin of 12.6%.
- Average order value: $455 across 5,111 distinct orders.

**Business implication.** Growth is measured on the latest full year in the dataset; margin discipline must keep pace with revenue growth.

**Recommended action.** Track revenue and margin growth together each quarter so that growth does not come at the expense of profitability.

**Limitation.** The latest period may not be a complete calendar year in other datasets; verify the date range before annualising or extrapolating.

## Dataset limitations

- The Tableau Sample Superstore dataset is an educational/sample retail dataset, not audited financial data.
- Profit is the order-line profit supplied by the source; fixed overhead, marketing and tax are not included.
- There is no unit-cost, list-price or campaign field, so discount effects cannot be isolated causally.
- Geography covers the United States and Canada; findings do not generalise beyond this sample.
- The window is historical and static; no forecasting is claimed.

## Methodology notes

- Profit margin is always `SUM(profit) / SUM(sales)`, never an average of per-line margins.
- Orders are `COUNT(DISTINCT order_id)`; repeated order IDs are legitimate separate line items.
- Sales is the net revenue supplied by the dataset and is never discounted a second time.
- Discount bands: 0%, 1-20%, 21-40%, 41-60%, 61%+; unknown rates are reported separately.
- All figures are computed from the cleaned dataset by `src/analytics.py` and are reconciled with SQL.

## Data quality summary

- Original rows: 10,194
- Cleaned rows: 10,194
- Rejected rows: 0
- Duplicate rows removed: 0
- Validation checks: {'passed': 11, 'warnings': 0, 'failed': 0}
