# Sales & Financial Analytics Dashboard

End-to-end retail sales and financial analytics using Python, SQL, SQLite, Streamlit, and Excel with automated ETL, interactive dashboards, and business intelligence reporting.

---

## 1. Project Overview
The **Sales & Financial Analytics Dashboard** is an industry-oriented Data Analytics and Business Intelligence portfolio project. It transforms raw retail order-line transactions into a validated dataset, an indexed SQLite database, 19 analytical SQL queries, a formatted 8-sheet Excel financial workbook, and an interactive five-section Streamlit web application.

## 2. Business Problem
Retail teams often rely on fragmented spreadsheets with inconsistent KPI definitions and limited visibility into how aggressive discounting erodes profit margins across product sub-categories and regions. This project establishes a reproducible ETL pipeline and a reconciled Python/SQL analytics layer to surface margin leakage, product-level losses, regional disparities, and customer concentration.

## 3. Project Objectives
- Automate data acquisition, cleaning, feature engineering, and validation (`run_pipeline.py`).
- Reconcile all headline financial KPIs between Python (`src/analytics.py`) and SQL (`sql/business_queries.sql`).
- Deliver an interactive 5-section Streamlit dashboard (`app.py`) with 4 global filters and CSV export.
- Generate an executive-ready 8-sheet Excel workbook (`reports/financial_report.xlsx`) with 9 native charts and evidence-based insights (`reports/business_insights.md`).
- Enforce engineering quality with 77 automated `pytest` tests and GitHub Actions CI.

## 4. Technology Stack
- **Language:** Python 3.13.4
- **Data Engineering & Analytics:** pandas 3.1.2, numpy 2.5.5
- **Database & Querying:** SQLite (`database/sales.db`), SQL (`sql/schema.sql`, `sql/business_queries.sql`)
- **Dashboard & Visualization:** Streamlit 1.68.0, Plotly 7.2.0
- **Reporting & Notebooks:** openpyxl 3.1.5, xlrd 2.0.2, Jupyter (`nbformat`, `nbconvert`, `nbclient`)
- **Testing & CI/CD:** pytest 9.2.0, GitHub Actions

## 5. System Architecture

```mermaid
flowchart LR
    A[Raw Dataset] --> B[Data Validation]
    B --> C[ETL Pipeline]
    C --> D[Cleaned Data]
    D --> E[SQLite Database]
    E --> F[Analytics Engine]
    F --> G[Streamlit Dashboard]
    F --> H[Excel Report]
    F --> I[Business Insights]
```

See [docs/architecture.md](docs/architecture.md) for detailed component responsibilities and design decisions.

## 6. ETL Workflow
1. **Acquire (`src/acquire_data.py`):** Loads the Tableau Sample Superstore workbook (`data/raw/sample_superstore.xls`, sheet `Orders`) or a custom `--input` CSV/Excel file and records SHA-256 provenance in `data/raw/acquisition_metadata.json`.
2. **Clean (`src/clean_data.py`):** Normalizes 21 raw columns to `snake_case`, parses US dates, converts accounting strings, preserves `Postal Code` as string and negative profits as valid business results, and derives 8 analytical fields (`29` columns total).
3. **Validate (`src/validate_data.py`):** Executes 11 data quality checks (schema, uniqueness, date ordering, bounds, row reconciliation) and writes `reports/data_quality_report.json`.
4. **Load & Query (`src/database.py`):** Builds the indexed `sales` table in `database/sales.db` and executes 19 analytical queries from `sql/business_queries.sql`.
5. **Analyze & Report (`src/analytics.py`, `src/reporting.py`):** Computes and reconciles Python/SQL KPIs, writes `reports/kpi_summary.json`, builds `reports/financial_report.xlsx` (and re-verifies its values via `openpyxl`), and generates `reports/business_insights.md`.

