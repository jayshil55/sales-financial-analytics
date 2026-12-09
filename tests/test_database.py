"""SQLite schema, loading, query execution and SQL/Python reconciliation tests."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest

from src import analytics, config, database


@pytest.fixture()
def loaded_db(db_path: Path, cleaned: pd.DataFrame) -> Path:
    database.build_database(cleaned, db_path)
    return db_path


def test_database_build_creates_table_and_indexes(loaded_db: Path) -> None:
    connection = database.connect(loaded_db)
    try:
        assert database.fetch_scalar(connection, "SELECT COUNT(*) FROM sales") == 8
        indexes = {
            row["name"]
            for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type='index' AND tbl_name='sales'"
            )
        }
        for index in (
            "idx_sales_order_id",
            "idx_sales_order_date",
            "idx_sales_customer_id",
            "idx_sales_region",
            "idx_sales_category",
        ):
            assert index in indexes
        integrity = connection.execute("PRAGMA integrity_check").fetchone()[0]
        assert integrity == "ok"
    finally:
        connection.close()


def test_database_build_metadata(loaded_db: Path, cleaned: pd.DataFrame) -> None:
    info = database.build_database(cleaned, loaded_db)
    assert info["inserted_rows"] == 8
    assert info["table_rows"] == 8
    assert info["distinct_orders"] == 7
    assert info["integrity_check"] == "ok"


def test_database_rebuild_does_not_duplicate(db_path: Path, cleaned: pd.DataFrame) -> None:
    database.build_database(cleaned, db_path)
    database.build_database(cleaned, db_path)
    connection = database.connect(db_path)
    try:
        assert database.fetch_scalar(connection, "SELECT COUNT(*) FROM sales") == 8
        assert database.fetch_scalar(connection, "SELECT COUNT(DISTINCT order_id) FROM sales") == 7
    finally:
        connection.close()


def test_business_queries_are_parsed() -> None:
    queries = database.load_business_queries(config.BUSINESS_QUERIES_FILE)
    assert len(queries) >= 17
    names = [query.name for query in queries]
    for expected in (
        "total_revenue",
        "total_profit",
        "overall_profit_margin",
        "distinct_orders",
        "average_order_value",
        "monthly_revenue",
        "monthly_profit",
        "yearly_revenue_growth",
        "regional_performance",
        "category_performance",
        "sub_category_performance",
        "top_profitable_products",
        "largest_loss_making_products",
        "discount_band_profitability",
        "customer_segment_performance",
        "top_customers_by_revenue",
        "cumulative_revenue",
    ):
        assert expected in names
    assert all(";" not in query.sql for query in queries)


def test_all_business_queries_execute(loaded_db: Path) -> None:
    results = database.execute_business_queries(loaded_db)
    assert len(results) >= 17
    failures = {name: result.error for name, result in results.items() if result.error}
    assert failures == {}
    assert results["total_revenue"].rows[0]["total_revenue"] == pytest.approx(5600.0)
    assert results["distinct_orders"].rows[0]["total_orders"] == 7
    assert results["monthly_revenue"].row_count == 7
    assert results["regional_performance"].row_count == 3
    assert results["largest_loss_making_products"].rows[0]["product_name"] == "Table A"


def test_sql_and_pandas_kpis_reconcile(loaded_db: Path, cleaned: pd.DataFrame) -> None:
    results = database.execute_business_queries(loaded_db)
    kpis = analytics.compute_kpis(cleaned)
    reconciliation = analytics.reconcile_kpis(kpis, results)
    assert reconciliation["passed"] is True, reconciliation["comparisons"]
    assert reconciliation["failed_metrics"] == []


def test_parameterized_query_filters_region(loaded_db: Path) -> None:
    connection = database.connect(loaded_db)
    try:
        total = database.fetch_scalar(
            connection, "SELECT SUM(sales) FROM sales WHERE region = ?", ("Central",)
        )
        assert float(total) == pytest.approx(2500.0)
        frame = database.fetch_dataframe(
            connection, "SELECT order_id, sales FROM sales WHERE region = ? ORDER BY order_id", ("Central",)
        )
        assert len(frame) == 4
        assert frame["sales"].sum() == pytest.approx(2500.0)
    finally:
        connection.close()


def test_query_results_written_to_json(loaded_db: Path, tmp_path: Path) -> None:
    results = database.execute_business_queries(loaded_db)
    target = database.write_query_results(results, tmp_path / "sql.json")
    assert target.exists()
    import json

    payload = json.loads(target.read_text(encoding="utf-8"))
    assert payload["query_count"] == len(results)
    assert payload["failed_queries"] == []
    assert "total_revenue" in payload["queries"]
