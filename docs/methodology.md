# Analytical & Engineering Methodology

## 1. Data Cleaning & Standardization
1. **Column Normalization:** Column names are standardized (trimmed whitespace and consistent naming convention for SQLite compatibility while preserving display labels in the dashboard).
2. **Type Enforcement:**
   - `Order Date` and `Ship Date` are parsed into ISO-8601 date/datetime values.
   - `Sales`, `Discount`, and `Profit` are cast to floating-point numbers.
   - `Quantity` is cast to integer.
   - `Postal Code` (if present) is preserved as a string to retain leading zeros.
3. **Duplicate Handling:** Exact duplicate rows are identified and removed during cleaning, with the duplicate count logged in `reports/data_quality_report.json`.
4. **Missing-Value Handling:**
   - Rows missing critical identifiers (`Order ID`, `Customer ID`, `Order Date`, `Sales`) are flagged and dropped if unrecoverable.
   - Non-critical missing attributes (e.g., `Postal Code`) are handled explicitly without dropping valid financial transactions.
5. **Anomaly & Range Checks:**
   - Verify `Quantity > 0` and `Sales >= 0`.
   - Verify `0.0 <= Discount <= 1.0`.
   - Verify `Ship Date >= Order Date`.

## 2. Financial Formulas
All KPIs are computed consistently across both Python (`src/analytics.py`) and SQL (`sql/business_queries.sql`):

- **Total Revenue:** $\sum \text{Sales}$
- **Total Profit:** $\sum \text{Profit}$
- **Profit Margin (%):** $\frac{\sum \text{Profit}}{\sum \text{Sales}} \times 100$ (returns `0.0` if Total Revenue is `0`)
- **Distinct Orders:** $\text{COUNT}(\text{DISTINCT } \text{Order ID})$
- **Average Order Value (AOV):** $\frac{\sum \text{Sales}}{\text{COUNT}(\text{DISTINCT } \text{Order ID})}$
- **Units Sold:** $\sum \text{Quantity}$
- **Unique Customers:** $\text{COUNT}(\text{DISTINCT } \text{Customer ID})$
- **Revenue Growth (%):** $\frac{\text{Revenue}_{t} - \text{Revenue}_{t-1}}{\text{Revenue}_{t-1}} \times 100$ comparing the latest full period against the prior period (or YoY).

## 3. SQL Methodology
- Cleaned records are loaded into the `sales` table in `database/sales.db`.
- `sql/schema.sql` defines the table structure and supporting indexes on date, region, category, and customer/order keys.
- `sql/business_queries.sql` contains 19 named analytical queries covering executive KPIs, monthly/yearly revenue and profit trends, YoY growth, category & sub-category profitability, top/bottom products, discount band impact on margin, regional performance, customer segment breakdown, top customers, customer concentration, and cumulative revenue.
- Automated tests verify that SQL KPI outputs match Python Pandas outputs within floating-point tolerance (`1e-6`).

## 4. Analytical Assumptions
- All monetary values (`Sales`, `Profit`) are denominated in USD.
- `Profit` represents net profit after product cost and discounts as provided in the source dataset; fixed overhead, marketing spend, and taxes are not included in the source data.
- Each row represents a single order line item; therefore, order-level metrics (`Distinct Orders`, `Average Order Value`) aggregate by `Order ID` rather than row count.

## 5. Dataset Limitations
- **Sample / Educational Nature:** The Tableau Sample Superstore dataset is a synthetic/educational retail dataset created for BI demonstration, not audited corporate financial statements.
- **Static Historical Window & Future-Dated Sample Records:** The dataset spans `2023-01-03` to `2026-12-30` (a 4-year educational window periodically shifted forward by Tableau), including 277 synthetic rows dated `2026-12-10` to `2026-12-30`. Headline YoY growth (`+21.44%`) compares full-year 2026 against full-year 2025; equivalent YTD (`<= Dec 9`) comparison yields `+26.67%`.
- **No Cost Breakdown:** Unit cost (`COGS`) is not explicitly provided as a separate column; it is implied by `Sales - Profit`.
- **US-Centric Geography:** Regional analysis applies to US states and regions only.
