"""Streamlit application tests using Streamlit's built-in AppTest harness."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
APP_PATH = PROJECT_ROOT / "app.py"

PAGES = (
    "Executive Overview",
    "Product Analytics",
    "Financial Analytics",
    "Customer & Regional Analytics",
    "Business Insights & Data Explorer",
)


@pytest.fixture()
def app(monkeypatch: pytest.MonkeyPatch, cleaned_csv: Path) -> AppTest:
    monkeypatch.setenv("SFA_CLEANED_DATA", str(cleaned_csv))
    instance = AppTest.from_file(str(APP_PATH), default_timeout=120)
    instance.run()
    return instance


def _metric_value(app: AppTest, label: str) -> str:
    for metric in app.metric:
        if metric.label == label:
            return metric.value
    raise AssertionError(f"Metric '{label}' not rendered. Found: {[m.label for m in app.metric]}")


def test_dashboard_loads_without_exception(app: AppTest) -> None:
    assert not app.exception
    assert not app.error
    assert _metric_value(app, "Total Revenue") == "$5,600"
    assert _metric_value(app, "Total Profit") == "$900"
    assert _metric_value(app, "Total Orders") == "7"
    assert _metric_value(app, "Unique Customers") == "5"


def test_dashboard_has_global_filters(app: AppTest) -> None:
    labels = [widget.label for widget in app.sidebar.multiselect]
    assert "Region" in labels
    assert "Category" in labels
    assert "Customer segment" in labels
    assert len(app.sidebar.date_input) == 1


@pytest.mark.parametrize("page", PAGES)
def test_every_page_renders(app: AppTest, page: str) -> None:
    app.sidebar.radio[0].set_value(page).run()
    assert not app.exception
    assert not app.error


def test_region_filter_updates_kpis(app: AppTest) -> None:
    app.sidebar.multiselect[0].set_value(["West"]).run()
    assert not app.exception
    assert _metric_value(app, "Total Revenue") == "$300"
    assert _metric_value(app, "Total Orders") == "1"


def test_date_filter_updates_kpis(app: AppTest) -> None:
    app.sidebar.date_input[0].set_value((date(2023, 1, 5), date(2023, 3, 31))).run()
    assert not app.exception
    assert _metric_value(app, "Total Revenue") == "$3,800"


def test_empty_filter_selection_is_graceful(app: AppTest) -> None:
    app.sidebar.multiselect[0].set_value(["West"]).run()
    app.sidebar.multiselect[1].set_value(["Technology"]).run()
    assert not app.exception
    assert app.warning, "Expected a warning when no rows match the filters"
    assert "No order lines match" in app.warning[0].value


def test_deselecting_all_values_shows_all_data(app: AppTest) -> None:
    app.sidebar.multiselect[0].set_value([]).run()
    assert not app.exception
    assert _metric_value(app, "Total Revenue") == "$5,600"


def test_data_explorer_exports_filtered_rows(app: AppTest) -> None:
    app.sidebar.radio[0].set_value("Business Insights & Data Explorer").run()
    assert not app.exception
    downloads = app.get("download_button")
    assert downloads, "Expected a CSV download control on the data explorer page"


def test_missing_dataset_shows_instructions(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("SFA_CLEANED_DATA", str(tmp_path / "missing.csv"))
    instance = AppTest.from_file(str(APP_PATH), default_timeout=60)
    instance.run()
    assert not instance.exception
    assert instance.error
    assert "run_pipeline.py" in instance.error[0].value
