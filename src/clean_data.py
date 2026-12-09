"""Cleaning and feature engineering for the retail order-line dataset.

The cleaning stage is deliberately conservative:

* exact duplicates are removed once, and counted;
* repeated order IDs are legitimate order lines and are preserved;
* negative profit is a real business signal and is preserved;
* rows are only rejected when the record cannot support a financial fact
  (missing/invalid identifier, date, revenue, cost or quantity);
* every rejection and every imputation is recorded in the quality metrics.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from src import config

#: Normalised name -> canonical name for columns whose source spelling varies.
COLUMN_ALIASES: dict[str, str] = {
    "row_id": "row_id",
    "rowid": "row_id",
    "id": "row_id",
    "order_id": "order_id",
    "orderid": "order_id",
    "order_date": "order_date",
    "ship_date": "ship_date",
    "ship_mode": "ship_mode",
    "customer_id": "customer_id",
    "customer_name": "customer_name",
    "segment": "segment",
    "country_region": "country",
    "country": "country",
    "city": "city",
    "state_province": "state",
    "state": "state",
    "province": "state",
    "postal_code": "postal_code",
    "postcode": "postal_code",
    "zip_code": "postal_code",
    "region": "region",
    "product_id": "product_id",
    "category": "category",
    "sub_category": "sub_category",
    "subcategory": "sub_category",
    "product_name": "product_name",
    "sales": "sales",
    "quantity": "quantity",
    "discount": "discount",
    "profit": "profit",
}

CATEGORICAL_FILL_COLUMNS: tuple[str, ...] = (
    "segment",
    "region",
    "state",
    "city",
    "country",
    "category",
    "sub_category",
    "product_name",
    "ship_mode",
    "customer_name",
)

#: Column order used for the cleaned dataset (unknown extra columns are appended).
CANONICAL_COLUMNS: tuple[str, ...] = (
    "row_id",
    "order_id",
    "order_date",
    "ship_date",
    "ship_mode",
    "customer_id",
    "customer_name",
    "segment",
    "country",
    "city",
    "state",
    "postal_code",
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

DISCOUNT_BANDS: tuple[str, ...] = config.DISCOUNT_BANDS
DISCOUNT_BAND_LABELS: tuple[str, ...] = DISCOUNT_BANDS[:-1]
DISCOUNT_BAND_BINS: list[float] = [-np.inf, 0.0, 0.2, 0.4, 0.6, np.inf]


@dataclass
class CleaningResult:
    """Cleaned order lines plus the audit trail produced while cleaning them."""

    data: pd.DataFrame
    metrics: dict[str, Any] = field(default_factory=dict)


def _snake_case(name: Any) -> str:
    return re.sub(r"[^a-z0-9]+", "_", str(name).strip().lower()).strip("_")


def normalize_column_name(name: Any) -> str:
    """Convert a source column label to a canonical snake_case name."""
    key = _snake_case(name)
    return COLUMN_ALIASES.get(key, key)


def normalize_columns(frame: pd.DataFrame) -> pd.DataFrame:
    """Return a copy of *frame* with canonical snake_case column names."""
    renamed: dict[Any, str] = {}
    for column in frame.columns:
        target = normalize_column_name(column)
        if target in renamed.values():
            raise ValueError(
                f"Column '{column}' normalises to '{target}', which collides with another column. "
                "Please rename the duplicate column in the source file."
            )
        renamed[column] = target
    return frame.rename(columns=renamed)


def parse_date_series(series: pd.Series) -> pd.Series:
    """Parse a date column, preferring ISO/US month-first formats then inference."""
    if pd.api.types.is_datetime64_any_dtype(series):
        return pd.to_datetime(series, errors="coerce").dt.normalize()

    text = series.astype("string").str.strip()
    text = text.mask(text.isin(["", "nan", "NaT", "None", "<NA>"]))
    parsed = pd.Series(pd.NaT, index=series.index, dtype="datetime64[ns]")

    for date_format in ("%m/%d/%Y", "%Y-%m-%d", "%d/%m/%Y", "%Y/%m/%d", "%m-%d-%Y"):
        remaining = parsed.isna() & text.notna()
        if not remaining.any():
            break
        attempt = pd.to_datetime(text[remaining], format=date_format, errors="coerce")
        parsed.loc[attempt.index] = attempt

    remaining = parsed.isna() & text.notna()
    if remaining.any():
        attempt = pd.to_datetime(text[remaining], errors="coerce")
        parsed.loc[attempt.index] = attempt

    return parsed.dt.normalize()


def to_numeric_series(series: pd.Series) -> pd.Series:
    """Convert accounting-style strings ("$1,234.50", "(90.00)") to floats."""
    if pd.api.types.is_numeric_dtype(series):
        return pd.to_numeric(series, errors="coerce").astype("float64")

    text = series.astype("string").str.strip()
    text = text.mask(text.isin(["", "nan", "NaN", "None", "<NA>"]))
    cleaned = (
        text.str.replace(r"[,\s$€£]", "", regex=True)
        .str.replace(r"^\((.*)\)$", r"-\1", regex=True)
        .str.replace("%", "", regex=False)
    )
    return pd.to_numeric(cleaned, errors="coerce").astype("float64")


def _strip_text(frame: pd.DataFrame) -> pd.DataFrame:
    """Trim surrounding whitespace on string-like columns."""
    result = frame.copy()
    for column in result.columns:
        series = result[column]
        if isinstance(series.dtype, (pd.StringDtype,)) or series.dtype == object or pd.api.types.is_string_dtype(series):
            result[column] = series.map(lambda value: value.strip() if isinstance(value, str) else value)
    return result


def _clean_postal_code(series: pd.Series) -> pd.Series:
    """Keep postal codes as strings, removing Excel's trailing '.0'."""
    text = series.astype("string").str.strip()
    text = text.str.replace(r"\.0$", "", regex=True)
    return text.mask(text == "")


