"""Data validation, quality report and source-acquisition tests."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest

from src import acquire_data, clean_data, validate_data


def test_quality_report_has_required_fields(quality_report: dict) -> None:
    required = {
        "original_row_count",
        "cleaned_row_count",
        "column_count",
        "missing_value_counts",
        "duplicate_counts",
        "invalid_records",
        "rejected_records",
        "date_range",
        "validation_decisions",
        "source_information",
    }
    assert required.issubset(quality_report.keys())


def test_quality_report_row_counts_reconcile(quality_report: dict) -> None:
    reconciliation = quality_report["row_count_reconciliation"]
    assert reconciliation["reconciles"] is True
    assert reconciliation["difference"] == 0
    assert reconciliation["original_row_count"] == 15
    assert reconciliation["cleaned_row_count"] == 8


def test_quality_report_date_range(quality_report: dict) -> None:
    assert quality_report["date_range"]["min"] == "2023-01-05"
    assert quality_report["date_range"]["max"] == "2023-12-01"


def test_quality_report_missing_counts(quality_report: dict) -> None:
    after = quality_report["missing_value_counts"]["after_cleaning"]
    assert after["discount"] == 1
    assert after["ship_date"] == 1
    assert after["profit"] == 0


def test_validation_checks_pass_on_clean_fixture(quality_report: dict) -> None:
    assert quality_report["validation_summary"]["failed"] == 0
    statuses = {check["check"]: check["status"] for check in quality_report["validation_checks"]}
    assert statuses["required_columns_present"] == "pass"
    assert statuses["quantity_positive"] == "pass"
    # Zero-revenue lines are legitimate but flagged as a warning, never a failure.
    assert statuses["sales_non_negative"] in {"pass", "warn"}
    assert statuses["discount_within_bounds"] in {"pass", "warn"}


def test_validation_detects_negative_shipping_dates() -> None:
    frame = pd.DataFrame(
        {
            "order_id": ["O-1"],
            "order_date": [pd.Timestamp("2023-02-01")],
            "ship_date": [pd.Timestamp("2023-01-01")],
            "sales": [100.0],
            "quantity": [1],
            "discount": [0.0],
            "profit": [10.0],
        }
    )
    checks = {check["check"]: check for check in validate_data.validate_dataframe(frame)}
    assert checks["ship_date_not_before_order_date"]["status"] == "fail"


def test_validation_detects_invalid_discount() -> None:
    frame = pd.DataFrame(
        {
            "order_id": ["O-1"],
            "order_date": [pd.Timestamp("2023-02-01")],
            "sales": [100.0],
            "quantity": [1],
            "discount": [1.5],
            "profit": [10.0],
        }
    )
    checks = {check["check"]: check for check in validate_data.validate_dataframe(frame)}
    assert checks["discount_within_bounds"]["status"] == "fail"


def test_quality_report_written_and_readable(quality_report: dict, tmp_path: Path) -> None:
    target = tmp_path / "quality.json"
    validate_data.write_quality_report(quality_report, target)
    loaded = validate_data.load_quality_report(target)
    assert loaded["cleaned_row_count"] == 8
    assert loaded["row_count_reconciliation"]["reconciles"] is True


def test_acquire_rejects_html_payload(tmp_path: Path) -> None:
    fake = tmp_path / "error.csv"
    fake.write_text("<!DOCTYPE html><html><body>403 Forbidden</body></html>", encoding="utf-8")
    with pytest.raises(acquire_data.DatasetUnavailableError, match="HTML"):
        acquire_data.validate_source_file(fake)


def test_acquire_rejects_empty_and_unsupported_files(tmp_path: Path) -> None:
    empty = tmp_path / "empty.csv"
    empty.write_text("", encoding="utf-8")
    with pytest.raises(acquire_data.DatasetUnavailableError, match="empty"):
        acquire_data.validate_source_file(empty)

    unsupported = tmp_path / "data.pdf"
    unsupported.write_text("not a dataset", encoding="utf-8")
    with pytest.raises(acquire_data.DatasetUnavailableError, match="Unsupported"):
        acquire_data.validate_source_file(unsupported)


def test_acquire_rejects_missing_required_columns(raw_frame: pd.DataFrame, tmp_path: Path) -> None:
    frame = raw_frame.drop(columns=["Sales", "Profit"])
    target = tmp_path / "no_financials.csv"
    frame.to_csv(target, index=False)
    with pytest.raises(acquire_data.DatasetUnavailableError, match="required sales columns"):
        acquire_data.load_source_frame(target)


def test_acquire_loads_explicit_csv(raw_frame: pd.DataFrame, tmp_path: Path) -> None:
    target = tmp_path / "superstore_like.csv"
    raw_frame.to_csv(target, index=False)
    acquired = acquire_data.acquire_dataset(target, download=False)
    assert acquired.source_type == "user_input"
    assert len(acquired.frame) == 15
    assert acquired.metadata["raw_column_count"] == 21
    assert acquired.metadata["dataset_name"] == "Tableau Sample Superstore"


def test_acquire_without_source_and_without_download_raises(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(acquire_data.config, "LOCAL_SOURCE_CANDIDATES", ())
    with pytest.raises(acquire_data.DatasetUnavailableError, match="No local dataset"):
        acquire_data.acquire_dataset(download=False)
