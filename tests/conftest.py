"""Shared deterministic fixtures for the automated test suite.

The fixture dataset is deliberately small and hand-computed so that every
expected financial value in the tests can be verified by hand. It is synthetic
and exists only for testing; the pipeline itself always uses the real dataset.

Fixture accounting (15 source rows):

Cleaned (8 rows): indexes 0, 1, 2, 3, 4, 6, 7, 13
  revenue      1000 + 500 + 2000 + 300 + 0 + 800 + 400 + 600 = 5600
  profit        200 -  50 +  400 +  90 + 0 + 120 +  80 +  60 =  900
  quantity        2 +   1 +    4 +   3 + 1 +   2 +   1 +   2 =   16
  distinct orders: O-1, O-2, O-3, O-4, O-5, O-6, O-12 = 7
  customers: C-1, C-2, C-3, C-4, C-8 = 5
  AOV = 5600 / 7 = 800; margin = 900 / 5600 * 100 = 16.0714...%
Removed before validation:
  index 5  exact duplicate of index 0
  index 14 duplicate row_id (first occurrence kept)
Rejected (5 rows): 8 (quantity 0), 9 (negative sales), 10 (missing profit),
  11 (invalid order date), 12 (fractional quantity)
"""

from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

import pandas as pd
import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src import clean_data  # noqa: E402

SOURCE_COLUMNS = [
    "Row ID",
    "Order ID",
    "Order Date",
    "Ship Date",
    "Ship Mode",
    "Customer ID",
    "Customer Name",
    "Segment",
    "Country/Region",
    "City",
    "State/Province",
    "Postal Code",
    "Region",
    "Product ID",
    "Category",
    "Sub-Category",
    "Product Name",
    "Sales",
    "Quantity",
    "Discount",
    "Profit",
]


def _row(
    row_id: int,
    order_id: str,
    order_date: str,
    ship_date: str,
    customer_id: str,
    customer_name: str,
    segment: str,
    city: str,
    state: str,
    region: str,
    product_id: str,
    category: str,
    sub_category: str,
    product_name: str,
    sales: float,
    quantity: float,
    discount: float,
    profit: float | None,
) -> list[object]:
    return [
        row_id,
        order_id,
        order_date,
        ship_date,
        "Standard Class",
        customer_id,
        customer_name,
        segment,
        "United States",
        city,
        state,
        "00000",
        region,
        product_id,
        category,
        sub_category,
        product_name,
        sales,
        quantity,
        discount,
        profit,
    ]