def assign_discount_band(discount: pd.Series) -> pd.Series:
    """Bucket discount rates into the reporting bands used across the project."""
    values = pd.to_numeric(discount, errors="coerce")
    banded = pd.cut(
        values,
        bins=DISCOUNT_BAND_BINS,
        labels=list(DISCOUNT_BAND_LABELS),
        include_lowest=True,
        right=True,
    )
    result = banded.astype("string")
    return result.fillna("Unknown").astype("string")


def add_derived_columns(frame: pd.DataFrame) -> pd.DataFrame:
    """Add the documented analytical columns (time, shipping, margin, loss, bands)."""
    result = frame.copy()
    order_date = result["order_date"]

    result["order_year"] = order_date.dt.year.astype("Int64")
    result["order_month"] = order_date.dt.month.astype("Int64")
    result["year_month"] = order_date.dt.strftime("%Y-%m").astype("string")
    result["order_quarter"] = ("Q" + order_date.dt.quarter.astype("Int64").astype("string")).astype("string")

    if "ship_date" in result.columns:
        shipping_days = (result["ship_date"] - order_date).dt.days
        result["shipping_days"] = shipping_days.where(shipping_days >= 0).astype("Int64")
    else:
        result["shipping_days"] = pd.Series(pd.NA, index=result.index, dtype="Int64")

    # Row-level margin in percent. The headline KPI is always SUM(profit)/SUM(sales).
    sales = result["sales"].astype("float64")
    profit = result["profit"].astype("float64")
    margin = pd.Series(np.nan, index=result.index, dtype="float64")
    non_zero = sales.notna() & (sales != 0)
    margin.loc[non_zero] = profit.loc[non_zero] / sales.loc[non_zero] * 100.0
    result["profit_margin"] = margin

    result["loss_flag"] = (profit < 0).astype("int64")
    result["discount_band"] = assign_discount_band(result["discount"])
    return result


