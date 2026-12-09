"""Reusable financial analytics computed with pandas.

Conventions (shared with ``sql/business_queries.sql``):

* Revenue is ``SUM(sales)`` and profit is ``SUM(profit)`` — both in USD.
* The headline profit margin is ``SUM(profit) / SUM(sales) * 100``. Per-line
  margins are never averaged to produce the headline KPI.
* Orders are counted as distinct ``order_id`` values; order lines are rows.
* ``Sales`` is the discounted net revenue already present in the dataset, so
  discounts are never applied to it a second time.
* Undefined ratios (zero denominator, missing prior period) are surfaced as
  ``None`` for growth and ``0.0`` for margin/AOV to match the SQL contract.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Iterable

import numpy as np
import pandas as pd

from src import config

MONTHLY_COLUMNS: tuple[str, ...] = (
    "year_month",
    "revenue",
    "profit",
    "orders",
    "units",
    "customers",
    "profit_margin_pct",
    "revenue_mom_growth_pct",
    "profit_mom_growth_pct",
)

YEARLY_COLUMNS: tuple[str, ...] = (
    "order_year",
    "revenue",
    "profit",
    "orders",
    "units",
    "customers",
    "profit_margin_pct",
    "revenue_yoy_growth_pct",
    "profit_yoy_growth_pct",
)


def safe_divide(numerator: float | int | None, denominator: float | int | None) -> float:
    """Divide, returning 0.0 when the denominator is zero or undefined."""
    if numerator is None or denominator is None:
        return 0.0
    if pd.isna(numerator) or pd.isna(denominator) or denominator == 0:
        return 0.0
    return float(numerator) / float(denominator)


def growth_pct(current: float | None, previous: float | None) -> float | None:
    """Period-over-period growth in percent; ``None`` when undefined."""
    if current is None or previous is None:
        return None
    if pd.isna(current) or pd.isna(previous) or previous == 0:
        return None
    return (float(current) - float(previous)) / abs(float(previous)) * 100.0


def _empty_frame(columns: Iterable[str]) -> pd.DataFrame:
    return pd.DataFrame({column: pd.Series(dtype="float64") for column in columns})


def profit_margin_pct(profit: float, revenue: float) -> float:
    """Headline margin in percent, computed from totals."""
    return safe_divide(profit, revenue) * 100.0


def compute_kpis(frame: pd.DataFrame) -> dict[str, Any]:
    """Compute the headline financial KPIs for any cleaned/filtered frame."""
    if frame is None or frame.empty:
        return {
            "order_lines": 0,
            "total_revenue": 0.0,
            "total_profit": 0.0,
            "profit_margin_pct": 0.0,
            "total_orders": 0,
            "average_order_value": 0.0,
            "units_sold": 0,
            "unique_customers": 0,
            "loss_making_lines": 0,
            "loss_amount": 0.0,
            "revenue_growth_pct": None,
            "revenue_growth_reference": "latest full year vs prior year",
        }

    sales = pd.to_numeric(frame.get("sales"), errors="coerce").fillna(0.0)
    profit = pd.to_numeric(frame.get("profit"), errors="coerce").fillna(0.0)
    quantity = pd.to_numeric(frame.get("quantity"), errors="coerce").fillna(0).astype("int64")

    total_revenue = float(sales.sum())
    total_profit = float(profit.sum())
    total_orders = int(frame["order_id"].nunique()) if "order_id" in frame else 0
    unique_customers = int(frame["customer_id"].nunique()) if "customer_id" in frame else 0
    loss_mask = profit < 0
    yoy = latest_yoy_growth(compute_yearly_performance(frame))

    return {
        "order_lines": int(len(frame)),
        "total_revenue": total_revenue,
        "total_profit": total_profit,
        "profit_margin_pct": profit_margin_pct(total_profit, total_revenue),
        "total_orders": total_orders,
        "average_order_value": safe_divide(total_revenue, total_orders),
        "units_sold": int(quantity.sum()),
        "unique_customers": unique_customers,
        "loss_making_lines": int(loss_mask.sum()),
        "loss_amount": float(profit[loss_mask].sum()) if loss_mask.any() else 0.0,
        "revenue_growth_pct": yoy.get("growth_pct"),
        "revenue_growth_reference": yoy.get("label"),
    }


def _period_performance(frame: pd.DataFrame, period: str) -> pd.DataFrame:
    if frame is None or frame.empty or period not in frame.columns:
        return pd.DataFrame()

    working = frame.copy()
    working[period] = working[period].astype("string")
    grouped = (
        working.groupby(period, dropna=True)
        .agg(
            revenue=("sales", "sum"),
            profit=("profit", "sum"),
            orders=("order_id", "nunique"),
            units=("quantity", "sum"),
            customers=("customer_id", "nunique"),
        )
        .reset_index()
        .sort_values(period)
        .reset_index(drop=True)
    )
    grouped["profit_margin_pct"] = grouped.apply(
        lambda row: profit_margin_pct(row["profit"], row["revenue"]), axis=1
    )
    return grouped


def compute_monthly_performance(frame: pd.DataFrame) -> pd.DataFrame:
    """Monthly revenue, profit, volume and margin with month-over-month growth."""
    grouped = _period_performance(frame, "year_month")
    if grouped.empty:
        return _empty_frame(MONTHLY_COLUMNS)
    grouped["revenue_mom_growth_pct"] = [
        growth_pct(current, previous)
        for previous, current in zip([None, *grouped["revenue"].tolist()[:-1]], grouped["revenue"].tolist())
    ]
    grouped["profit_mom_growth_pct"] = [
        growth_pct(current, previous)
        for previous, current in zip([None, *grouped["profit"].tolist()[:-1]], grouped["profit"].tolist())
    ]
    return grouped[list(MONTHLY_COLUMNS)]


def compute_yearly_performance(frame: pd.DataFrame) -> pd.DataFrame:
    """Annual revenue, profit, volume and margin with year-over-year growth."""
    grouped = _period_performance(frame, "order_year")
    if grouped.empty:
        return _empty_frame(YEARLY_COLUMNS)
    grouped["order_year"] = pd.to_numeric(grouped["order_year"], errors="coerce").astype("Int64")
    grouped = grouped.sort_values("order_year").reset_index(drop=True)
    grouped["revenue_yoy_growth_pct"] = [
        growth_pct(current, previous)
        for previous, current in zip([None, *grouped["revenue"].tolist()[:-1]], grouped["revenue"].tolist())
    ]
    grouped["profit_yoy_growth_pct"] = [
        growth_pct(current, previous)
        for previous, current in zip([None, *grouped["profit"].tolist()[:-1]], grouped["profit"].tolist())
    ]
    return grouped[list(YEARLY_COLUMNS)]


def latest_yoy_growth(yearly: pd.DataFrame) -> dict[str, Any]:
    """Growth of the latest year with a prior year to compare against."""
    empty = {"latest_year": None, "previous_year": None, "growth_pct": None, "label": "not available"}
    if yearly is None or yearly.empty or "order_year" not in yearly.columns:
        return empty

    ordered = yearly.dropna(subset=["order_year"]).sort_values("order_year").reset_index(drop=True)
    if len(ordered) < 2:
        return empty

    latest = ordered.iloc[-1]
    previous = ordered.iloc[-2]
    return {
        "latest_year": int(latest["order_year"]),
        "previous_year": int(previous["order_year"]),
        "latest_revenue": float(latest["revenue"]),
        "previous_revenue": float(previous["revenue"]),
        "growth_pct": growth_pct(float(latest["revenue"]), float(previous["revenue"])),
        "label": f"{int(latest['order_year'])} vs {int(previous['order_year'])}",
    }


def _dimension_performance(
    frame: pd.DataFrame,
    dimension: str | list[str],
    *,
    include_customers: bool = False,
) -> pd.DataFrame:
    if frame is None or frame.empty:
        return pd.DataFrame()

    keys = [dimension] if isinstance(dimension, str) else list(dimension)
    missing = [k for k in keys if k not in frame.columns]
    if missing:
        raise KeyError(f"Cannot group by missing column(s): {missing}")

    aggregations: dict[str, tuple[str, str]] = {
        "revenue": ("sales", "sum"),
        "profit": ("profit", "sum"),
        "orders": ("order_id", "nunique"),
        "units": ("quantity", "sum"),
    }
    if include_customers:
        aggregations["customers"] = ("customer_id", "nunique")

    grouped = frame.groupby(keys, dropna=False).agg(**aggregations).reset_index()
    total_revenue = float(grouped["revenue"].sum())
    total_profit = float(grouped["profit"].sum())
    grouped["profit_margin_pct"] = grouped.apply(
        lambda row: profit_margin_pct(row["profit"], row["revenue"]), axis=1
    )
    grouped["revenue_share_pct"] = grouped["revenue"].map(lambda v: safe_divide(v, total_revenue) * 100.0)
    grouped["profit_share_pct"] = grouped["profit"].map(lambda v: safe_divide(v, total_profit) * 100.0)
    return grouped.sort_values("revenue", ascending=False).reset_index(drop=True)


def compute_regional_performance(frame: pd.DataFrame) -> pd.DataFrame:
    """Revenue and profitability per region."""
    if frame is None or frame.empty:
        return pd.DataFrame()
    result = _dimension_performance(frame, "region", include_customers=True)
    states = frame.groupby("region")["state"].nunique().rename("states")
    result = result.merge(states, on="region", how="left")
    return result.sort_values("revenue", ascending=False).reset_index(drop=True)


def compute_state_performance(frame: pd.DataFrame) -> pd.DataFrame:
    """Revenue and profitability per state with its region."""
    if frame is None or frame.empty:
        return pd.DataFrame()
    return _dimension_performance(frame, ["region", "state"]).sort_values(
        "revenue", ascending=False
    ).reset_index(drop=True)


def compute_category_performance(frame: pd.DataFrame) -> pd.DataFrame:
    """Revenue and profitability per product category."""
    return _dimension_performance(frame, "category")


def compute_sub_category_performance(frame: pd.DataFrame) -> pd.DataFrame:
    """Revenue and profitability per sub-category inside its category."""
    if frame is None or frame.empty:
        return pd.DataFrame()
    return _dimension_performance(frame, ["category", "sub_category"])


def compute_product_performance(frame: pd.DataFrame) -> pd.DataFrame:
    """Revenue and profitability per product."""
    if frame is None or frame.empty:
        return pd.DataFrame()
    return _dimension_performance(frame, ["product_name", "category", "sub_category"]).sort_values(
        ["profit", "revenue"], ascending=False
    ).reset_index(drop=True)


def compute_segment_performance(frame: pd.DataFrame) -> pd.DataFrame:
    """Revenue and profitability per customer segment."""
    if frame is None or frame.empty:
        return pd.DataFrame()
    result = _dimension_performance(frame, "segment", include_customers=True)
    result["average_order_value"] = result.apply(
        lambda row: safe_divide(row["revenue"], row["orders"]), axis=1
    )
    return result.sort_values("revenue", ascending=False).reset_index(drop=True)


def compute_discount_band_performance(frame: pd.DataFrame) -> pd.DataFrame:
    """Profitability by discount band.

    Band values come from the cleaned ``discount_band`` column, whose breaks are
    documented in ``src.clean_data.DISCOUNT_BAND_BINS``. Bands are ordered from
    no discount to deep discounts; rows with an unknown discount rate appear last
    and are never mixed into the discounted bands.
    """
    if frame is None or frame.empty or "discount_band" not in frame.columns:
        return pd.DataFrame()

    working = frame.copy()
    working["discount"] = pd.to_numeric(working["discount"], errors="coerce")
    grouped = (
        working.groupby("discount_band", dropna=False)
        .agg(
            revenue=("sales", "sum"),
            profit=("profit", "sum"),
            orders=("order_id", "nunique"),
            units=("quantity", "sum"),
            average_discount=("discount", "mean"),
            loss_lines=("loss_flag", "sum"),
        )
        .reset_index()
    )
    grouped["average_discount_pct"] = grouped["average_discount"] * 100.0
    grouped["profit_margin_pct"] = grouped.apply(
        lambda row: profit_margin_pct(row["profit"], row["revenue"]), axis=1
    )
    total_revenue = float(grouped["revenue"].sum())
    total_profit = float(grouped["profit"].sum())
    grouped["revenue_share_pct"] = grouped["revenue"].map(lambda v: safe_divide(v, total_revenue) * 100.0)
    grouped["profit_share_pct"] = grouped["profit"].map(lambda v: safe_divide(v, total_profit) * 100.0)
    grouped["loss_lines"] = grouped["loss_lines"].astype("int64")

    order = {band: index for index, band in enumerate(config.DISCOUNT_BANDS)}
    grouped["_band_order"] = grouped["discount_band"].map(lambda b: order.get(str(b), len(order)))
    grouped = grouped.sort_values(["_band_order", "revenue"], ascending=[True, False])
    columns = [
        "discount_band",
        "orders",
        "units",
        "revenue",
        "profit",
        "average_discount_pct",
        "profit_margin_pct",
        "revenue_share_pct",
        "profit_share_pct",
        "loss_lines",
    ]
    return grouped[columns].reset_index(drop=True)


def compute_loss_making_products(frame: pd.DataFrame, limit: int = 10) -> pd.DataFrame:
    """Products with negative total profit, worst first."""
    products = compute_product_performance(frame)
    if products.empty:
        return products
    losses = products.loc[products["profit"] < 0].sort_values("profit", ascending=True)
    return losses.head(limit).reset_index(drop=True)


def compute_top_customers(frame: pd.DataFrame, limit: int = 10) -> pd.DataFrame:
    """Highest-revenue customers with their profitability."""
    if frame is None or frame.empty:
        return pd.DataFrame()
    grouped = (
        frame.groupby("customer_id", dropna=False)
        .agg(
            customer_name=("customer_name", "max"),
            segment=("segment", "max"),
            region=("region", "max"),
            orders=("order_id", "nunique"),
            revenue=("sales", "sum"),
            profit=("profit", "sum"),
        )
        .reset_index()
        .sort_values("revenue", ascending=False)
        .head(limit)
        .reset_index(drop=True)
    )
    grouped["profit_margin_pct"] = grouped.apply(
        lambda row: profit_margin_pct(row["profit"], row["revenue"]), axis=1
    )
    grouped["average_order_value"] = grouped.apply(
        lambda row: safe_divide(row["revenue"], row["orders"]), axis=1
    )
    return grouped


def compute_customer_concentration(frame: pd.DataFrame) -> pd.DataFrame:
    """Cumulative revenue share by customer rank (Pareto view)."""
    if frame is None or frame.empty:
        return pd.DataFrame(columns=["customer_id", "revenue_rank", "revenue", "cumulative_revenue", "cumulative_share_pct"])
    grouped = (
        frame.groupby("customer_id", dropna=False)["sales"]
        .sum()
        .reset_index()
        .sort_values("sales", ascending=False)
        .reset_index(drop=True)
    )
    grouped = grouped.rename(columns={"sales": "revenue"})
    grouped["revenue_rank"] = np.arange(1, len(grouped) + 1)
    grouped["cumulative_revenue"] = grouped["revenue"].cumsum()
    total = float(grouped["revenue"].sum())
    grouped["cumulative_share_pct"] = grouped["cumulative_revenue"].map(lambda v: safe_divide(v, total) * 100.0)
    return grouped[["customer_id", "revenue_rank", "revenue", "cumulative_revenue", "cumulative_share_pct"]]


def summarize_customer_concentration(concentration: pd.DataFrame) -> dict[str, Any]:
    """Headline concentration metrics (top 10 customers, top 10% of customers)."""
    if concentration is None or concentration.empty:
        return {"customers": 0, "top_10_share_pct": None, "top_10_percent_share_pct": None}

    customers = int(len(concentration))
    top_10 = min(10, customers)
    top_10_share = float(concentration.iloc[top_10 - 1]["cumulative_share_pct"])
    top_decile_count = max(1, int(round(customers * 0.1)))
    top_decile_share = float(concentration.iloc[top_decile_count - 1]["cumulative_share_pct"])
    return {
        "customers": customers,
        "top_10_customers": top_10,
        "top_10_share_pct": top_10_share,
        "top_10_percent_customers": top_decile_count,
        "top_10_percent_share_pct": top_decile_share,
        "average_customer_revenue": safe_divide(float(concentration["revenue"].sum()), customers),
    }


def revenue_contribution(frame: pd.DataFrame, dimension: str) -> pd.DataFrame:
    """Revenue and profit contribution of each value of *dimension*."""
    result = _dimension_performance(frame, dimension)
    if result.empty:
        return result
    return result[["revenue", "profit", "profit_margin_pct", "revenue_share_pct", "profit_share_pct", dimension]]


def _sql_value(results: dict[str, Any], query: str, column: str) -> float | None:
    """Read a numeric value from a query-result mapping."""
    result = results.get(query)
    if result is None:
        return None
    rows = getattr(result, "rows", None)
    if rows is None and isinstance(result, dict):
        rows = result.get("rows")
    if not rows:
        return None
    value = rows[0].get(column)
    return None if value is None else float(value)


def reconcile_kpis(
    python_kpis: dict[str, Any],
    sql_results: dict[str, Any],
    tolerance: float = config.RECONCILIATION_TOLERANCE,
) -> dict[str, Any]:
    """Compare Python and SQL headline KPIs.

    Tolerance is ``max(tolerance, 1e-9 * |python value|)`` because the SQL
    statements round financial columns to a fixed number of decimals.
    """
    pairs = [
        ("total_revenue", "total_revenue", "total_revenue", "USD"),
        ("total_profit", "total_profit", "total_profit", "USD"),
        ("profit_margin_pct", "overall_profit_margin", "profit_margin_pct", "%"),
        ("total_orders", "distinct_orders", "total_orders", "count"),
        ("average_order_value", "average_order_value", "average_order_value", "USD"),
        ("units_sold", "units_sold", "units_sold", "count"),
        ("unique_customers", "units_sold", "unique_customers", "count"),
    ]

    comparisons: list[dict[str, Any]] = []
    for python_key, query_name, sql_column, unit in pairs:
        python_value = python_kpis.get(python_key)
        sql_value = _sql_value(sql_results, query_name, sql_column)
        if python_value is None or sql_value is None:
            comparisons.append(
                {
                    "metric": python_key,
                    "python_value": python_value,
                    "sql_value": sql_value,
                    "difference": None,
                    "tolerance": None,
                    "unit": unit,
                    "passed": False,
                    "note": "value missing on one side",
                }
            )
            continue
        difference = float(python_value) - float(sql_value)
        allowed = max(tolerance, abs(float(python_value)) * 1e-9)
        comparisons.append(
            {
                "metric": python_key,
                "python_value": float(python_value),
                "sql_value": float(sql_value),
                "difference": difference,
                "tolerance": allowed,
                "unit": unit,
                "passed": abs(difference) <= allowed,
                "note": "",
            }
        )

    failed = [c["metric"] for c in comparisons if not c["passed"]]
    return {
        "passed": not failed,
        "failed_metrics": failed,
        "tolerance_rule": "max(1e-6, 1e-9 * |python_value|)",
        "comparisons": comparisons,
    }


def build_kpi_summary(
    frame: pd.DataFrame,
    *,
    source_information: dict[str, Any] | None = None,
    quality_report: dict[str, Any] | None = None,
    reconciliation: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Assemble the ``reports/kpi_summary.json`` payload from real calculations."""
    kpis = compute_kpis(frame)
    monthly = compute_monthly_performance(frame)
    yearly = compute_yearly_performance(frame)
    regional = compute_regional_performance(frame)
    categories = compute_category_performance(frame)
    segments = compute_segment_performance(frame)
    bands = compute_discount_band_performance(frame)
    concentration = summarize_customer_concentration(compute_customer_concentration(frame))

    summary: dict[str, Any] = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "dataset": {
            "name": (source_information or {}).get("dataset_name", config.DATASET_NAME),
            "currency": config.CURRENCY,
            "order_lines": int(len(frame)),
            "date_range": {
                "min": frame["order_date"].min().date().isoformat() if not frame.empty else None,
                "max": frame["order_date"].max().date().isoformat() if not frame.empty else None,
            },
            "source_information": source_information or {},
        },
        "headline_kpis": {
            key: kpis[key]
            for key in (
                "total_revenue",
                "total_profit",
                "profit_margin_pct",
                "total_orders",
                "average_order_value",
                "units_sold",
                "unique_customers",
                "revenue_growth_pct",
                "revenue_growth_reference",
                "loss_making_lines",
                "loss_amount",
            )
        },
        "definitions": {
            "total_revenue": "SUM(sales) in USD.",
            "total_profit": "SUM(profit) in USD; negative values are preserved.",
            "profit_margin_pct": "SUM(profit) / SUM(sales) * 100.",
            "total_orders": "COUNT(DISTINCT order_id).",
            "average_order_value": "SUM(sales) / COUNT(DISTINCT order_id).",
            "units_sold": "SUM(quantity).",
            "unique_customers": "COUNT(DISTINCT customer_id).",
            "revenue_growth_pct": "Latest full year revenue vs the prior year.",
            "discount_band_methodology": (
                "Bands use the net discount rate recorded per order line "
                "(0%, 1-20%, 21-40%, 41-60%, 61%+). Sales is already net of discount and is never "
                "discounted a second time."
            ),
            "profit_definition": (
                "Profit is the source dataset's order-line profit (revenue after discount and cost). "
                "It is not audited net income."
            ),
        },
        "monthly_performance": _records(monthly),
        "yearly_performance": _records(yearly),
        "regional_performance": _records(regional),
        "category_performance": _records(categories),
        "segment_performance": _records(segments),
        "discount_band_performance": _records(bands),
        "customer_concentration": concentration,
        "reconciliation": reconciliation or {"available": False},
    }

    if quality_report is not None:
        summary["data_quality"] = {
            "original_row_count": quality_report.get("original_row_count"),
            "cleaned_row_count": quality_report.get("cleaned_row_count"),
            "rejected_row_count": quality_report.get("rejected_row_count"),
            "duplicate_rows_removed": quality_report.get("duplicate_rows_removed"),
            "validation_summary": quality_report.get("validation_summary"),
            "date_range": quality_report.get("date_range"),
        }
    return summary


def _records(frame: pd.DataFrame) -> list[dict[str, Any]]:
    """Convert a DataFrame to JSON-safe records."""
    if frame is None or frame.empty:
        return []
    records: list[dict[str, Any]] = []
    for record in frame.to_dict(orient="records"):
        clean: dict[str, Any] = {}
        for key, value in record.items():
            if isinstance(value, (np.integer,)):
                clean[str(key)] = int(value)
            elif isinstance(value, (np.floating,)):
                clean[str(key)] = None if pd.isna(value) else float(value)
            elif isinstance(value, (pd.Timestamp,)):
                clean[str(key)] = value.isoformat()
            elif value is pd.NA or (isinstance(value, float) and pd.isna(value)):
                clean[str(key)] = None
            else:
                clean[str(key)] = value
        records.append(clean)
    return records
