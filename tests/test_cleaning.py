"""Cleaning, type parsing and feature engineering tests."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from src import clean_data


def test_column_names_normalized_to_snake_case(raw_frame: pd.DataFrame) -> None:
    normalized = clean_data.normalize_columns(raw_frame)
    for column in (
        "row_id",
        "order_id",
        "order_date",
        "ship_date",
        "ship_mode",
        "customer_id",
        "segment",
        "country",
        "state",
        "sub_category",
        "product_name",
        "sales",
        "profit",
    ):
        assert column in normalized.columns
    assert "Country/Region" not in normalized.columns
    assert "State/Province" not in normalized.columns


def test_colliding_column_names_raise() -> None:
    frame = pd.DataFrame({"Sub-Category": ["A"], "Sub Category": ["B"], "Sales": [1.0]})
    with pytest.raises(ValueError, match="collides"):
        clean_data.normalize_columns(frame)


def test_us_month_first_dates_parsed() -> None:
    series = pd.Series(["11/8/2023", "01/05/2023", None, ""])
    parsed = clean_data.parse_date_series(series)
    assert parsed.iloc[0] == pd.Timestamp("2023-11-08")
    assert parsed.iloc[1] == pd.Timestamp("2023-01-05")
    assert parsed.iloc[2] is pd.NaT
    assert parsed.iloc[3] is pd.NaT


def test_invalid_date_becomes_null() -> None:
    parsed = clean_data.parse_date_series(pd.Series(["not-a-date", "2023-02-01"]))
    assert pd.isna(parsed.iloc[0])
    assert parsed.iloc[1] == pd.Timestamp("2023-02-01")


def test_accounting_strings_converted_to_numeric() -> None:
    series = pd.Series(["$1,234.50", "(90.00)", "0.25", "", None])
    converted = clean_data.to_numeric_series(series)
    assert converted.iloc[0] == pytest.approx(1234.50)
    assert converted.iloc[1] == pytest.approx(-90.0)
    assert converted.iloc[2] == pytest.approx(0.25)
    assert np.isnan(converted.iloc[3])
    assert np.isnan(converted.iloc[4])


def test_exact_duplicate_rows_removed(cleaning: clean_data.CleaningResult) -> None:
    assert cleaning.metrics["duplicate_rows_removed"] == 1
    duplicates = cleaning.data.duplicated().sum()
    assert int(duplicates) == 0


def test_row_id_duplicates_removed(cleaning: clean_data.CleaningResult) -> None:
    assert cleaning.metrics["row_id_uniqueness"]["duplicates_found"] == 1
    assert cleaning.metrics["row_id_uniqueness"]["rows_removed"] == 1
    assert cleaning.data["row_id"].duplicated().sum() == 0


def test_repeated_order_ids_preserved(cleaning: clean_data.CleaningResult) -> None:
    orders = cleaning.data["order_id"]
    assert (orders == "O-1").sum() == 2
    assert orders.nunique() == 7
    assert len(cleaning.data) == 8


def test_cleaned_totals_are_hand_verifiable(cleaning: clean_data.CleaningResult) -> None:
    frame = cleaning.data
    assert frame["sales"].sum() == pytest.approx(5600.0)
    assert frame["profit"].sum() == pytest.approx(900.0)
    assert frame["quantity"].sum() == 16


def test_negative_profit_preserved(cleaning: clean_data.CleaningResult) -> None:
    losses = cleaning.data.loc[cleaning.data["profit"] < 0]
    assert len(losses) == 1
    assert losses["profit"].sum() == pytest.approx(-50.0)
    assert cleaning.metrics["negative_profit_rows"] == 1


def test_derived_columns_created_correctly(cleaning: clean_data.CleaningResult) -> None:
    frame = cleaning.data
    for column in ("order_year", "order_month", "year_month", "order_quarter", "shipping_days",
                   "profit_margin", "loss_flag", "discount_band"):
        assert column in frame.columns

    first = frame.loc[frame["order_id"] == "O-1"].iloc[0]
    assert int(first["order_year"]) == 2023
    assert int(first["order_month"]) == 1
    assert first["year_month"] == "2023-01"
    assert first["order_quarter"] == "Q1"
    assert int(first["shipping_days"]) == 3
    assert first["profit_margin"] == pytest.approx(20.0)
    assert int(first["loss_flag"]) == 0

    assert frame.loc[frame["product_name"] == "Table A", "loss_flag"].iloc[0] == 1


def test_zero_revenue_margin_is_undefined_not_zero() -> None:
    frame = pd.DataFrame(
        {
            "order_id": ["O-1"],
            "order_date": [pd.Timestamp("2023-01-01")],
            "sales": [0.0],
            "profit": [0.0],
            "quantity": [1],
            "discount": [0.0],
        }
    )
    frame["ship_date"] = frame["order_date"]
    result = clean_data.add_derived_columns(frame)
    assert pd.isna(result["profit_margin"].iloc[0])


def test_discount_band_boundaries() -> None:
    series = pd.Series([0.0, 0.05, 0.2, 0.4, 0.6, 0.8, np.nan])
    bands = clean_data.assign_discount_band(series)
    assert list(bands) == [
        "0% (No Discount)",
        "1-20%",
        "1-20%",
        "21-40%",
        "41-60%",
        "61%+",
        "Unknown",
    ]


def test_invalid_discount_flagged_not_dropped(cleaning: clean_data.CleaningResult) -> None:
    invalid = cleaning.metrics["invalid_records"]["invalid_discount_rows_flagged"]
    assert invalid == 1
    # The transaction is retained, only the discount rate becomes unknown.
    row = cleaning.data.loc[cleaning.data["order_id"] == "O-5"]
    assert len(row) == 1
    assert pd.isna(row["discount"].iloc[0])
    assert row["discount_band"].iloc[0] == "Unknown"


def test_invalid_shipping_interval_kept_but_undefined(cleaning: clean_data.CleaningResult) -> None:
    assert cleaning.metrics["invalid_records"]["invalid_ship_date_rows_flagged"] == 1
    row = cleaning.data.loc[cleaning.data["order_id"] == "O-6"]
    assert len(row) == 1
    assert pd.isna(row["shipping_days"].iloc[0])
    assert row["sales"].iloc[0] == pytest.approx(400.0)


def test_cleaning_metrics_reconcile_rows(cleaning: clean_data.CleaningResult) -> None:
    metrics = cleaning.metrics
    assert metrics["original_row_count"] == 15
    assert metrics["cleaned_row_count"] == 8
    assert metrics["rejected_row_count"] == 5
    assert metrics["duplicate_rows_removed"] == 1
    accounted = (
        metrics["cleaned_row_count"]
        + metrics["rejected_row_count"]
        + metrics["duplicate_rows_removed"]
        + metrics["row_id_uniqueness"]["rows_removed"]
    )
    assert accounted == metrics["original_row_count"]


def test_rejected_rows_record_reasons(cleaning: clean_data.CleaningResult) -> None:
    reasons = cleaning.metrics["rejected_reason_counts"]
    assert reasons["non_positive_quantity"] == 1
    assert reasons["negative_sales"] == 1
    assert reasons["missing_profit"] == 1
    assert reasons["missing_or_invalid_order_date"] == 1
    assert reasons["fractional_quantity"] == 1
    assert len(cleaning.metrics["rejected_rows"]) == 5


def test_cleaned_csv_roundtrip(cleaned: pd.DataFrame, tmp_path) -> None:
    target = tmp_path / "cleaned.csv"
    clean_data.export_cleaned_data(cleaned, target)
    reloaded = clean_data.load_cleaned_data(target)
    assert len(reloaded) == len(cleaned)
    assert pd.api.types.is_datetime64_any_dtype(reloaded["order_date"])
    assert reloaded["sales"].sum() == pytest.approx(5600.0)
    assert reloaded["profit"].sum() == pytest.approx(900.0)
