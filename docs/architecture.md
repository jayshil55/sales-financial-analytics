# System Architecture

## 1. Overview
The **Sales & Financial Analytics Dashboard** is a modular, end-to-end data engineering and business intelligence application built with Python, Pandas, SQLite, SQL, openpyxl, and Streamlit. It transforms raw retail transaction data into validated datasets, a relational SQLite database, automated Excel financial reports, and an interactive five-section analytics dashboard.

## 2. High-Level Data Flow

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

## 3. System Components & Responsibilities

| Component | Path | Responsibility |
| --- | --- | --- |
| **Pipeline Orchestrator** | `run_pipeline.py` | CLI entry point supporting default execution and `--input <path>` override; coordinates acquisition, cleaning, validation, database loading, analytics, and reporting. |
| **Configuration** | `src/config.py` | Centralizes project paths, directory constants, expected schema definitions, and validation thresholds using cross-platform `pathlib.Path`. |
| **Data Acquisition** | `src/acquire_data.py` | Acquires the public Superstore dataset (or loads a user-supplied CSV) into `data/raw/`. |
| **Data Cleaning** | `src/clean_data.py` | Standardizes column names/types, parses dates, handles duplicates and missing values, derives financial/time features, and outputs `data/processed/cleaned_sales.csv`. |
| **Data Validation** | `src/validate_data.py` | Verifies schema completeness, null thresholds, numeric bounds, and date consistency; emits `reports/data_quality_report.json`. |
| **Database Layer** | `src/database.py`, `sql/schema.sql`, `sql/business_queries.sql` | Initializes the SQLite database (`database/sales.db`), loads the `sales` table, and executes analytical SQL queries. |
| **Analytics Engine** | `src/analytics.py` | Computes core financial KPIs, period-over-period growth, category/product profitability, and customer/regional metrics; writes `reports/kpi_summary.json` and reconciles against SQL queries. |
| **Reporting & Visualization** | `src/reporting.py`, `src/visualization.py` | Generates formatted multi-sheet Excel workbooks (`reports/financial_report.xlsx`), evidence-based narrative insights (`reports/business_insights.md`), and reusable Plotly/Matplotlib charts. |
| **Interactive Dashboard** | `app.py` | Streamlit application providing 5 analytical sections, global sidebar filters, KPI cards, interactive charts, and CSV data export. |
| **Exploratory Notebook** | `notebooks/exploratory_analysis.ipynb` | Reproducible Jupyter notebook for exploratory data analysis. |
| **Automated Tests** | `tests/` | Pytest suite covering ETL, validation, SQL/Python KPI reconciliation, reporting, and edge cases using deterministic fixtures. |

## 4. Key Design Decisions
1. **SQLite as Single Source of Truth for BI Queries:** Loading cleaned data into `database/sales.db` (`sales` table) enables standard SQL analytics (`sql/business_queries.sql`) alongside Pandas-based calculations, with automated reconciliation between both layers.
2. **Cross-Platform Path Management:** All file paths are resolved relative to the project root using `pathlib.Path` so the pipeline and dashboard run identically on Windows, macOS, and Linux.
3. **Deterministic Testing:** Automated tests use synthetic/fixture datasets rather than requiring network access or external credentials, enabling reliable CI execution on GitHub Actions.
4. **Separation of Code and Data:** Raw and derived record-level datasets (`data/raw/`, `data/processed/`, `database/*.db`) are excluded from Git to respect third-party dataset terms and keep the repository lightweight.

## 5. Dependency Relationships
- `run_pipeline.py` → `src.config`, `src.acquire_data`, `src.clean_data`, `src.validate_data`, `src.database`, `src.analytics`, `src.reporting`
- `app.py` → `src.config`, `src.database`, `src.analytics`, `src.visualization`
- `src.database` → `sql/schema.sql`, `sql/business_queries.sql`

## 6. Error Handling Strategy
- Missing or malformed `--input` files fail fast with clear CLI error messages.
- Data validation logs schema mismatches, null counts, and anomalies to `reports/data_quality_report.json`.
- The Streamlit dashboard handles empty filter selections gracefully with informative UI states rather than division-by-zero or empty-dataframe exceptions.