def build_raw_frame() -> pd.DataFrame:
    """Return the hand-computed 15-row fixture in source column format."""
    rows = [
        _row(1, "O-1", "01/05/2023", "01/08/2023", "C-1", "Alice", "Consumer", "Austin", "Texas",
             "Central", "P-1", "Furniture", "Chairs", "Chair A", 1000.0, 2, 0.0, 200.0),
        _row(2, "O-1", "01/05/2023", "01/08/2023", "C-1", "Alice", "Consumer", "Austin", "Texas",
             "Central", "P-2", "Furniture", "Tables", "Table A", 500.0, 1, 0.1, -50.0),
        _row(3, "O-2", "02/10/2023", "02/15/2023", "C-2", "Bob", "Corporate", "Boston", "Massachusetts",
             "East", "P-3", "Technology", "Phones", "Phone A", 2000.0, 4, 0.2, 400.0),
        _row(4, "O-3", "03/15/2023", "03/20/2023", "C-3", "Carol", "Home Office", "Denver", "Colorado",
             "West", "P-4", "Office Supplies", "Binders", "Binder A", 300.0, 3, 0.0, 90.0),
        _row(5, "O-4", "11/8/2023", "11/12/2023", "C-2", "Bob", "Corporate", "Boston", "Massachusetts",
             "East", "P-5", "Technology", "Accessories", "Cable A", 0.0, 1, 0.0, 0.0),
        # exact duplicate of the first row
        _row(1, "O-1", "01/05/2023", "01/08/2023", "C-1", "Alice", "Consumer", "Austin", "Texas",
             "Central", "P-1", "Furniture", "Chairs", "Chair A", 1000.0, 2, 0.0, 200.0),
        # invalid discount (> 1) - kept, discount flagged
        _row(7, "O-5", "12/01/2023", "12/05/2023", "C-4", "Dan", "Consumer", "Toronto", "Ontario",
             "East", "P-6", "Furniture", "Bookcases", "Shelf A", 800.0, 2, 1.5, 120.0),
        # ships before it is ordered - kept, shipping interval undefined
        _row(8, "O-6", "05/01/2023", "04/28/2023", "C-1", "Alice", "Consumer", "Austin", "Texas",
             "Central", "P-7", "Furniture", "Chairs", "Chair B", 400.0, 1, 0.0, 80.0),
        # zero quantity -> rejected
        _row(9, "O-7", "06/01/2023", "06/03/2023", "C-5", "Eve", "Consumer", "Miami", "Florida",
             "South", "P-8", "Office Supplies", "Paper", "Paper A", 200.0, 0, 0.0, 20.0),
        # negative sales -> rejected
        _row(10, "O-8", "07/01/2023", "07/03/2023", "C-6", "Frank", "Corporate", "Seattle", "Washington",
             "West", "P-9", "Technology", "Phones", "Phone B", -100.0, 1, 0.0, -10.0),
        # missing profit -> rejected
        _row(11, "O-9", "08/01/2023", "08/03/2023", "C-7", "Gina", "Consumer", "Phoenix", "Arizona",
             "West", "P-10", "Office Supplies", "Labels", "Label A", 150.0, 1, 0.0, None),
        # invalid order date -> rejected
        _row(12, "O-10", "not-a-date", "09/03/2023", "C-1", "Alice", "Consumer", "Austin", "Texas",
             "Central", "P-11", "Office Supplies", "Labels", "Label B", 250.0, 1, 0.0, 50.0),
        # fractional quantity -> rejected
        _row(13, "O-11", "10/01/2023", "10/03/2023", "C-2", "Bob", "Corporate", "Boston", "Massachusetts",
             "East", "P-12", "Technology", "Phones", "Phone C", 1200.0, 1.5, 0.0, 300.0),
        _row(14, "O-12", "10/15/2023", "10/18/2023", "C-8", "Hana", "Home Office", "Chicago", "Illinois",
             "Central", "P-13", "Office Supplies", "Paper", "Paper B", 600.0, 2, 0.4, 60.0),
        # duplicate row_id -> removed (first occurrence kept)
        _row(14, "O-13", "10/20/2023", "10/23/2023", "C-8", "Hana", "Home Office", "Chicago", "Illinois",
             "Central", "P-14", "Office Supplies", "Paper", "Paper C", 150.0, 1, 0.6, -30.0),
    ]
    return pd.DataFrame(rows, columns=SOURCE_COLUMNS)


@pytest.fixture(scope="session")
def raw_frame() -> pd.DataFrame:
    return build_raw_frame()


@pytest.fixture()
def raw_frame_copy(raw_frame: pd.DataFrame) -> pd.DataFrame:
    return raw_frame.copy(deep=True)


@pytest.fixture(scope="session")
def cleaning(raw_frame: pd.DataFrame) -> clean_data.CleaningResult:
    return clean_data.clean_dataframe(raw_frame.copy(deep=True))


@pytest.fixture(scope="session")
def cleaned(cleaning: clean_data.CleaningResult) -> pd.DataFrame:
    return cleaning.data


@pytest.fixture()
def cleaned_copy(cleaned: pd.DataFrame) -> pd.DataFrame:
    return cleaned.copy(deep=True)


@pytest.fixture()
def db_path(tmp_path: Path) -> Path:
    return tmp_path / "sales_test.db"


@pytest.fixture(scope="session")
def cleaned_csv(tmp_path_factory: pytest.TempPathFactory, cleaned: pd.DataFrame) -> Path:
    target = tmp_path_factory.mktemp("dashboard") / "cleaned_sales.csv"
    clean_data.export_cleaned_data(cleaned, target)
    return target


@pytest.fixture()
def quality_report(cleaning: clean_data.CleaningResult) -> dict:
    from src import validate_data

    return validate_data.build_quality_report(
        cleaning.metrics,
        {"dataset_name": "Synthetic test fixture", "source_type": "test fixture"},
        cleaning.data,
    )


@pytest.fixture()
def kpis(cleaned: pd.DataFrame) -> dict:
    from src import analytics

    return analytics.compute_kpis(cleaned)


@pytest.fixture(scope="session")
def date_range() -> tuple[date, date]:
    return date(2023, 1, 1), date(2023, 12, 31)
