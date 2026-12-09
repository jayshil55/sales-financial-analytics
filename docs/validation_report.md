# Independent Quality Assurance & Validation Report

**Validated By:** AGY (Independent QA & GitHub Integration Lead)
**Validation Date:** 2026-12-09
**Environment:** Windows 10/11, PowerShell 5.1, Python 3.13.4 (`.venv\Scripts\python.exe`)

---

## 1. Summary of Validation Checks

| Check Name | Status | Execution Evidence / Output | Remaining Issue |
| --- | --- | --- | --- |
| **Dependency & Environment Check** | PASS | Python 3.13.4; `pandas==3.1.2`, `numpy==2.5.5`, `streamlit==1.68.0`, `plotly==7.2.0`, `openpyxl==3.1.5`, `xlrd==2.0.2`, `pytest==9.2.0` installed in `.venv`. | None |
| **Dataset Provenance & Checksum** | PASS | Tableau Sample Superstore (`data/raw/sample_superstore.xls`, 3,422,208 bytes, SHA-256 `5045ed4fec49cae2cc0dfc5ab0d204ba09efa767fe00c996822499e8cc42fbbd`, sheet `Orders`). Recorded in `data/raw/acquisition_metadata.json`. | Educational sample data; excluded from Git. |
| **Dataset Shape & Date Range** | PASS | Raw: 10,194 rows × 21 cols. Cleaned (`data/processed/cleaned_sales.csv`): 10,194 rows × 29 cols. Dates: `2023-01-03` to `2026-12-30` (0 rejected, 0 duplicates). | 277 synthetic rows dated `2026-12-10`–`2026-12-30` (documented below). |
| **End-to-End ETL Pipeline** | PASS | `.\.venv\Scripts\python.exe run_pipeline.py` exited with code `0` in 1m20s, generating all 8 expected artifacts. | None |
| **Data Quality Report** | PASS | `reports/data_quality_report.json`: 11/11 validation checks passed, 0 warnings, 0 failures; 1,901 negative-profit lines intentionally preserved. | None |
| **SQLite Database Integrity** | PASS | `database/sales.db` (`sales` table): 10,194 rows; `PRAGMA integrity_check` returned `('ok',)`. | None |
| **SQL Analytical Queries (19)** | PASS | `sql/business_queries.sql`: 19/19 named queries executed with 0 errors (`reports/sql_query_results.json`). | None |
| **Python ↔ SQL KPI Reconciliation** | PASS | Headline KPIs reconcile exactly: Revenue `$2,326,534.35`, Profit `$292,296.81`, Margin `12.56%`, Distinct Orders `5,111`, AOV `$455.20`, Units `38,654`, Customers `804`. | None |
| **YoY Growth Period Verification** | PASS | Full-year 2026 (`$745,567.53`) vs 2025 (`$613,933.58`) = `+21.44%`. Equivalent YTD (`<= Dec 9`) 2026 (`$697,494.67`) vs 2025 (`$550,645.02`) = `+26.67%`. | Documented in methodology & README. |
| **Excel Workbook Verification** | PASS | `reports/financial_report.xlsx` opened via `openpyxl`: 8 sheets (`Executive Summary`..`Cleaned Sales`), 9 native charts, headline values reconciled. | None |
| **EDA Notebook Execution** | PASS | `notebooks/exploratory_analysis.ipynb`: 39 total cells (25 code cells), 0 cell execution errors. | None |
| **Automated Test Suite (`pytest`)** | PASS | `.\.venv\Scripts\python.exe -m pytest -q`: **77 passed in 31.51s** (0 failed, 0 skipped). | None |
| **Dashboard Launch & Navigation** | PASS | Streamlit server `/_stcore/health` returned `ok`; 13 AppTest tests verify all 5 sections, 4 global filters, empty filter state, CSV export, and missing-data error handling. | None |
| **Dashboard Screenshots** | NOT VERIFIED | `agent-browser`, Playwright, and Selenium are not installed; headless Chrome captured before Streamlit WebSocket hydration. | Manual capture instructions provided in `README.md`. |
| **CI Workflow Compatibility** | PASS | Updated `.github/workflows/ci.yml` to target Python `3.13` matching the tested dependency pins. | Pending live GitHub Actions run after push. |

---

## 2. Dataset Date Range & YoY Growth Investigation

1. **Why dates extend through `2026-12-30`:**
   - The Tableau Sample Superstore dataset is an educational/sample retail dataset published by Tableau Public. Tableau periodically shifts the 4-year sample date window forward so the workbook remains contemporary for demonstrations.
   - Relative to the validation date (`2026-12-09`), **277** order-line records (`$48,072.86` in sales) fall between `2026-12-10` and `2026-12-30`. No source dates or records were modified during ETL.
2. **YoY Growth (`+21.44%`) Period Comparison:**
   - Headline YoY growth (`+21.44%`) compares full-year 2026 (`2026-01-01` to `2026-12-30`, `$745,567.53`, 1,723 orders) against full-year 2025 (`2025-01-02` to `2025-12-31`, `$613,933.58`, 1,340 orders).
   - Comparing strictly equivalent YTD windows (`<= Dec 9` in both years) yields `$697,494.67` (2026 YTD) vs `$550,645.02` (2025 YTD), or **+26.67%**.

---

## 3. Verified Financial KPIs (Full Dataset)

| Metric | Verified Value |
| --- | --- |
| **Total Revenue** | `$2,326,534.35` |
| **Total Profit** | `$292,296.81` |
| **Profit Margin** | `12.56%` |
| **Distinct Orders** | `5,111` |
| **Average Order Value (AOV)** | `$455.20` |
| **Units Sold** | `38,654` |
| **Unique Customers** | `804` |
| **Revenue Growth (2026 vs 2025)** | `+21.44%` |
| **Loss-Making Order Lines** | `1,901` (`-$157,038.93`) |

---

## 4. Known Limitations
- Sample/educational dataset (not audited corporate financials); excludes separate COGS, fixed overhead, marketing spend, and taxes.
- Interactive browser screenshot capture could not be automated without Playwright/Selenium/`agent-browser` in the environment.