def clean_dataframe(raw: pd.DataFrame) -> CleaningResult:
    """Clean a raw order-line frame and return it with an audit trail."""
    if raw is None or len(raw) == 0:
        raise ValueError("Cannot clean an empty dataset.")

    original_row_count = int(len(raw))
    original_columns = [str(c) for c in raw.columns]

    frame = normalize_columns(raw)
    frame = frame.drop(columns=[c for c in frame.columns if str(c).startswith("unnamed")], errors="ignore")
    frame = _strip_text(frame)

    missing_values_before = {col: int(frame[col].isna().sum()) for col in frame.columns}

    missing_required = [c for c in config.ESSENTIAL_COLUMNS if c not in frame.columns]
    if missing_required:
        raise ValueError(f"Dataset is missing required columns after normalisation: {missing_required}")

    decisions: list[str] = []
    reasons = pd.Series("", index=frame.index, dtype="object")

    def flag(mask: pd.Series, reason: str) -> None:
        mask = mask.fillna(False).astype(bool) & (reasons == "")
        reasons.loc[mask] = reason

    # Dates -----------------------------------------------------------------
    for column in config.DATE_COLUMNS:
        if column in frame.columns:
            before = frame[column]
            parsed = parse_date_series(before)
            unparsable = parsed.isna() & before.notna() & (before.astype("string").str.strip() != "")
            if int(unparsable.sum()):
                decisions.append(
                    f"{int(unparsable.sum())} row(s) had an unparsable {column}; those rows were rejected "
                    "rather than guessed."
                )
            frame[column] = parsed
    flag(frame["order_date"].isna(), "missing_or_invalid_order_date")

    # Numeric fields --------------------------------------------------------
    for column in config.NUMERIC_COLUMNS:
        if column not in frame.columns:
            frame[column] = np.nan
        converted = to_numeric_series(frame[column])
        invalid_cast = converted.isna() & frame[column].notna() & (frame[column].astype("string").str.strip() != "")
        if int(invalid_cast.sum()):
            decisions.append(f"{int(invalid_cast.sum())} non-numeric value(s) in '{column}' were treated as missing.")
        frame[column] = converted

    flag(frame["sales"].isna(), "missing_sales")
    flag(frame["profit"].isna(), "missing_profit")
    flag(frame["quantity"].isna(), "missing_quantity")
    flag(frame["order_id"].isna() | (frame["order_id"].astype("string").str.strip() == ""), "missing_order_id")
    flag(frame["customer_id"].isna() | (frame["customer_id"].astype("string").str.strip() == ""), "missing_customer_id")

    flag(frame["sales"] < 0, "negative_sales")
    flag(frame["quantity"] <= 0, "non_positive_quantity")
    fractional_quantity = frame["quantity"].notna() & (frame["quantity"] % 1 != 0)
    if int(fractional_quantity.sum()):
        decisions.append(f"{int(fractional_quantity.sum())} row(s) had fractional quantities and were rejected.")
    flag(fractional_quantity, "fractional_quantity")

    # Exact duplicates ------------------------------------------------------
    duplicate_mask = frame.duplicated(keep="first")
    duplicate_rows_removed = int(duplicate_mask.sum())
    if duplicate_rows_removed:
        decisions.append(
            f"{duplicate_rows_removed} exact duplicate row(s) removed (first occurrence kept); "
            "this does not affect repeated order lines with distinct product/content."
        )
    frame = frame.loc[~duplicate_mask]
    reasons = reasons.loc[~duplicate_mask]

    # Row identifier uniqueness --------------------------------------------
    row_id_info: dict[str, Any] = {"column_present": "row_id" in frame.columns, "duplicates_found": 0, "rows_removed": 0}
    if "row_id" in frame.columns:
        row_id = to_numeric_series(frame["row_id"])
        duplicated_ids = row_id.notna() & row_id.duplicated(keep="first")
        row_id_info["duplicates_found"] = int(duplicated_ids.sum())
        if int(duplicated_ids.sum()):
            row_id_info["rows_removed"] = int(duplicated_ids.sum())
            decisions.append(
                f"{int(duplicated_ids.sum())} row(s) shared a duplicate row_id; the first occurrence was kept "
                "to preserve a unique row identifier."
            )
            frame = frame.loc[~duplicated_ids]
            reasons = reasons.loc[~duplicated_ids]
        frame["row_id"] = row_id.astype("Int64")

    # Rejections ------------------------------------------------------------
    rejected_mask = reasons != ""
    if rejected_mask.any():
        frame_with_reason = frame.assign(_rejection_reason=reasons)
        rejected = frame_with_reason.loc[rejected_mask]
    else:
        rejected = frame.iloc[0:0].assign(_rejection_reason=pd.Series(dtype="object"))

    rejection_counts = {str(k): int(v) for k, v in rejected["_rejection_reason"].value_counts().items()}
    rejected_samples = [
        {"source_row_index": int(idx), "reason": str(row["_rejection_reason"])}
        for idx, row in rejected.head(100).iterrows()
    ]

    clean = frame.loc[~rejected_mask].copy()

    # Non-critical categorical gaps are labelled, never dropped silently.
    categorical_filled: dict[str, int] = {}
    for column in CATEGORICAL_FILL_COLUMNS:
        if column in clean.columns:
            nulls = int(clean[column].isna().sum())
            if nulls:
                clean[column] = clean[column].astype("string").fillna("Unknown")
                categorical_filled[column] = nulls
    if categorical_filled:
        decisions.append(
            "Missing non-critical attributes were labelled 'Unknown' rather than dropped: "
            + ", ".join(f"{k} ({v})" for k, v in categorical_filled.items())
        )

    # Discount validation: keep the transaction, flag the rate.
    discount = clean["discount"].astype("float64")
    invalid_discount = discount.notna() & ((discount < 0) | (discount > 1))
    invalid_discount_rows = int(invalid_discount.sum())
    if invalid_discount_rows:
        clean.loc[invalid_discount, "discount"] = np.nan
        decisions.append(
            f"{invalid_discount_rows} discount value(s) fell outside [0, 1]; the transaction was kept but the "
            "discount was flagged as unknown so it cannot distort discount-band analysis."
        )

    # Shipping-date consistency: keep the transaction, lose the shipping interval.
    invalid_ship_date_rows = 0
    if "ship_date" in clean.columns:
        invalid_ship = clean["ship_date"].isna() | (clean["ship_date"] < clean["order_date"])
        invalid_ship_date_rows = int((clean["ship_date"].notna() & (clean["ship_date"] < clean["order_date"])).sum())
        if invalid_ship_date_rows:
            decisions.append(
                f"{invalid_ship_date_rows} row(s) shipped before the order date; revenue and profit were kept, "
                "the shipping interval was left undefined and the rows are flagged in validation."
            )
        clean.loc[invalid_ship, "ship_date"] = pd.NaT

    # Zero revenue is retained: it is a real order line, not an error.
    zero_sales_rows = int((clean["sales"] == 0).sum())
    if zero_sales_rows:
        decisions.append(f"{zero_sales_rows} order line(s) have zero revenue; they are kept but excluded from margin denominators.")

    # Derived features ------------------------------------------------------
    clean = add_derived_columns(clean)

    if "postal_code" in clean.columns:
        clean["postal_code"] = _clean_postal_code(clean["postal_code"])

    # Columns that SQLite cannot store as native values are stringified.
    for column in ("order_id", "customer_id", "product_id"):
        if column in clean.columns:
            clean[column] = clean[column].astype("string")

    ordered = [c for c in CANONICAL_COLUMNS if c in clean.columns]
    ordered += [c for c in config.DERIVED_COLUMNS if c in clean.columns]
    ordered += [c for c in clean.columns if c not in ordered]
    clean = clean[ordered]

    clean = clean.sort_values(["order_date", "order_id"], kind="stable").reset_index(drop=True)

    negative_profit_rows = int((clean["profit"] < 0).sum())
    if negative_profit_rows:
        decisions.append(
            f"{negative_profit_rows} row(s) report negative profit. Losses are retained because they are a "
            "genuine business result, not a data error."
        )

    missing_values_after = {col: int(clean[col].isna().sum()) for col in clean.columns}
    order_dates = clean["order_date"].dropna()

    metrics: dict[str, Any] = {
        "original_row_count": original_row_count,
        "cleaned_row_count": int(len(clean)),
        "rejected_row_count": int(len(rejected)),
        "duplicate_rows_removed": duplicate_rows_removed,
        "columns_original": original_columns,
        "column_count": int(clean.shape[1]),
        "missing_values_before": missing_values_before,
        "missing_values_after": missing_values_after,
        "categorical_values_filled": categorical_filled,
        "invalid_records": {
            "invalid_discount_rows_flagged": invalid_discount_rows,
            "invalid_ship_date_rows_flagged": invalid_ship_date_rows,
            "negative_sales_rows_rejected": rejection_counts.get("negative_sales", 0),
            "non_positive_quantity_rows_rejected": rejection_counts.get("non_positive_quantity", 0),
            "missing_or_invalid_date_rows_rejected": rejection_counts.get("missing_or_invalid_order_date", 0),
        },
        "rejected_reason_counts": rejection_counts,
        "rejected_rows": rejected_samples,
        "row_id_uniqueness": row_id_info,
        "negative_profit_rows": negative_profit_rows,
        "zero_sales_rows": zero_sales_rows,
        "date_range": {
            "min": order_dates.min().date().isoformat() if not order_dates.empty else None,
            "max": order_dates.max().date().isoformat() if not order_dates.empty else None,
        },
        "unique_orders": int(clean["order_id"].nunique()) if "order_id" in clean else 0,
        "unique_customers": int(clean["customer_id"].nunique()) if "customer_id" in clean else 0,
        "decisions": decisions,
    }
    return CleaningResult(data=clean, metrics=metrics)


