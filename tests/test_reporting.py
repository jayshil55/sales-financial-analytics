"""Excel workbook and business insight report tests."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import pytest

from src import analytics, database, reporting

EXPECTED_SHEETS = [
    "Executive Summary",
    "Monthly Performance",
    "Regional Performance",
    "Category Performance",
    "Product Profitability",
    "Discount Analysis",
    "Data Quality",
    "Cleaned Sales",
]


@pytest.fixture()
def workbook(
    tmp_path: Path,
    cleaned: pd.DataFrame,
    kpis: dict,
    quality_report: dict,
    db_path: Path,
) -> Path:
    database.build_database(cleaned, db_path)
    results = database.execute_business_queries(db_path)
    reconciliation = analytics.reconcile_kpis(kpis, results)
    target = tmp_path / "financial_report.xlsx"
    reporting.generate_excel_report(
        cleaned,
        kpis,
        quality_report,
        {"dataset_name": "Synthetic test fixture", "source_type": "test fixture", "source_path": "fixture.csv"},
        reconciliation=reconciliation,
        path=target,
    )
    return target


def test_workbook_sheets_present(workbook: Path) -> None:
    verification = reporting.verify_workbook(workbook)
    assert verification["reopen_ok"] is True
    assert verification["sheets"] == EXPECTED_SHEETS
    assert verification["sheet_count"] == 8
    assert verification["cleaned_sales_rows"] == 8


def test_workbook_contains_native_charts(workbook: Path) -> None:
    verification = reporting.verify_workbook(workbook)
    assert verification["chart_count"] >= 5
    assert verification["charts_by_sheet"]["Monthly Performance"] >= 1
    assert verification["charts_by_sheet"]["Discount Analysis"] >= 1


def test_workbook_headline_values_match_python(workbook: Path, kpis: dict) -> None:
    values = reporting.verify_workbook(workbook)["executive_values"]
    assert values["total_revenue"] == pytest.approx(kpis["total_revenue"], abs=0.01)
    assert values["total_profit"] == pytest.approx(kpis["total_profit"], abs=0.01)
    assert values["total_orders"] == pytest.approx(kpis["total_orders"])
    assert values["average_order_value"] == pytest.approx(kpis["average_order_value"], abs=0.01)
    assert values["profit_margin_fraction"] == pytest.approx(kpis["profit_margin_pct"] / 100.0, abs=1e-9)


def test_workbook_percentage_cells_are_fractions(workbook: Path, kpis: dict) -> None:
    from openpyxl import load_workbook

    workbook_obj = load_workbook(workbook, data_only=True)
    try:
        worksheet = workbook_obj["Executive Summary"]
        margin_cell = None
        for row in worksheet.iter_rows(min_row=1, max_col=2):
            if row[0].value == "Profit Margin %":
                margin_cell = row[1]
                break
        assert margin_cell is not None
        assert margin_cell.value == pytest.approx(kpis["profit_margin_pct"] / 100.0)
        assert margin_cell.number_format == "0.00%"
    finally:
        workbook_obj.close()


def test_workbook_negative_profit_conditional_formatting(workbook: Path) -> None:
    from openpyxl import load_workbook

    workbook_obj = load_workbook(workbook)
    try:
        worksheet = workbook_obj["Cleaned Sales"]
        assert len(worksheet.conditional_formatting) >= 1
        assert worksheet.freeze_panes is not None
        assert worksheet.auto_filter.ref is not None
    finally:
        workbook_obj.close()


def test_compute_insights_returns_evidence(cleaned: pd.DataFrame) -> None:
    insights = reporting.compute_insights(cleaned)
    assert len(insights) >= 5
    for insight in insights:
        assert insight.title
        assert insight.observation
        assert insight.evidence
        assert insight.implication
        assert insight.action
        assert insight.limitation
        assert any(character.isdigit() for character in " ".join(insight.evidence))


def test_business_insights_markdown_written(cleaned: pd.DataFrame, kpis: dict, quality_report: dict, tmp_path: Path) -> None:
    target = reporting.write_business_insights(
        cleaned,
        kpis,
        {"dataset_name": "Synthetic test fixture"},
        quality=quality_report,
        path=tmp_path / "insights.md",
    )
    text = target.read_text(encoding="utf-8")
    assert text.count("### ") >= 5
    for heading in ("Observation", "Supporting evidence", "Business implication", "Recommended action", "Limitation"):
        assert heading in text
    assert "Dataset limitations" in text


def test_kpi_summary_json_matches_kpis(cleaned: pd.DataFrame, kpis: dict, quality_report: dict, tmp_path: Path) -> None:
    summary = analytics.build_kpi_summary(
        cleaned,
        source_information={"dataset_name": "Synthetic test fixture"},
        quality_report=quality_report,
        reconciliation={"passed": True},
    )
    target = reporting.write_json(summary, tmp_path / "kpi_summary.json")
    payload = json.loads(target.read_text(encoding="utf-8"))
    headline = payload["headline_kpis"]
    assert headline["total_revenue"] == pytest.approx(kpis["total_revenue"])
    assert headline["total_profit"] == pytest.approx(kpis["total_profit"])
    assert headline["profit_margin_pct"] == pytest.approx(kpis["profit_margin_pct"])
    assert headline["total_orders"] == kpis["total_orders"]
    assert payload["dataset"]["order_lines"] == 8
    assert len(payload["monthly_performance"]) == 7
    assert payload["reconciliation"]["passed"] is True
