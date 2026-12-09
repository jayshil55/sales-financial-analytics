"""Data validation and the machine-readable data quality report."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd

from src import config


def _status(ok: bool, warn: bool = False) -> str:
    if not ok:
        return "fail"
    return "warn" if warn else "pass"


def validate_dataframe(frame: pd.DataFrame) -> list[dict[str, Any]]:
    """Run structural and financial checks over a cleaned frame.

    Returns a list of ``{check, status, detail}`` dictionaries. ``warn`` marks an
    observation that is expected in real retail data (for example negative
    profit), while ``fail`` marks something that needs attention.
    """
    checks: list[dict[str, Any]] = []
    columns = list(frame.columns)

    missing_required = [c for c in config.REQUIRED_COLUMNS if c not in columns]
    checks.append(
        {
            "check": "required_columns_present",
            "status": _status(not missing_required),
            "detail": "All required columns present." if not missing_required else f"Missing columns: {missing_required}",
        }
    )

    if "row_id" in columns:
        duplicates = int(frame["row_id"].dropna().duplicated().sum())
        checks.append(
            {
                "check": "row_id_unique",
                "status": _status(duplicates == 0),
                "detail": f"{duplicates} duplicate row_id value(s).",
            }
        )

    if {"order_date", "ship_date"}.issubset(columns):
        negative_shipping = int(
            (frame["ship_date"].notna() & (frame["ship_date"] < frame["order_date"])).sum()
        )
        missing_ship = int(frame["ship_date"].isna().sum())
        checks.append(
            {
                "check": "ship_date_not_before_order_date",
                "status": _status(negative_shipping == 0),
                "detail": f"{negative_shipping} shipment(s) before the order date; {missing_ship} missing ship date(s).",
            }
        )

    if "sales" in columns:
        negative_sales = int((frame["sales"] < 0).sum())
        zero_sales = int((frame["sales"] == 0).sum())
        checks.append(
            {
                "check": "sales_non_negative",
                "status": _status(negative_sales == 0, warn=zero_sales > 0),
                "detail": f"{negative_sales} negative sales value(s); {zero_sales} zero-revenue order line(s).",
            }
        )

    if "quantity" in columns:
        invalid_quantity = int((frame["quantity"] <= 0).sum())
        checks.append(
            {
                "check": "quantity_positive",
                "status": _status(invalid_quantity == 0),
                "detail": f"{invalid_quantity} non-positive quantity row(s).",
            }
        )

    if "discount" in columns:
        invalid_discount = int(
            (frame["discount"].notna() & ((frame["discount"] < 0) | (frame["discount"] > 1))).sum()
        )
        missing_discount = int(frame["discount"].isna().sum())
        checks.append(
            {
                "check": "discount_within_bounds",
                "status": _status(invalid_discount == 0, warn=missing_discount > 0),
                "detail": f"{invalid_discount} out-of-range discount(s); {missing_discount} missing/unknown discount(s).",
            }
        )

    if "profit" in columns:
        missing_profit = int(frame["profit"].isna().sum())
        negative_profit = int((frame["profit"] < 0).sum())
        checks.append(
            {
                "check": "profit_present",
                "status": _status(missing_profit == 0),
                "detail": f"{missing_profit} missing profit value(s).",
            }
        )
        checks.append(
            {
                "check": "negative_profit_preserved",
                "status": "pass",
                "detail": (
                    f"{negative_profit} row(s) with negative profit retained. Losses are valid business "
                    "results, not data errors, and are excluded from no analysis."
                ),
            }
        )

    if "order_id" in columns:
        orders = int(frame["order_id"].nunique())
        lines = int(len(frame))
        checks.append(
            {
                "check": "repeated_order_ids_preserved",
                "status": "pass",
                "detail": (
                    f"{lines} order lines across {orders} distinct orders; repeated order IDs are separate "
                    "line items and are intentionally preserved."
                ),
            }
        )

    checks.append(
        {
            "check": "cleaned_rows_available",
            "status": _status(len(frame) > 0),
            "detail": f"{len(frame)} cleaned order line(s) available for analysis.",
        }
    )

    if {"order_date", "sales"}.issubset(columns) and not frame.empty:
        date_min = frame["order_date"].min()
        date_max = frame["order_date"].max()
        checks.append(
            {
                "check": "date_range_valid",
                "status": _status(pd.notna(date_min) and pd.notna(date_max) and date_min <= date_max),
                "detail": f"Order dates span {date_min.date()} to {date_max.date()}.",
            }
        )

    return checks


def reconcile_row_counts(metrics: dict[str, Any]) -> dict[str, Any]:
    """Check that every source row is accounted for exactly once."""
    original = int(metrics.get("original_row_count", 0))
    cleaned = int(metrics.get("cleaned_row_count", 0))
    rejected = int(metrics.get("rejected_row_count", 0))
    duplicates = int(metrics.get("duplicate_rows_removed", 0))
    row_id_removed = int(metrics.get("row_id_uniqueness", {}).get("rows_removed", 0))
    accounted = cleaned + rejected + duplicates + row_id_removed
    return {
        "original_row_count": original,
        "cleaned_row_count": cleaned,
        "rejected_row_count": rejected,
        "duplicate_rows_removed": duplicates,
        "duplicate_row_id_rows_removed": row_id_removed,
        "accounted_row_count": accounted,
        "difference": original - accounted,
        "reconciles": original == accounted,
    }


def build_quality_report(
    metrics: dict[str, Any],
    source_information: dict[str, Any],
    cleaned_frame: pd.DataFrame,
) -> dict[str, Any]:
    """Assemble the full quality report from cleaning metrics and validation checks."""
    checks = validate_dataframe(cleaned_frame)
    row_counts = reconcile_row_counts(metrics)

    report: dict[str, Any] = {
        "dataset_name": source_information.get("dataset_name", config.DATASET_NAME),
        "generated_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "original_row_count": metrics.get("original_row_count", 0),
        "cleaned_row_count": metrics.get("cleaned_row_count", 0),
        "rejected_row_count": metrics.get("rejected_row_count", 0),
        "duplicate_rows_removed": metrics.get("duplicate_rows_removed", 0),
        "column_count": int(cleaned_frame.shape[1]),
        "row_count_reconciliation": row_counts,
        "missing_value_counts": {
            "before_cleaning": metrics.get("missing_values_before", {}),
            "after_cleaning": metrics.get("missing_values_after", {}),
            "non_critical_values_filled": metrics.get("categorical_values_filled", {}),
        },
        "duplicate_counts": {
            "exact_duplicate_rows_removed": metrics.get("duplicate_rows_removed", 0),
            "row_id_duplicates_found": metrics.get("row_id_uniqueness", {}).get("duplicates_found", 0),
            "row_id_duplicates_removed": metrics.get("row_id_uniqueness", {}).get("rows_removed", 0),
            "repeated_order_ids_preserved": True,
            "distinct_orders": metrics.get("unique_orders", 0),
            "order_lines": metrics.get("cleaned_row_count", 0),
        },
        "invalid_records": metrics.get("invalid_records", {}),
        "rejected_records": {
            "count": metrics.get("rejected_row_count", 0),
            "reason_counts": metrics.get("rejected_reason_counts", {}),
            "samples": metrics.get("rejected_rows", []),
        },
        "date_range": metrics.get("date_range", {"min": None, "max": None}),
        "validation_decisions": metrics.get("decisions", []),
        "validation_checks": checks,
        "validation_summary": {
            "passed": sum(1 for c in checks if c["status"] == "pass"),
            "warnings": sum(1 for c in checks if c["status"] == "warn"),
            "failed": sum(1 for c in checks if c["status"] == "fail"),
        },
        "source_information": source_information,
        "schema": {
            "columns": [str(c) for c in cleaned_frame.columns],
            "dtypes": {str(c): str(dtype) for c, dtype in cleaned_frame.dtypes.items()},
        },
    }
    return report


def write_quality_report(report: dict[str, Any], path: Path | None = None) -> Path:
    """Write the quality report JSON to disk."""
    target = path or config.QUALITY_REPORT_FILE
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(report, indent=2, default=str), encoding="utf-8")
    return target


def load_quality_report(path: Path | None = None) -> dict[str, Any]:
    """Read a previously generated quality report."""
    target = path or config.QUALITY_REPORT_FILE
    if not target.exists():
        raise FileNotFoundError(f"Quality report not found at {target}. Run 'python run_pipeline.py' first.")
    return json.loads(target.read_text(encoding="utf-8"))
