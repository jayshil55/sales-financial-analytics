"""Central project configuration.

Every path in this project is resolved relative to the project root so that
modules work no matter which directory the user runs them from.
"""

from __future__ import annotations

import os
from pathlib import Path

PROJECT_ROOT: Path = Path(__file__).resolve().parent.parent

DATA_DIR: Path = PROJECT_ROOT / "data"
RAW_DIR: Path = DATA_DIR / "raw"
PROCESSED_DIR: Path = DATA_DIR / "processed"

DATABASE_DIR: Path = PROJECT_ROOT / "database"
SQL_DIR: Path = PROJECT_ROOT / "sql"
REPORTS_DIR: Path = PROJECT_ROOT / "reports"
FIGURES_DIR: Path = REPORTS_DIR / "figures"
NOTEBOOKS_DIR: Path = PROJECT_ROOT / "notebooks"
TESTS_DIR: Path = PROJECT_ROOT / "tests"

RAW_DATA_FILE: Path = RAW_DIR / "sample_superstore.xls"
CLEANED_DATA_FILE: Path = PROCESSED_DIR / "cleaned_sales.csv"
DATABASE_FILE: Path = DATABASE_DIR / "sales.db"
SCHEMA_FILE: Path = SQL_DIR / "schema.sql"
BUSINESS_QUERIES_FILE: Path = SQL_DIR / "business_queries.sql"
QUALITY_REPORT_FILE: Path = REPORTS_DIR / "data_quality_report.json"
SQL_RESULTS_FILE: Path = REPORTS_DIR / "sql_query_results.json"
KPI_SUMMARY_FILE: Path = REPORTS_DIR / "kpi_summary.json"
EXCEL_REPORT_FILE: Path = REPORTS_DIR / "financial_report.xlsx"
BUSINESS_INSIGHTS_FILE: Path = REPORTS_DIR / "business_insights.md"
ACQUISITION_METADATA_FILE: Path = RAW_DIR / "acquisition_metadata.json"

#: Authoritative public source for the Tableau Sample Superstore workbook.
DATASET_URL: str = "https://public.tableau.com/app/sample-data/sample_-_superstore.xls"
DATASET_NAME: str = "Tableau Sample Superstore"
DATASET_SHEET: str = "Orders"
CURRENCY: str = "USD"
CURRENCY_SYMBOL: str = "$"

#: Candidate files already present in data/raw/ that should be reused.
LOCAL_SOURCE_CANDIDATES: tuple[Path, ...] = (
    RAW_DATA_FILE,
    RAW_DIR / "superstore.csv",
    RAW_DIR / "superstore.xls",
    RAW_DIR / "superstore.xlsx",
    RAW_DIR / "Sample - Superstore.csv",
    RAW_DIR / "Sample - Superstore.xls",
    RAW_DIR / "Sample - Superstore.xlsx",
)

REQUIRED_COLUMNS: tuple[str, ...] = (
    "order_id",
    "order_date",
    "ship_date",
    "customer_id",
    "segment",
    "country",
    "state",
    "city",
    "region",
    "product_id",
    "category",
    "sub_category",
    "product_name",
    "sales",
    "quantity",
    "discount",
    "profit",
)

#: Columns that must be present for the dataset to be usable at all.
ESSENTIAL_COLUMNS: tuple[str, ...] = (
    "order_id",
    "order_date",
    "customer_id",
    "sales",
    "profit",
)

NUMERIC_COLUMNS: tuple[str, ...] = ("sales", "quantity", "discount", "profit")
DATE_COLUMNS: tuple[str, ...] = ("order_date", "ship_date")
INTEGER_COLUMNS: tuple[str, ...] = ("quantity", "shipping_days", "order_year", "order_month")

#: Columns produced by the cleaning stage.
DERIVED_COLUMNS: tuple[str, ...] = (
    "order_year",
    "order_month",
    "year_month",
    "order_quarter",
    "shipping_days",
    "profit_margin",
    "loss_flag",
    "discount_band",
)

DISCOUNT_BANDS: tuple[str, ...] = (
    "0% (No Discount)",
    "1-20%",
    "21-40%",
    "41-60%",
    "61%+",
    "Unknown",
)

#: Absolute tolerance used when reconciling Python and SQL KPIs.
RECONCILIATION_TOLERANCE: float = 1e-6


def ensure_directories() -> None:
    """Create every directory the project writes to."""
    for directory in (
        DATA_DIR,
        RAW_DIR,
        PROCESSED_DIR,
        DATABASE_DIR,
        REPORTS_DIR,
        FIGURES_DIR,
        SQL_DIR,
        NOTEBOOKS_DIR,
    ):
        directory.mkdir(parents=True, exist_ok=True)


def get_cleaned_data_path() -> Path:
    """Resolved path of the cleaned dataset.

    ``SFA_CLEANED_DATA`` overrides the default so tests and demos can point the
    dashboard at a fixture without touching project data.
    """
    override = os.environ.get("SFA_CLEANED_DATA")
    return Path(override).expanduser().resolve() if override else CLEANED_DATA_FILE


def get_database_path() -> Path:
    """Resolved path of the SQLite database (``SFA_DATABASE`` override)."""
    override = os.environ.get("SFA_DATABASE")
    return Path(override).expanduser().resolve() if override else DATABASE_FILE


def get_reports_dir() -> Path:
    """Resolved reports directory (``SFA_REPORTS_DIR`` override)."""
    override = os.environ.get("SFA_REPORTS_DIR")
    return Path(override).expanduser().resolve() if override else REPORTS_DIR
