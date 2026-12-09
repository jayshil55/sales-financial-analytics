# Sales & Financial Analytics Dashboard

End-to-end retail sales and financial analytics using Python, SQL, SQLite, Streamlit, and Excel with automated ETL, interactive dashboards, and business intelligence reporting.

---

## 1. Project Overview
The **Sales & Financial Analytics Dashboard** is an industry-oriented Business Intelligence and Data Analytics portfolio project. It transforms raw retail order-line transactions into a validated dataset, a relational SQLite database, automated SQL analytical views, a formatted multi-sheet Excel financial report, and an interactive five-section Streamlit web application.

## 2. Business Problem
Retail decision-makers often struggle with fragmented spreadsheets, inconsistent KPI definitions between finance and operations teams, and limited visibility into how aggressive discounting erodes profit margins across product sub-categories and regions. Without an automated pipeline and a single source of truth, identifying loss-making products and high-value customer segments is slow and error-prone.

## 3. Project Objectives
- Build a reproducible, automated ETL pipeline (`run_pipeline.py`) that ingests, cleans, validates, and loads retail sales data into SQLite.
- Establish a single source of truth where Python (`src/analytics.py`) and SQL (`sql/business_queries.sql`) KPIs reconcile exactly.
- Deliver an interactive five-section Streamlit dashboard (`app.py`) with global filtering and CSV export.
- Generate an executive-ready, multi-sheet Excel financial workbook (`reports/financial_report.xlsx`) and evidence-based business insights (`reports/business_insights.md`).
- Enforce software engineering quality with 20+ automated `pytest` tests and GitHub Actions CI.

## 4. Key Features
- **Automated ETL & CLI:** Run `python run_pipeline.py` or pass a custom file with `python run_pipeline.py --input path/to/source.csv`.
- **Data Quality Gate:** Automated schema, type, duplicate, and range checks saved to `reports/data_quality_report.json`.
- **SQLite & 17+ SQL Queries:** Indexed `sales` table in `database/sales.db` queried via `sql/business_queries.sql`.
- **Financial KPI Engine:** Computes Total Revenue, Total Profit, Profit Margin, Distinct Orders, Average Order Value (AOV), Units Sold, Unique Customers, and Revenue Growth.
- **Interactive 5-Section Dashboard:** Executive Overview, Product Analytics, Financial Analytics, Customer & Regional Analytics, and Business Insights & Data Explorer.
- **Automated Excel & Markdown Reporting:** Generates `reports/financial_report.xlsx`, `reports/kpi_summary.json`, and `reports/business_insights.md`.

## 5. Technology Stack
- **Language:** Python 3.11+
- **Data Engineering & Analytics:** Pandas, NumPy
- **Database & Querying:** SQLite, SQL
- **Dashboard & Visualization:** Streamlit, Plotly, Matplotlib / Seaborn
- **Reporting:** openpyxl, Jupyter Notebook
- **Testing & CI/CD:** pytest, GitHub Actions

## 6. System Architecture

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

## 7. ETL Workflow
1. **Acquire (`src/acquire_data.py`):** Loads the public Sample Superstore dataset (or a user-supplied `--input` CSV) into `data/raw/`.
2. **Clean (`src/clean_data.py`):** Standardizes column names, parses `Order Date` and `Ship Date`, removes exact duplicates, enforces numeric/string types, and engineers time, shipping, and margin features.
3. **Validate (`src/validate_data.py`):** Audits schema, null counts, numeric bounds, and date consistency; outputs `reports/data_quality_report.json`.
4. **Load (`src/database.py`):** Creates the `sales` table (`sql/schema.sql`) in `database/sales.db` and loads cleaned records.
5. **Analyze & Report (`src/analytics.py`, `src/reporting.py`):** Executes Python & SQL KPIs, writes `reports/kpi_summary.json`, `reports/financial_report.xlsx`, and `reports/business_insights.md`.

