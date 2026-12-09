# Project Interview Guide (20+ Project-Specific Q&As)

*Note: Technical implementation details and verified metrics in this guide are aligned with the project contract and will be finalized against the verified codebase and pipeline outputs.*

---

## Python & Software Architecture

### 1. How did you structure the Sales & Financial Analytics project for maintainability?
**Answer:** The project separates concerns into distinct layers: configuration (`src/config.py`), ingestion (`src/acquire_data.py`), transformation (`src/clean_data.py`), quality validation (`src/validate_data.py`), persistence/SQL (`src/database.py`, `sql/`), analytics (`src/analytics.py`), reporting/visualization (`src/reporting.py`, `src/visualization.py`), CLI orchestration (`run_pipeline.py`), and presentation (`app.py`). Each module has a single responsibility and uses `pathlib.Path` for cross-platform compatibility.

### 2. Why did you support `--input path/to/source.csv` in `run_pipeline.py`?
**Answer:** Supporting `--input` decouples the ETL pipeline from a single hardcoded data source. It enables reproducible runs on custom local CSVs, simplifies debugging, and allows automated tests or reviewers to run the pipeline against synthetic or updated retail datasets without modifying source code.

---

## Pandas & Data Cleaning

### 3. Why is it important to preserve `Postal Code` as a string during Pandas ingestion?
**Answer:** In US retail datasets, East Coast postal codes often have leading zeros (e.g., `05401`). Reading them as integers strips the leading zero and corrupts geographic keys. Explicitly casting or reading `Postal Code` as `str` preserves data integrity.

### 4. How did you handle duplicate records and missing values in `clean_data.py`?
**Answer:** Exact duplicate rows are detected and removed, with the count logged in `reports/data_quality_report.json`. Missing values in critical transactional fields (`Order ID`, `Customer ID`, `Order Date`, `Sales`) are dropped and recorded, while non-critical fields are handled without discarding valid financial records.

### 5. What derived features did you engineer in Pandas, and why?
**Answer:** Key derived columns include `Order Year`, `Order Month`, and `Order Quarter` for time-series aggregation; `Shipping Days` (`Ship Date - Order Date`) for fulfillment efficiency; `Profit Margin` (`Profit / Sales`) for unit profitability; and a discount indicator (`Discount > 0`) to isolate the impact of promotional discounting.

---

## ETL & Data Quality

### 6. How does `validate_data.py` prevent silent data corruption?
**Answer:** Before data is loaded into SQLite, `validate_data.py` checks schema completeness, data types, null counts, non-negative `Sales`, positive `Quantity`, valid `Discount` bounds (`0.0` to `1.0`), and chronological consistency (`Ship Date >= Order Date`). All checks are serialized to `reports/data_quality_report.json`.

### 7. Why separate `clean_data.py` and `validate_data.py` instead of combining them?
**Answer:** Separating cleaning from validation enforces an explicit quality gate. Cleaning standardizes and repairs data, while validation independently audits the resulting dataset against business rules and produces an auditable quality report.

---

## SQL & SQLite

### 8. Why use SQLite alongside Pandas in a portfolio analytics project?
**Answer:** SQLite provides a zero-configuration relational database (`database/sales.db`) that demonstrates production-style SQL querying (`sql/schema.sql`, `sql/business_queries.sql`) without requiring an external database server. It also allows cross-checking Python/Pandas KPIs against SQL aggregations.

### 9. How did you prevent SQL-to-Python metric drift?
**Answer:** Both `src/analytics.py` and `sql/business_queries.sql` implement identical KPI definitions (e.g., `COUNT(DISTINCT order_id)` for Distinct Orders and `SUM(profit) / SUM(sales)` for Profit Margin), and the automated test suite reconciles Python and SQL KPI results.

### 10. What types of analytical queries are included in `sql/business_queries.sql`?
**Answer:** The SQL suite includes 17+ queries covering executive KPIs, monthly and yearly revenue/profit trends, YoY growth, category and sub-category profitability, top/bottom 10 products, discount band impact on margin, regional and state rankings, customer segment performance, top customers by LTV, and shipping mode lead times.

### 11. Why did you add indexes in `sql/schema.sql`?
**Answer:** Indexing frequently filtered and grouped columns (such as `order_date`, `region`, `category`, `customer_id`, and `order_id`) accelerates analytical aggregations and dashboard query responsiveness as dataset size grows.

---

## Financial Metrics & Business Interpretation

### 12. Why is Average Order Value (AOV) calculated using `COUNT(DISTINCT Order ID)` instead of `COUNT(*)`?
**Answer:** Because the dataset grain is one row per **order line item**, a single order with 3 products appears as 3 rows. Dividing `SUM(Sales)` by `COUNT(*)` would yield average line-item value, not Average Order Value. Using `COUNT(DISTINCT Order ID)` gives the true order-level AOV.

### 13. How do you compute Profit Margin, and how do you handle division by zero?
**Answer:** Profit Margin is computed as `(Total Profit / Total Revenue) * 100`. Both Python and SQL guard against zero-revenue slices (such as empty filter results) by returning `0.0` when `Total Revenue == 0`.

### 14. Why can a product or sub-category have high revenue but negative profit?
**Answer:** High revenue paired with negative profit typically stems from aggressive discounting, high shipping/fulfillment costs, or low base margins—commonly observed in Superstore categories like Furniture (e.g., Tables) when discounts exceed ~20–30%.

### 15. What are the limitations of the Superstore dataset for financial decision-making?
**Answer:** It is a static educational retail dataset without explicit COGS breakdowns, fixed overhead, marketing acquisition costs, or customer return rates. Recommendations must therefore focus on directional margin, discount discipline, and product-mix optimization rather than audited net income.

---

## Dashboard Development & Excel Reporting

### 16. How did you design the Streamlit dashboard for executive and analyst usability?
**Answer:** `app.py` organizes insights into five progressive sections—Executive Overview, Product Analytics, Financial Analytics, Customer & Regional Analytics, and Business Insights & Data Explorer—paired with persistent sidebar global filters (Date Range, Region, Category, Segment) and CSV export.

### 17. How does the dashboard handle empty filter combinations?
**Answer:** When a user selects a filter combination that matches zero rows, `app.py` displays a clear warning/empty-state message instead of rendering broken charts or raising division-by-zero errors.

### 18. Why include an automated Excel report (`reports/financial_report.xlsx`) in addition to the Streamlit app?
**Answer:** Business stakeholders and finance teams frequently require offline, shareable spreadsheets for executive review. Automating `financial_report.xlsx` ensures formatted KPI summaries, regional/category breakdowns, and product tables stay synchronized with the pipeline.

---

## Testing & CI/CD

### 19. How does the test suite run in GitHub Actions without requiring external network access or private credentials?
**Answer:** Automated tests in `tests/` use deterministic synthetic fixtures that mirror the Superstore schema. This ensures `python -m pytest -q` runs reliably in CI (`.github/workflows/ci.yml`) on every push and pull request.

### 20. What kinds of bugs do your automated tests catch?
**Answer:** The 20+ tests verify data cleaning rules, validation thresholds, schema integrity, SQLite loading, SQL query execution, Python-vs-SQL KPI reconciliation, edge cases like zero-revenue margin calculations, and Excel/JSON report generation.

---

## AI-Assisted Development

### 21. How did you collaborate with AI agents while maintaining engineering rigor?
**Answer:** Work was divided via an explicit contract (`.agent-sync/CONTRACT.md`) separating architecture, documentation, QA, and GitHub governance (AGY) from application/ETL/test implementation (DeepSeek). Every claimed output, KPI, and test result was independently executed and verified rather than trusted at face value.