## 7. Dataset Source and Attribution
- **Dataset:** Tableau Sample Superstore (educational/sample retail transaction data)
- **Reference Sources:**
  - [Tableau Public Sample Data](https://public.tableau.com/app/learn/sample-data) (`sample_-_superstore.xls`)
  - [Kaggle Superstore Dataset Final](https://www.kaggle.com/datasets/vivek468/superstore-dataset-final)
- **Verified Shape & Range:** `10,194` order lines (`5,111` distinct orders, `804` unique customers, `1,852` products), spanning `2023-01-03` to `2026-12-30` (USD).
- **Redistribution Policy:** Raw and derived record-level data files (`data/raw/`, `data/processed/`, `database/*.db`, `reports/*.xlsx`) are excluded from Git. See [data/README.md](data/README.md) for acquisition instructions.

## 8. Financial KPI Summary (Verified)

| Financial KPI | Verified Value | Definition |
| --- | --- | --- |
| **Total Revenue** | **$2,326,534.35** | `SUM(sales)` |
| **Total Profit** | **$292,296.81** | `SUM(profit)` (preserves 1,901 loss lines) |
| **Profit Margin** | **12.56%** | `SUM(profit) / SUM(sales) * 100` |
| **Distinct Orders** | **5,111** | `COUNT(DISTINCT order_id)` |
| **Average Order Value (AOV)** | **$455.20** | `Total Revenue / Distinct Orders` |
| **Units Sold** | **38,654** | `SUM(quantity)` |
| **Unique Customers** | **804** | `COUNT(DISTINCT customer_id)` |
| **Revenue Growth (2026 vs 2025)** | **+21.44%** | `$745,567.53` vs `$613,933.58` (YTD `<= Dec 9`: `+26.67%`) |

All headline KPIs reconcile between Python (`src/analytics.py`) and SQL (`sql/business_queries.sql`).

## 9. Actual Business Findings
1. **Regional Profit Disparity:** **West** leads with `$739,814` revenue (`31.8%` share) and `$110,799` profit (`15.0%` margin), whereas **Central** lags at `7.9%` margin (`$39,865` profit on `$503,171` revenue)—a `7.1` percentage-point spread.
2. **Technology Drives Profit:** **Technology** generates `$146,543` profit (`50.1%` of total profit, `17.4%` margin) on `$839,893` revenue, while **Furniture** earns just `2.6%` margin (`$19,730` profit on `$754,748` revenue).
3. **Concentrated Product Losses:** **1,901** order lines (`18.6%`) are loss-making (`-$157,039` total loss). **Tables** is the worst sub-category (`-$17,753` profit, `-8.5%` margin), and `302` products lose money overall.
4. **Deep Discounting Erodes Margin:** Undiscounted lines (`0%`) generate `$1,105,324` (`47.5%` of revenue) at a `29.6%` margin, whereas lines discounted `>40%` (`5.6%` of revenue) lose `-$100,030` (`-77.4%` aggregate margin).
5. **Seasonality:** **2026-11** is the peak month (`$118,455`, `244.4%` of monthly average), **2023-02** is the trough (`$4,520`), and **Q4** is the strongest quarter (`$890,010`).
6. **Segment Margin vs Volume:** **Consumer** leads in revenue (`$1,170,660`, `50.3%` share, `11.6%` margin), while **Home Office** achieves the highest margin (`14.0%` on `$440,068`). Top `10%` of customers account for `30.9%` of revenue.
7. **Top-Line Growth:** Full-year revenue grew `+21.44%` in 2026 (`$745,568` vs `$613,934` in 2025).

## 10. Dashboard Features & SQL Analytics
- **5 Dashboard Sections (`app.py`):** Executive Overview, Product Analytics, Financial Analytics, Customer & Regional Analytics, and Business Insights & Data Explorer.
- **4 Global Filters:** Date Range, Region, Category, and Customer Segment—updating all KPIs and charts dynamically, with graceful empty-state handling and filtered CSV export.
- **19 SQL Analytical Queries (`sql/business_queries.sql`):** Uses `GROUP BY`, `CASE`, CTEs, window functions (`LAG`, `ROW_NUMBER`, `SUM OVER`), and `CROSS JOIN` revenue-share calculations against `database/sales.db`.

## 11. Excel Financial Reporting
`reports/financial_report.xlsx` contains **8 formatted sheets** and **9 native Excel charts**:
1. `Executive Summary` (KPIs, Python↔SQL reconciliation, category pie chart)
2. `Monthly Performance` (monthly & annual tables + 2 charts)
3. `Regional Performance` (regional & state tables + bar chart)
4. `Category Performance` (category & sub-category tables + 2 charts)
5. `Product Profitability` (top/bottom 10 & top 60 products + chart)
6. `Discount Analysis` (discount band table + 2 charts)
7. `Data Quality` (row reconciliation, 11 validation checks)
8. `Cleaned Sales` (all 10,194 cleaned order lines)

## 12. Installation & Execution

### Windows (PowerShell)
```powershell
git clone https://github.com/jayshil55/sales-financial-analytics.git
cd sales-financial-analytics
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### Linux / macOS
```bash
git clone https://github.com/jayshil55/sales-financial-analytics.git
cd sales-financial-analytics
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### Execution Commands
```bash
# 1. Run the full ETL, SQL, and Excel reporting pipeline
python run_pipeline.py

# Or run with a custom CSV/Excel source
python run_pipeline.py --input path/to/source.csv

# 2. Launch the interactive Streamlit dashboard
python -m streamlit run app.py

# 3. Run automated tests (requires requirements-dev.txt)
python -m pytest -q
```

## 13. Automated Test Results & Validation
- **Pytest Suite:** `77 passed in 31.51s` (`0` failed, `0` skipped) covering data cleaning, validation, acquisition error handling, SQLite build/idempotency, 19 SQL queries, Python↔SQL reconciliation, Excel workbook verification, and Streamlit `AppTest` across all 5 pages and filters.
- **EDA Notebook:** `notebooks/exploratory_analysis.ipynb` (`39` cells, `25` code cells) executed with `0` errors.
- **Full QA Record:** See [docs/validation_report.md](docs/validation_report.md).

## 14. Dashboard Screenshots
Automated headless browser screenshot capture (`agent-browser` / Playwright / Selenium) was not available in the build environment. To capture screenshots manually after running `python run_pipeline.py`:
1. Launch `python -m streamlit run app.py` and open `http://localhost:8501`.
2. Navigate through each of the 5 sidebar sections (`Executive Overview`, `Product Analytics`, `Financial Analytics`, `Customer & Regional Analytics`, `Business Insights & Data Explorer`) and save screenshots under `docs/screenshots/`.

## 15. Repository Structure

```text
sales-financial-analytics/
├── app.py                          # Interactive 5-section Streamlit dashboard
├── run_pipeline.py                 # End-to-end ETL & reporting CLI
├── requirements.txt                # Pinned runtime dependencies (Python 3.13.4)
├── requirements-dev.txt            # Pinned dev/test/notebook dependencies
├── LICENSE                         # MIT License (code) + dataset notice
├── README.md                       # Project documentation
├── .gitignore                      # Excludes venvs, caches, secrets, raw/derived data
├── .github/workflows/ci.yml        # GitHub Actions CI (Python 3.13, pytest)
├── .streamlit/                     # Streamlit configuration
├── data/
│   ├── README.md                   # Dataset provenance & acquisition guide
│   ├── raw/                        # Raw source files (gitignored)
│   └── processed/                  # Cleaned dataset (gitignored)
├── database/                       # SQLite database sales.db (gitignored)
├── src/                            # Modular Python ETL, analytics & reporting package
├── sql/
│   ├── schema.sql                  # SQLite schema & 5 indexes
│   └── business_queries.sql        # 19 analytical SQL queries
├── notebooks/
│   └── exploratory_analysis.ipynb  # Executed 39-cell EDA notebook
├── reports/                        # Generated KPI JSON, quality report, insights, Excel
└── docs/                           # Architecture, data dictionary, methodology, guides, validation
```

## 16. Known Limitations
- **Sample/Educational Data:** Tableau Sample Superstore is synthetic/educational retail data, not audited corporate financials. Dates span `2023-01-03` through `2026-12-30`, including `277` synthetic rows after `2026-12-09` from Tableau's forward-shifted sample window.
- **Scope of Financial Fields:** Order-line `Profit` excludes fixed overhead, marketing spend, taxes, and product returns; no separate unit-cost or list-price column is provided, so discount findings are associational rather than causal.

## 17. Author & License
- **Author:** Jayshil Patel — [@jayshil55](https://github.com/jayshil55) (Target roles: Data Analyst, Business Intelligence Analyst, Business Analyst)
- **License:** [MIT License](LICENSE) for original code, SQL, and documentation; third-party sample data remains subject to its provider's terms.
- **AI-Assisted Development Disclosure:** This project was architected, implemented, documented, and independently verified using a multi-agent AI workflow (AGY for architecture, documentation, QA, and GitHub integration; DeepSeek for Python/SQL/dashboard implementation and test engineering) under human project ownership.