def export_cleaned_data(frame: pd.DataFrame, path: Path | None = None) -> Path:
    """Write the cleaned dataset to CSV using ISO dates."""
    target = path or config.CLEANED_DATA_FILE
    target.parent.mkdir(parents=True, exist_ok=True)
    export = frame.copy()
    for column in config.DATE_COLUMNS:
        if column in export.columns:
            export[column] = export[column].dt.strftime("%Y-%m-%d")
    export.to_csv(target, index=False, encoding="utf-8")
    return target


def load_cleaned_data(path: Path | None = None) -> pd.DataFrame:
    """Load the cleaned dataset with parsed dates and numeric dtypes restored."""
    source = path or config.get_cleaned_data_path()
    if not source.exists():
        raise FileNotFoundError(
            f"Cleaned dataset not found at {source}. Run 'python run_pipeline.py' first."
        )

    frame = pd.read_csv(source, encoding="utf-8")
    frame = normalize_columns(frame)
    for column in config.DATE_COLUMNS:
        if column in frame.columns:
            frame[column] = pd.to_datetime(frame[column], errors="coerce")
    for column in config.NUMERIC_COLUMNS:
        if column in frame.columns:
            frame[column] = pd.to_numeric(frame[column], errors="coerce")
    if "postal_code" in frame.columns:
        frame["postal_code"] = frame["postal_code"].astype("string")
    if "year_month" not in frame.columns and "order_date" in frame.columns:
        frame = add_derived_columns(frame)
    return frame