## 8. Dataset Source and Attribution
- **Dataset:** Tableau Sample Superstore (educational/sample retail transaction dataset).
- **Reference Sources:**
  - [Tableau Public Sample Data](https://public.tableau.com/app/learn/sample-data)
  - [Kaggle Superstore Dataset Final](https://www.kaggle.com/datasets/vivek468/superstore-dataset-final)
- **Attribution & Redistribution:** Raw and derived record-level data files (`data/raw/`, `data/processed/`, `database/*.db`) are excluded from Git to respect third-party dataset terms. See [data/README.md](data/README.md) for acquisition details.

## 9. Repository Structure

```text
sales-financial-analytics/
├── app.py                          # Interactive 5-section Streamlit dashboard
├── run_pipeline.py                 # End-to-end ETL & reporting CLI
├── requirements.txt                # Production dependencies
├── requirements-dev.txt            # Development & testing dependencies
├── LICENSE                         # MIT License (code) + dataset notice
├── README.md                       # Project documentation
├── .gitignore                      # Excludes venvs, caches, secrets, raw/derived data
├── .github/workflows/ci.yml        # GitHub Actions CI workflow
├── .streamlit/                     # Streamlit configuration
├── data/
│   ├── README.md                   # Dataset provenance & acquisition instructions
│   ├── raw/                        # Raw source files (gitignored)
│   └── processed/                  # Cleaned dataset (gitignored)
├── database/                       # SQLite database sales.db (gitignored)
├── src/                            # Modular Python ETL, analytics & reporting package
├── sql/
│   ├── schema.sql                  # SQLite schema & indexes
│   └── business_queries.sql        # 17+ analytical SQL queries
├── notebooks/
│   └── exploratory_analysis.ipynb  # Reproducible EDA notebook
├── reports/                        # Generated KPI JSON, quality report, insights, Excel
└── docs/                           # Architecture, data dictionary, methodology, guides
```

## 10. Installation Instructions

### Windows Setup (PowerShell)
```powershell
git clone https://github.com/jayshil55/sales-financial-analytics.git
cd sales-financial-analytics
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### Linux and macOS Setup
```bash
git clone https://github.com/jayshil55/sales-financial-analytics.git
cd sales-financial-analytics
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
```

## 11. Dataset Acquisition
Run the default pipeline to automatically acquire the public dataset, or pass a local CSV:
```bash
python run_pipeline.py --input path/to/superstore.csv
```
See [data/README.md](data/README.md) for manual download links.

## 12. Pipeline Execution
```bash
python run_pipeline.py
```
This generates `data/processed/cleaned_sales.csv`, `database/sales.db`, `reports/financial_report.xlsx`, `reports/kpi_summary.json`, `reports/data_quality_report.json`, and `reports/business_insights.md`.

## 13. Dashboard Launch
```bash
python -m streamlit run app.py
```

## 14. SQL Analytics
Analytical queries in [sql/business_queries.sql](sql/business_queries.sql) run directly against the `sales` table in `database/sales.db`, covering executive KPIs, monthly/yearly trends, category/sub-category profitability, discount impact, regional/state rankings, customer LTV, and shipping performance.

## 15. Financial KPIs
- **Total Revenue:** Sum of `Sales`
- **Total Profit:** Sum of `Profit`
- **Profit Margin:** `(Total Profit / Total Revenue) * 100`
- **Distinct Orders:** `COUNT(DISTINCT Order ID)`
- **Average Order Value (AOV):** `Total Revenue / Distinct Orders`
- **Units Sold:** Sum of `Quantity`
- **Unique Customers:** `COUNT(DISTINCT Customer ID)`
- **Revenue Growth:** Period-over-period percentage change in revenue

## 16. Excel Reporting
The pipeline generates `reports/financial_report.xlsx` with formatted executive KPI summaries, category and regional breakdowns, and top/bottom product performance tables.

## 17. Actual Analytical Findings
*Pending pipeline execution and independent QA verification. Actual verified row count, date range, KPIs, and findings will be populated after execution.*

## 18. Testing and Validation
Run the automated test suite:
```bash
python -m pytest -q
```
See [docs/validation_report.md](docs/validation_report.md) for the full QA verification record (populated after execution).

## 19. Dashboard Screenshots
*Pending dashboard launch and screenshot capture under `docs/screenshots/`.*

## 20. Limitations
- Uses sample/educational retail data rather than audited corporate financials.
- Does not include separate COGS, fixed overhead, marketing spend, or product return rates.
- Static historical time window (US regions only).

## 21. Future Improvements
- Add automated forecasting (Prophet / ARIMA) for monthly revenue.
- Integrate RFM customer segmentation clustering and cohort retention analysis.
- Add scheduled incremental ingestion from cloud storage or REST APIs.

## 22. Author Information
- **Author:** Jayshil Patel
- **GitHub:** [@jayshil55](https://github.com/jayshil55)
- **Target Roles:** Data Analyst, Business Intelligence Analyst, Business Analyst

## 23. License and AI-Assisted Development Disclosure
- **Code License:** [MIT License](LICENSE) (original code, SQL, and documentation).
- **Dataset Terms:** Sample Superstore data remains subject to its original provider's terms and is not redistributed in this repository.
- **AI-Assisted Development Disclosure:** This project was architected, implemented, documented, and independently verified using a multi-agent AI workflow (AGY for architecture, documentation, QA, and Git integration; DeepSeek for Python/SQL/dashboard implementation and test engineering) under human project ownership.
