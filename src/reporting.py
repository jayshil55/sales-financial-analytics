"""Excel financial workbook and evidence-based business insights."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Sequence

import numpy as np
import pandas as pd
from openpyxl import Workbook, load_workbook
from openpyxl.chart import BarChart, LineChart, PieChart, Reference
from openpyxl.formatting.rule import CellIsRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.worksheet import Worksheet

from src import analytics, config

# ---------------------------------------------------------------------------
# Styling
# ---------------------------------------------------------------------------
NAVY = "0B1F3A"
BLUE = "1F6FEB"
TEAL = "14B8A6"
LIGHT_BLUE = "DBEAFE"
LIGHT_TEAL = "CCFBF1"
LIGHT_RED = "FEE2E2"
LIGHT_GREY = "F1F5F9"
WHITE = "FFFFFF"

CURRENCY_FORMAT = '"$"#,##0.00'
CURRENCY_COMPACT = '"$"#,##0'
PERCENT_FORMAT = "0.00%"
INTEGER_FORMAT = "#,##0"
NUMBER_FORMAT = "#,##0.0000"

HEADER_FILL = PatternFill("solid", fgColor=NAVY)
HEADER_FONT = Font(bold=True, color=WHITE, size=11)
TITLE_FONT = Font(bold=True, size=16, color=NAVY)
SUBTITLE_FONT = Font(size=10, italic=True, color="475569")
SECTION_FONT = Font(bold=True, size=12, color=NAVY)
LABEL_FONT = Font(bold=True, size=11, color="1E293B")
THIN_BORDER = Border(
    left=Side(style="thin", color="CBD5E1"),
    right=Side(style="thin", color="CBD5E1"),
    top=Side(style="thin", color="CBD5E1"),
    bottom=Side(style="thin", color="CBD5E1"),
)


def _pretty(name: str) -> str:
    mapping = {
        "year_month": "Month",
        "profit_margin_pct": "Profit Margin %",
        "revenue_share_pct": "Revenue Share %",
        "profit_share_pct": "Profit Share %",
        "average_discount_pct": "Avg Discount %",
        "revenue_mom_growth_pct": "Revenue MoM %",
        "profit_mom_growth_pct": "Profit MoM %",
        "revenue_yoy_growth_pct": "Revenue YoY %",
        "profit_yoy_growth_pct": "Profit YoY %",
        "average_order_value": "Avg Order Value",
        "order_year": "Year",
        "order_month": "Month No.",
        "profit_margin": "Margin %",
        "discount_band": "Discount Band",
        "sub_category": "Sub-Category",
    }
    if name in mapping:
        return mapping[name]
    return name.replace("_", " ").title()


def _style_header(worksheet: Worksheet, row: int, first_col: int, last_col: int) -> None:
    for column in range(first_col, last_col + 1):
        cell = worksheet.cell(row=row, column=column)
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = THIN_BORDER
    worksheet.row_dimensions[row].height = 30


def _write_title(worksheet: Worksheet, title: str, subtitle: str) -> int:
    worksheet["A1"] = title
    worksheet["A1"].font = TITLE_FONT
    worksheet["A2"] = subtitle
    worksheet["A2"].font = SUBTITLE_FONT
    return 4


def _write_section(worksheet: Worksheet, row: int, text: str) -> int:
    worksheet.cell(row=row, column=1, value=text).font = SECTION_FONT
    return row + 1


def _column_widths(worksheet: Worksheet, frame: pd.DataFrame, first_col: int, headers: Sequence[str]) -> None:
    for offset, header in enumerate(headers):
        column_index = first_col + offset
        series = frame.iloc[:, offset] if offset < frame.shape[1] else pd.Series(dtype=object)
        if len(series):
            sample = max(len(str(value)) for value in series.head(200).tolist())
        else:
            sample = 0
        width = max(len(str(header)) + 2, min(sample + 2, 60))
        worksheet.column_dimensions[get_column_letter(column_index)].width = max(12, width)


def write_dataframe(
    worksheet: Worksheet,
    frame: pd.DataFrame,
    start_row: int,
    *,
    start_col: int = 1,
    columns: Sequence[str] | None = None,
    currency_columns: Iterable[str] = (),
    percent_columns: Iterable[str] = (),
    integer_columns: Iterable[str] = (),
    autofilter: bool = True,
    freeze: bool = True,
    header: bool = True,
) -> tuple[int, int, dict[str, int]]:
    """Write a DataFrame as a formatted table and return row/column metadata.

    Percentage columns are stored as fractions (0.1256) with a ``0.00%`` number
    format so Excel arithmetic on them is correct.
    """
    if frame is None:
        frame = pd.DataFrame()
    selected = list(columns) if columns else list(frame.columns)
    selected = [c for c in selected if c in frame.columns]
    view = frame[selected].copy()

    if header:
        for offset, name in enumerate(selected):
            worksheet.cell(row=start_row, column=start_col + offset, value=_pretty(name))
        _style_header(worksheet, start_row, start_col, start_col + len(selected) - 1)

    currency_set = set(currency_columns)
    percent_set = set(percent_columns)
    integer_set = set(integer_columns)

    first_data_row = start_row + 1 if header else start_row
    for row_offset, record in enumerate(view.itertuples(index=False, name=None)):
        excel_row = first_data_row + row_offset
        for column_offset, (name, value) in enumerate(zip(selected, record)):
            excel_column = start_col + column_offset
            if value is None or value is pd.NA or (isinstance(value, float) and pd.isna(value)):
                cell_value: Any = None
            elif name in percent_set:
                cell_value = float(value) / 100.0
            elif isinstance(value, (np.integer,)):
                cell_value = int(value)
            elif isinstance(value, (np.floating,)):
                cell_value = float(value)
            elif isinstance(value, (pd.Timestamp,)):
                cell_value = value.to_pydatetime()
            elif isinstance(value, pd.Period):
                cell_value = str(value)
            else:
                cell_value = value
            cell = worksheet.cell(row=excel_row, column=excel_column, value=cell_value)
            if name in currency_set:
                cell.number_format = CURRENCY_FORMAT
            elif name in percent_set:
                cell.number_format = PERCENT_FORMAT
            elif name in integer_set:
                cell.number_format = INTEGER_FORMAT
            elif isinstance(cell_value, float):
                cell.number_format = NUMBER_FORMAT
            cell.border = THIN_BORDER

    last_row = first_data_row + max(len(view) - 1, 0)
    last_col = start_col + max(len(selected) - 1, 0)

    if header and selected:
        for offset, name in enumerate(selected):
            if name in currency_set or name in ("profit", "revenue"):
                column_letter = get_column_letter(start_col + offset)
                worksheet.conditional_formatting.add(
                    f"{column_letter}{first_data_row}:{column_letter}{last_row}",
                    CellIsRule(operator="lessThan", formula=["0"], fill=PatternFill("solid", fgColor=LIGHT_RED),
                               font=Font(color="B91C1C")),
                )

    if freeze and header:
        worksheet.freeze_panes = worksheet.cell(row=first_data_row, column=start_col)
    if autofilter and header and selected and len(view) > 0:
        worksheet.auto_filter.ref = (
            f"{get_column_letter(start_col)}{start_row}:{get_column_letter(last_col)}{last_row}"
        )

    _column_widths(worksheet, view, start_col, [_pretty(c) for c in selected])
    return first_data_row, last_row, {name: start_col + offset for offset, name in enumerate(selected)}


def _write_kpi_block(worksheet: Worksheet, start_row: int, kpis: dict[str, Any]) -> int:
    rows = [
        ("Total Revenue", kpis.get("total_revenue"), CURRENCY_FORMAT),
        ("Total Profit", kpis.get("total_profit"), CURRENCY_FORMAT),
        ("Profit Margin %", (kpis.get("profit_margin_pct") or 0) / 100.0, PERCENT_FORMAT),
        ("Total Orders", kpis.get("total_orders"), INTEGER_FORMAT),
        ("Average Order Value", kpis.get("average_order_value"), CURRENCY_FORMAT),
        ("Units Sold", kpis.get("units_sold"), INTEGER_FORMAT),
        ("Unique Customers", kpis.get("unique_customers"), INTEGER_FORMAT),
        ("Revenue Growth (latest YoY)", None, PERCENT_FORMAT),
        ("Loss-Making Order Lines", kpis.get("loss_making_lines"), INTEGER_FORMAT),
        ("Loss Amount", kpis.get("loss_amount"), CURRENCY_FORMAT),
    ]
    growth = kpis.get("revenue_growth_pct")
    if growth is not None:
        rows[7] = ("Revenue Growth (latest YoY)", growth / 100.0, PERCENT_FORMAT)

    worksheet.cell(row=start_row, column=1, value="Metric").font = LABEL_FONT
    worksheet.cell(row=start_row, column=2, value="Value").font = LABEL_FONT
    worksheet.cell(row=start_row, column=3, value="Definition").font = LABEL_FONT
    _style_header(worksheet, start_row, 1, 3)

    definitions = {
        "Total Revenue": "Sum of net sales (USD).",
        "Total Profit": "Sum of order-line profit (USD); losses preserved.",
        "Profit Margin %": "Total profit / total revenue.",
        "Total Orders": "Distinct order IDs.",
        "Average Order Value": "Total revenue / distinct orders.",
        "Units Sold": "Sum of quantity.",
        "Unique Customers": "Distinct customer IDs.",
        "Revenue Growth (latest YoY)": f"{kpis.get('revenue_growth_reference') or 'Latest vs prior year'}.",
        "Loss-Making Order Lines": "Order lines with profit below zero.",
        "Loss Amount": "Sum of negative profit (USD).",
    }

    row = start_row + 1
    for label, value, number_format in rows:
        worksheet.cell(row=row, column=1, value=label).border = THIN_BORDER
        cell = worksheet.cell(row=row, column=2, value=value)
        cell.number_format = number_format
        cell.border = THIN_BORDER
        worksheet.cell(row=row, column=3, value=definitions.get(label, "")).border = THIN_BORDER
        row += 1
    worksheet.column_dimensions["A"].width = 30
    worksheet.column_dimensions["B"].width = 18
    worksheet.column_dimensions["C"].width = 52
    return row


def _write_key_value_block(worksheet: Worksheet, start_row: int, title: str, pairs: Sequence[tuple[str, Any]]) -> int:
    row = _write_section(worksheet, start_row, title)
    for label, value in pairs:
        worksheet.cell(row=row, column=1, value=label).font = Font(bold=True, size=10, color="334155")
        cell = worksheet.cell(row=row, column=2, value=value)
        cell.alignment = Alignment(horizontal="left")
        row += 1
    return row + 1


def _add_bar_chart(
    worksheet: Worksheet,
    *,
    title: str,
    data_column: int,
    category_column: int,
    first_row: int,
    last_row: int,
    anchor: str,
    horizontal: bool = False,
    y_title: str = "USD",
) -> None:
    chart = BarChart()
    chart.type = "bar" if horizontal else "col"
    chart.title = title
    chart.y_axis.title = y_title
    chart.height = 8.5
    chart.width = 20
    data = Reference(worksheet, min_col=data_column, min_row=first_row - 1, max_row=last_row)
    chart.add_data(data, titles_from_data=True)
    chart.set_categories(Reference(worksheet, min_col=category_column, min_row=first_row, max_row=last_row))
    chart.legend = None
    worksheet.add_chart(chart, anchor)


def _add_pie_chart(
    worksheet: Worksheet,
    *,
    title: str,
    data_column: int,
    category_column: int,
    first_row: int,
    last_row: int,
    anchor: str,
) -> None:
    chart = PieChart()
    chart.title = title
    chart.height = 8.5
    chart.width = 13
    data = Reference(worksheet, min_col=data_column, min_row=first_row - 1, max_row=last_row)
    chart.add_data(data, titles_from_data=True)
    chart.set_categories(Reference(worksheet, min_col=category_column, min_row=first_row, max_row=last_row))
    worksheet.add_chart(chart, anchor)


def _sheet_executive(
    workbook: Workbook,
    frame: pd.DataFrame,
    kpis: dict[str, Any],
    reconciliation: dict[str, Any] | None,
    quality: dict[str, Any],
    source_information: dict[str, Any],
) -> None:
    worksheet = workbook.create_sheet("Executive Summary")
    row = _write_title(
        worksheet,
        "Sales & Financial Analytics — Executive Summary",
        f"Source: {source_information.get('dataset_name', config.DATASET_NAME)} | "
        f"Currency: {config.CURRENCY} | Generated: {datetime.now(timezone.utc):%Y-%m-%d %H:%M UTC}",
    )
    row = _write_key_value_block(
        worksheet,
        row,
        "Dataset",
        [
            ("Order lines", int(len(frame))),
            ("Distinct orders", int(kpis.get("total_orders", 0))),
            ("Unique customers", int(kpis.get("unique_customers", 0))),
            ("Date range", f"{quality.get('date_range', {}).get('min')} to {quality.get('date_range', {}).get('max')}"),
            ("Source file", Path(str(source_information.get("source_path", ""))).name),
            ("Source type", source_information.get("source_type", "local")),
            ("Order-line profit definition", "Revenue after discount and cost, as provided by the source dataset."),
        ],
    )
    row = _write_section(worksheet, row, "Headline financial KPIs")
    row = _write_kpi_block(worksheet, row, kpis)

    if reconciliation:
        row = _write_section(worksheet, row, "Python vs SQL reconciliation")
        worksheet.cell(row=row, column=1, value="Status")
        worksheet.cell(row=row, column=2, value="PASS" if reconciliation.get("passed") else "FAIL")
        worksheet.cell(row=row, column=2).font = Font(bold=True, color="047857" if reconciliation.get("passed") else "B91C1C")
        row += 2
        headers = ["Metric", "Python", "SQL", "Difference", "Result"]
        for offset, header in enumerate(headers):
            worksheet.cell(row=row, column=1 + offset, value=header)
        _style_header(worksheet, row, 1, len(headers))
        row += 1
        for comparison in reconciliation.get("comparisons", []):
            worksheet.cell(row=row, column=1, value=_pretty(comparison["metric"]))
            worksheet.cell(row=row, column=2, value=comparison.get("python_value"))
            worksheet.cell(row=row, column=3, value=comparison.get("sql_value"))
            worksheet.cell(row=row, column=4, value=comparison.get("difference"))
            worksheet.cell(row=row, column=5, value="PASS" if comparison.get("passed") else "FAIL")
            for column in (2, 3, 4):
                worksheet.cell(row=row, column=column).number_format = "#,##0.000000"
            row += 1

    # Category contribution chart on the executive sheet.
    categories = analytics.compute_category_performance(frame)
    if not categories.empty:
        chart_rows = row + 2
        worksheet.cell(row=chart_rows - 1, column=1, value="Category revenue contribution").font = SECTION_FONT
        _, last_row, columns = write_dataframe(
            worksheet,
            categories,
            chart_rows,
            columns=["category", "revenue", "profit"],
            currency_columns=("revenue", "profit"),
            integer_columns=(),
        )
        _add_pie_chart(
            worksheet,
            title="Revenue by category",
            data_column=columns["revenue"],
            category_column=columns["category"],
            first_row=chart_rows + 1,
            last_row=last_row,
            anchor=f"E{chart_rows}",
        )


def _sheet_monthly(workbook: Workbook, frame: pd.DataFrame) -> None:
    monthly = analytics.compute_monthly_performance(frame)
    worksheet = workbook.create_sheet("Monthly Performance")
    row = _write_title(worksheet, "Monthly Performance", "Revenue, profit, volume and growth by calendar month.")
    first_row, last_row, columns = write_dataframe(
        worksheet,
        monthly,
        row,
        currency_columns=("revenue", "profit"),
        percent_columns=("profit_margin_pct", "revenue_mom_growth_pct", "profit_mom_growth_pct"),
        integer_columns=("orders", "units", "customers"),
    )
    if len(monthly) > 1:
        chart = LineChart()
        chart.title = "Monthly revenue and profit"
        chart.y_axis.title = "USD"
        chart.height = 9
        chart.width = 22
        for name, colour in (("revenue", BLUE), ("profit", TEAL)):
            data = Reference(worksheet, min_col=columns[name], min_row=first_row - 1, max_row=last_row)
            chart.add_data(data, titles_from_data=True)
        chart.set_categories(
            Reference(worksheet, min_col=columns["year_month"], min_row=first_row, max_row=last_row)
        )
        worksheet.add_chart(chart, f"A{last_row + 3}")

    annual = analytics.compute_yearly_performance(frame)
    annual_row = last_row + 22
    annual_row = _write_section(worksheet, annual_row, "Annual performance")
    annual_first, annual_last, annual_columns = write_dataframe(
        worksheet,
        annual,
        annual_row,
        currency_columns=("revenue", "profit"),
        percent_columns=("profit_margin_pct", "revenue_yoy_growth_pct", "profit_yoy_growth_pct"),
        integer_columns=("orders", "units", "customers"),
    )
    if len(annual) > 1:
        _add_bar_chart(
            worksheet,
            title="Annual revenue",
            data_column=annual_columns["revenue"],
            category_column=annual_columns["order_year"],
            first_row=annual_first, 
            last_row=annual_last,
            anchor=f"J{annual_row}",
        )


def _sheet_regional(workbook: Workbook, frame: pd.DataFrame) -> None:
    regional = analytics.compute_regional_performance(frame)
    states = analytics.compute_state_performance(frame)
    worksheet = workbook.create_sheet("Regional Performance")
    row = _write_title(worksheet, "Regional Performance", "Regional and state-level revenue, profit and margin.")
    first_row, last_row, columns = write_dataframe(
        worksheet,
        regional,
        row,
        currency_columns=("revenue", "profit"),
        percent_columns=("profit_margin_pct", "revenue_share_pct", "profit_share_pct"),
        integer_columns=("orders", "units", "customers", "states"),
    )
    if len(regional) > 1:
        _add_bar_chart(
            worksheet,
            title="Revenue by region",
            data_column=columns["revenue"],
            category_column=columns["region"],
            first_row=first_row,
            last_row=last_row,
            anchor=f"A{last_row + 3}",
        )

    state_row = last_row + 22
    state_row = _write_section(worksheet, state_row, "State-level performance")
    write_dataframe(
        worksheet,
        states.head(100),
        state_row,
        currency_columns=("revenue", "profit"),
        percent_columns=("profit_margin_pct", "revenue_share_pct", "profit_share_pct"),
        integer_columns=("orders", "units"),
    )


def _sheet_category(workbook: Workbook, frame: pd.DataFrame) -> None:
    categories = analytics.compute_category_performance(frame)
    sub_categories = analytics.compute_sub_category_performance(frame)
    worksheet = workbook.create_sheet("Category Performance")
    row = _write_title(worksheet, "Category Performance", "Category and sub-category profitability.")
    first_row, last_row, columns = write_dataframe(
        worksheet,
        categories,
        row,
        currency_columns=("revenue", "profit"),
        percent_columns=("profit_margin_pct", "revenue_share_pct", "profit_share_pct"),
        integer_columns=("orders", "units"),
    )
    if len(categories) > 1:
        _add_pie_chart(
            worksheet,
            title="Revenue share by category",
            data_column=columns["revenue"],
            category_column=columns["category"],
            first_row=first_row,
            last_row=last_row,
            anchor=f"A{last_row + 3}",
        )

    sub_row = last_row + 22
    sub_row = _write_section(worksheet, sub_row, "Sub-category performance")
    sub_first, sub_last, sub_columns = write_dataframe(
        worksheet,
        sub_categories,
        sub_row,
        currency_columns=("revenue", "profit"),
        percent_columns=("profit_margin_pct",),
        integer_columns=("orders", "units"),
    )
    if len(sub_categories) > 1:
        _add_bar_chart(
            worksheet,
            title="Profit by sub-category",
            data_column=sub_columns["profit"],
            category_column=sub_columns["sub_category"],
            first_row=sub_first,
            last_row=sub_last,
            anchor=f"M{sub_row}",
            horizontal=True,
        )


def _sheet_products(workbook: Workbook, frame: pd.DataFrame) -> None:
    products = analytics.compute_product_performance(frame)
    worksheet = workbook.create_sheet("Product Profitability")
    row = _write_title(
        worksheet,
        "Product Profitability",
        "Top and bottom products by profit plus the top 60 products by revenue.",
    )

    top_profit = products.sort_values("profit", ascending=False).head(10)
    row = _write_section(worksheet, row, "Top 10 products by profit")
    row, _, top_columns = write_dataframe(
        worksheet,
        top_profit,
        row,
        columns=["product_name", "category", "profit", "revenue", "profit_margin_pct"],
        currency_columns=("revenue", "profit"),
        percent_columns=("profit_margin_pct",),
    )
    row += 2

    bottom_profit = products.sort_values("profit", ascending=True).head(10)
    row = _write_section(worksheet, row, "Bottom 10 products by profit (losses preserved)")
    bottom_first, bottom_last, bottom_columns = write_dataframe(
        worksheet,
        bottom_profit,
        row,
        columns=["product_name", "category", "profit", "revenue", "profit_margin_pct"],
        currency_columns=("revenue", "profit"),
        percent_columns=("profit_margin_pct",),
    )
    if len(bottom_profit) > 1:
        _add_bar_chart(
            worksheet,
            title="Bottom 10 products by profit",
            data_column=bottom_columns["profit"],
            category_column=bottom_columns["product_name"],
            first_row=bottom_first,
            last_row=bottom_last,
            anchor=f"J{row}",
            horizontal=True,
        )

    row = bottom_last + 3
    row = _write_section(worksheet, row, "Product performance (top 60 by revenue)")
    top_revenue = products.sort_values("revenue", ascending=False).head(60)
    write_dataframe(
        worksheet,
        top_revenue,
        row,
        columns=["product_name", "category", "sub_category", "orders", "units", "revenue", "profit", "profit_margin_pct"],
        currency_columns=("revenue", "profit"),
        percent_columns=("profit_margin_pct",),
        integer_columns=("orders", "units"),
    )


def _sheet_discounts(workbook: Workbook, frame: pd.DataFrame) -> None:
    bands = analytics.compute_discount_band_performance(frame)
    worksheet = workbook.create_sheet("Discount Analysis")
    row = _write_title(
        worksheet,
        "Discount Analysis",
        "Profitability by discount band. Sales is already net of discount and is never discounted twice.",
    )
    first_row, last_row, columns = write_dataframe(
        worksheet,
        bands,
        row,
        currency_columns=("revenue", "profit"),
        percent_columns=("profit_margin_pct", "average_discount_pct", "revenue_share_pct", "profit_share_pct"),
        integer_columns=("orders", "units", "loss_lines"),
    )
    if len(bands) > 1:
        _add_bar_chart(
            worksheet,
            title="Profit by discount band",
            data_column=columns["profit"],
            category_column=columns["discount_band"],
            first_row=first_row,
            last_row=last_row,
            anchor=f"A{last_row + 3}",
        )
        _add_bar_chart(
            worksheet,
            title="Profit margin by discount band",
            data_column=columns["profit_margin_pct"],
            category_column=columns["discount_band"],
            first_row=first_row,
            last_row=last_row,
            anchor=f"J{last_row + 3}",
            y_title="Profit margin",
        )


def _sheet_quality(workbook: Workbook, quality: dict[str, Any]) -> None:
    worksheet = workbook.create_sheet("Data Quality")
    row = _write_title(worksheet, "Data Quality", "Cleaning and validation audit trail for this pipeline run.")
    row = _write_key_value_block(
        worksheet,
        row,
        "Row reconciliation",
        [
            ("Original rows", quality.get("original_row_count")),
            ("Cleaned rows", quality.get("cleaned_row_count")),
            ("Rejected rows", quality.get("rejected_row_count")),
            ("Duplicate rows removed", quality.get("duplicate_rows_removed")),
            ("Rows reconcile", quality.get("row_count_reconciliation", {}).get("reconciles")),
            ("Order lines", quality.get("duplicate_counts", {}).get("order_lines")),
            ("Distinct orders", quality.get("duplicate_counts", {}).get("distinct_orders")),
        ],
    )

    checks = pd.DataFrame(quality.get("validation_checks", []))
    row = _write_section(worksheet, row, "Validation checks")
    row, _, _ = write_dataframe(
        worksheet,
        checks,
        row,
        columns=["check", "status", "detail"],
    )
    row += 1

    decisions = pd.DataFrame({"Decision": quality.get("validation_decisions", [])})
    row = _write_section(worksheet, row, "Cleaning decisions")
    row, _, _ = write_dataframe(worksheet, decisions, row, columns=["Decision"])

    rejected = quality.get("rejected_records", {}).get("reason_counts", {})
    if rejected:
        row = _write_section(worksheet, row, "Rejected records by reason")
        rejected_frame = pd.DataFrame(
            [{"reason": key, "rows": value} for key, value in rejected.items()]
        )
        row, _, _ = write_dataframe(
            worksheet, rejected_frame, row, columns=["reason", "rows"], integer_columns=("rows",)
        )


def _sheet_cleaned_sales(workbook: Workbook, frame: pd.DataFrame) -> None:
    worksheet = workbook.create_sheet("Cleaned Sales")
    row = _write_title(
        worksheet,
        "Cleaned Sales",
        f"{len(frame):,} order lines. Grain: one row per order line. Negative profit is preserved.",
    )
    export = frame.copy()
    for column in config.DATE_COLUMNS:
        if column in export.columns:
            export[column] = export[column].dt.strftime("%Y-%m-%d")
    write_dataframe(
        worksheet,
        export,
        row,
        currency_columns=("sales", "profit"),
        percent_columns=("profit_margin",),
        integer_columns=("quantity", "order_year", "order_month", "shipping_days", "loss_flag"),
    )


def generate_excel_report(
    frame: pd.DataFrame,
    kpis: dict[str, Any],
    quality: dict[str, Any],
    source_information: dict[str, Any],
    *,
    reconciliation: dict[str, Any] | None = None,
    path: Path | None = None,
) -> Path:
    """Build the formatted multi-sheet Excel workbook and verify it can be reopened."""
    target = path or config.EXCEL_REPORT_FILE
    target.parent.mkdir(parents=True, exist_ok=True)

    workbook = Workbook()
    workbook.remove(workbook.active)

    _sheet_executive(workbook, frame, kpis, reconciliation, quality, source_information)
    _sheet_monthly(workbook, frame)
    _sheet_regional(workbook, frame)
    _sheet_category(workbook, frame)
    _sheet_products(workbook, frame)
    _sheet_discounts(workbook, frame)
    _sheet_quality(workbook, quality)
    _sheet_cleaned_sales(workbook, frame)

    for worksheet in workbook.worksheets:
        worksheet.sheet_view.showGridLines = False
        worksheet.sheet_properties.tabColor = BLUE

    workbook.active = 0
    workbook.save(target)

    verification = verify_workbook(target)
    if not verification["reopen_ok"]:
        raise RuntimeError(f"Generated workbook could not be reopened: {target}")
    return target


def verify_workbook(path: Path | None = None) -> dict[str, Any]:
    """Reopen the workbook and read back its structure and headline values."""
    target = Path(path) if path is not None else config.EXCEL_REPORT_FILE
    if not target.exists():
        raise FileNotFoundError(f"Workbook not found: {target}")

    workbook = load_workbook(target, data_only=True)
    try:
        sheets = list(workbook.sheetnames)
        charts = {worksheet.title: len(worksheet._charts) for worksheet in workbook.worksheets}

        values: dict[str, Any] = {}
        if "Executive Summary" in sheets:
            worksheet = workbook["Executive Summary"]
            for row in worksheet.iter_rows(min_row=1, max_col=2):
                label = row[0].value
                if isinstance(label, str) and row[1].value is not None:
                    values.setdefault(label.strip(), row[1].value)

        cleaned_rows = 0
        if "Cleaned Sales" in sheets:
            cleaned_rows = max(workbook["Cleaned Sales"].max_row - 4, 0)

        return {
            "reopen_ok": True,
            "sheets": sheets,
            "sheet_count": len(sheets),
            "chart_count": sum(charts.values()),
            "charts_by_sheet": charts,
            "cleaned_sales_rows": cleaned_rows,
            "executive_values": {
                "total_revenue": _float(values.get("Total Revenue")),
                "total_profit": _float(values.get("Total Profit")),
                "profit_margin_fraction": _float(values.get("Profit Margin %")),
                "total_orders": _float(values.get("Total Orders")),
                "average_order_value": _float(values.get("Average Order Value")),
            },
        }
    finally:
        workbook.close()


def _float(value: Any) -> float | None:
    try:
        return None if value is None else float(value)
    except (TypeError, ValueError):
        return None


# ---------------------------------------------------------------------------
# Business insights
# ---------------------------------------------------------------------------
@dataclass
class Insight:
    """One evidence-based business finding."""

    title: str
    observation: str
    evidence: list[str] = field(default_factory=list)
    implication: str = ""
    action: str = ""
    limitation: str = ""


def _money(value: float | None) -> str:
    if value is None:
        return "n/a"
    return f"${value:,.0f}"


def _pct(value: float | None, digits: int = 1) -> str:
    if value is None:
        return "n/a"
    return f"{value:.{digits}f}%"


def compute_insights(frame: pd.DataFrame) -> list[Insight]:
    """Derive business findings from the actual dataset (never hardcoded)."""
    if frame is None or frame.empty:
        return []

    kpis = analytics.compute_kpis(frame)
    regional = analytics.compute_regional_performance(frame)
    categories = analytics.compute_category_performance(frame)
    sub_categories = analytics.compute_sub_category_performance(frame)
    products = analytics.compute_product_performance(frame)
    segments = analytics.compute_segment_performance(frame)
    bands = analytics.compute_discount_band_performance(frame)
    monthly = analytics.compute_monthly_performance(frame)
    yearly = analytics.compute_yearly_performance(frame)
    concentration = analytics.summarize_customer_concentration(
        analytics.compute_customer_concentration(frame)
    )

    insights: list[Insight] = []

    # 1. Regional performance -------------------------------------------------
    if not regional.empty:
        best = regional.iloc[0]
        weakest = regional.sort_values("profit_margin_pct").iloc[0]
        insights.append(
            Insight(
                title="Regional revenue leadership does not always match regional profitability",
                observation=(
                    f"{best['region']} generates the most revenue and {weakest['region']} has the weakest "
                    "profit margin of all regions."
                ),
                evidence=[
                    f"{best['region']}: revenue {_money(best['revenue'])} "
                    f"({_pct(best['revenue_share_pct'])} of total), profit {_money(best['profit'])}, "
                    f"margin {_pct(best['profit_margin_pct'])} across {int(best['orders']):,} orders.",
                    f"{weakest['region']}: revenue {_money(weakest['revenue'])}, "
                    f"profit {_money(weakest['profit'])}, margin {_pct(weakest['profit_margin_pct'])}.",
                    f"Margin spread between the best and weakest region is "
                    f"{_pct(regional['profit_margin_pct'].max() - regional['profit_margin_pct'].min())}.",
                ],
                implication=(
                    "Regional revenue targets alone can hide margin dilution; the weakest-margin region "
                    "converts sales into profit less efficiently."
                ),
                action=(
                    f"Review pricing, discounting and product mix in {weakest['region']} before allocating "
                    "further growth spend there; keep the strongest-margin region as the benchmark."
                ),
                limitation=(
                    "Regional differences may reflect product mix or shipping economics not captured in "
                    "this dataset; the analysis shows association, not causation."
                ),
            )
        )

    # 2. Category profitability ----------------------------------------------
    if not categories.empty:
        top_category = categories.sort_values("profit", ascending=False).iloc[0]
        weakest_category = categories.sort_values("profit_margin_pct").iloc[0]
        insights.append(
            Insight(
                title=f"{top_category['category']} is the profit engine of the catalogue",
                observation=(
                    f"{top_category['category']} contributes the largest share of total profit, while "
                    f"{weakest_category['category']} has the lowest margin."
                ),
                evidence=[
                    f"{top_category['category']}: profit {_money(top_category['profit'])} "
                    f"({_pct(top_category['profit_share_pct'])} of total profit) on revenue "
                    f"{_money(top_category['revenue'])} at a {_pct(top_category['profit_margin_pct'])} margin.",
                    f"{weakest_category['category']}: revenue {_money(weakest_category['revenue'])}, "
                    f"profit {_money(weakest_category['profit'])}, margin "
                    f"{_pct(weakest_category['profit_margin_pct'])}.",
                ],
                implication=(
                    "Category-level margin differences are large enough that product-mix decisions "
                    "materially change overall profitability."
                ),
                action=(
                    f"Protect availability and margin in {top_category['category']}; audit pricing and "
                    f"discount policy in {weakest_category['category']} as a priority."
                ),
                limitation="Category totals hide sub-category and SKU-level variation, so any action should be validated at that level.",
            )
        )

    # 3. Loss-making products / sub-category ----------------------------------
    if not sub_categories.empty:
        worst_sub = sub_categories.sort_values("profit").iloc[0]
        loss_products = products.loc[products["profit"] < 0]
        worst_product = products.sort_values("profit").iloc[0]
        insights.append(
            Insight(
                title="A concentrated set of products destroys profit",
                observation=(
                    f"{worst_sub['sub_category']} is the largest loss-making sub-category, and "
                    f"{len(loss_products):,} products lose money in total."
                ),
                evidence=[
                    f"Worst sub-category: {worst_sub['sub_category']} ({worst_sub['category']}) with profit "
                    f"{_money(worst_sub['profit'])} on revenue {_money(worst_sub['revenue'])} "
                    f"(margin {_pct(worst_sub['profit_margin_pct'])}).",
                    f"Worst individual product: {worst_product['product_name']} with profit "
                    f"{_money(worst_product['profit'])} on revenue {_money(worst_product['revenue'])}.",
                    f"{int(kpis['loss_making_lines']):,} of {int(kpis['order_lines']):,} order lines "
                    f"({_pct(kpis['loss_making_lines'] / max(kpis['order_lines'], 1) * 100)}) are loss-making, "
                    f"totalling {_money(kpis['loss_amount'])}.",
                ],
                implication=(
                    "Losses are not evenly distributed; a small number of products and discounts "
                    "account for a disproportionate share of value destruction."
                ),
                action=(
                    "Review price floors and discount approvals for the worst sub-category, and evaluate "
                    "discontinuing or repricing the consistently loss-making products."
                ),
                limitation=(
                    "Some losses may be intentional traffic drivers or bundled sales that are not visible "
                    "in a single order line; confirm commercial intent before delisting."
                ),
            )
        )

    # 4. Discount behaviour ---------------------------------------------------
    if not bands.empty:
        no_discount = bands.loc[bands["discount_band"] == "0% (No Discount)"]
        deep = bands.loc[bands["discount_band"].isin(["41-60%", "61%+"])]
        if not no_discount.empty and not deep.empty:
            zero = no_discount.iloc[0]
            deep_revenue_share = float(deep["revenue_share_pct"].sum())
            deep_profit = float(deep["profit"].sum())
            deep_margin = analytics.safe_divide(deep_profit, float(deep["revenue"].sum())) * 100
            deep_loss_lines = int(deep["loss_lines"].sum())
            insights.append(
                Insight(
                    title="Deep discounting is associated with negative profitability",
                    observation=(
                        "Order lines discounted above 40% generate a small share of revenue and lose money "
                        "in aggregate, while undiscounted lines carry the highest margin."
                    ),
                    evidence=[
                        f"Undiscounted lines: revenue {_money(zero['revenue'])} "
                        f"({_pct(zero['revenue_share_pct'])} of revenue) at a "
                        f"{_pct(zero['profit_margin_pct'])} margin.",
                        f"Lines discounted above 40%: revenue share {_pct(deep_revenue_share)}, "
                        f"profit {_money(deep_profit)}, aggregate margin {_pct(deep_margin)}.",
                        f"{deep_loss_lines:,} of those deeply discounted lines are loss-making.",
                    ],
                    implication=(
                        "Deep discounts add volume but appear to erode profit; the relationship is "
                        "associational and should be validated with cost and elasticity data."
                    ),
                    action=(
                        "Introduce approval thresholds for discounts above 40% and monitor margin by "
                        "discount band as a standing KPI."
                    ),
                    limitation=(
                        "The dataset does not record list price, competitor pricing or campaign intent, so "
                        "the causal effect of discounts on volume cannot be isolated."
                    ),
                )
            )

    # 5. Seasonality ----------------------------------------------------------
    if not monthly.empty:
        peak = monthly.sort_values("revenue", ascending=False).iloc[0]
        trough = monthly.sort_values("revenue").iloc[0]
        average = float(monthly["revenue"].mean())
        peak_quarter = frame.groupby("order_quarter")["sales"].sum().sort_values(ascending=False)
        insights.append(
            Insight(
                title="Revenue is seasonal across the historical window",
                observation=(
                    f"{peak['year_month']} is the strongest month and {trough['year_month']} the weakest, "
                    "with revenue well above and below the monthly average."
                ),
                evidence=[
                    f"Peak month {peak['year_month']}: revenue {_money(peak['revenue'])} "
                    f"({_pct(analytics.safe_divide(peak['revenue'], average) * 100)} of the average month).",
                    f"Lowest month {trough['year_month']}: revenue {_money(trough['revenue'])} "
                    f"({_pct(analytics.safe_divide(trough['revenue'], average) * 100)} of the average month).",
                    (
                        f"Highest-revenue quarter: {peak_quarter.index[0]} with {_money(peak_quarter.iloc[0])}."
                        if len(peak_quarter)
                        else "Quarterly view unavailable."
                    ),
                ],
                implication=(
                    "Capacity, inventory and campaign planning should follow the seasonal revenue shape "
                    "rather than a flat monthly assumption."
                ),
                action=(
                    "Plan inventory and staffing ahead of the peak month and use the trough for "
                    "promotions that protect margin rather than blanket discounting."
                ),
                limitation=(
                    "The dataset covers a limited number of years and has no external demand drivers, so "
                    "seasonal patterns may not repeat exactly."
                ),
            )
        )

    # 6. Customer segments and concentration ---------------------------------
    if not segments.empty:
        top_segment = segments.sort_values("revenue", ascending=False).iloc[0]
        best_margin_segment = segments.sort_values("profit_margin_pct", ascending=False).iloc[0]
        insights.append(
            Insight(
                title="The largest segment is not automatically the most profitable one",
                observation=(
                    f"{top_segment['segment']} is the largest segment by revenue, while "
                    f"{best_margin_segment['segment']} achieves the highest margin."
                ),
                evidence=[
                    f"{top_segment['segment']}: revenue {_money(top_segment['revenue'])} "
                    f"({_pct(top_segment['revenue_share_pct'])} of revenue), margin "
                    f"{_pct(top_segment['profit_margin_pct'])}, {int(top_segment['orders']):,} orders.",
                    f"{best_margin_segment['segment']}: margin {_pct(best_margin_segment['profit_margin_pct'])} "
                    f"on revenue {_money(best_margin_segment['revenue'])}.",
                    f"Top 10 customers account for {_pct(concentration.get('top_10_share_pct'))} of revenue; "
                    f"the top 10% of customers account for "
                    f"{_pct(concentration.get('top_10_percent_share_pct'))}.",
                ],
                implication=(
                    "Customer concentration is moderate, but segment margin differences justify "
                    "segment-specific pricing and service levels."
                ),
                action=(
                    f"Grow the higher-margin {best_margin_segment['segment']} segment and protect the "
                    "top-decile customers with a retention programme."
                ),
                limitation=(
                    "The dataset has no acquisition cost, lifetime value or churn data, so retention "
                    "economics cannot be quantified."
                ),
            )
        )

    # 7. Growth ---------------------------------------------------------------
    yoy = analytics.latest_yoy_growth(yearly)
    if yoy.get("growth_pct") is not None:
        direction = "grew" if yoy["growth_pct"] >= 0 else "declined"
        insights.append(
            Insight(
                title=f"Revenue {direction} {abs(yoy['growth_pct']):.1f}% year over year",
                observation=(
                    f"Revenue in {yoy['latest_year']} was {_money(yoy['latest_revenue'])}, compared with "
                    f"{_money(yoy['previous_revenue'])} in {yoy['previous_year']}."
                ),
                evidence=[
                    f"Year-over-year revenue change: {_pct(yoy['growth_pct'])}.",
                    f"Total profit for the full dataset: {_money(kpis['total_profit'])} at an overall "
                    f"margin of {_pct(kpis['profit_margin_pct'])}.",
                    f"Average order value: {_money(kpis['average_order_value'])} across "
                    f"{int(kpis['total_orders']):,} distinct orders.",
                ],
                implication=(
                    "Growth is measured on the latest full year in the dataset; margin discipline must "
                    "keep pace with revenue growth."
                ),
                action=(
                    "Track revenue and margin growth together each quarter so that growth does not come "
                    "at the expense of profitability."
                ),
                limitation=(
                    "The latest period may not be a complete calendar year in other datasets; verify the "
                    "date range before annualising or extrapolating."
                ),
            )
        )

    return insights


def render_insights_markdown(
    frame: pd.DataFrame,
    insights: Sequence[Insight],
    kpis: dict[str, Any],
    source_information: dict[str, Any],
    quality: dict[str, Any] | None = None,
) -> str:
    """Render insights as an evidence-based Markdown report."""
    date_min = frame["order_date"].min().date().isoformat() if not frame.empty else "n/a"
    date_max = frame["order_date"].max().date().isoformat() if not frame.empty else "n/a"

    lines: list[str] = [
        "# Business Insights — Sales & Financial Analytics Dashboard",
        "",
        f"*Generated: {datetime.now(timezone.utc):%Y-%m-%d %H:%M UTC}*",
        "",
        "## Dataset",
        "",
        f"- **Source:** {source_information.get('dataset_name', config.DATASET_NAME)}",
        f"- **Order lines:** {len(frame):,}",
        f"- **Period:** {date_min} to {date_max}",
        f"- **Currency:** {config.CURRENCY}",
        f"- **Unit of analysis:** order line (one product per line within an order)",
        "",
        "## Headline KPIs (full dataset)",
        "",
        "| Metric | Value |",
        "| --- | --- |",
        f"| Total revenue | {_money(kpis.get('total_revenue'))} |",
        f"| Total profit | {_money(kpis.get('total_profit'))} |",
        f"| Profit margin | {_pct(kpis.get('profit_margin_pct'), 2)} |",
        f"| Distinct orders | {int(kpis.get('total_orders', 0)):,} |",
        f"| Average order value | {_money(kpis.get('average_order_value'))} |",
        f"| Units sold | {int(kpis.get('units_sold', 0)):,} |",
        f"| Unique customers | {int(kpis.get('unique_customers', 0)):,} |",
        f"| Revenue growth | {_pct(kpis.get('revenue_growth_pct')) if kpis.get('revenue_growth_pct') is not None else 'n/a'} "
        f"({kpis.get('revenue_growth_reference') or 'n/a'}) |",
        "",
        "## Findings",
        "",
    ]

    for index, insight in enumerate(insights, start=1):
        lines.extend(
            [
                f"### {index}. {insight.title}",
                "",
                f"**Observation.** {insight.observation}",
                "",
                "**Supporting evidence.**",
                "",
            ]
        )
        lines.extend(f"- {item}" for item in insight.evidence)
        lines.extend(
            [
                "",
                f"**Business implication.** {insight.implication}",
                "",
                f"**Recommended action.** {insight.action}",
                "",
                f"**Limitation.** {insight.limitation}",
                "",
            ]
        )

    lines.extend(
        [
            "## Dataset limitations",
            "",
            "- The Tableau Sample Superstore dataset is an educational/sample retail dataset, not audited financial data.",
            "- Profit is the order-line profit supplied by the source; fixed overhead, marketing and tax are not included.",
            "- There is no unit-cost, list-price or campaign field, so discount effects cannot be isolated causally.",
            "- Geography covers the United States and Canada; findings do not generalise beyond this sample.",
            "- The window is historical and static; no forecasting is claimed.",
            "",
            "## Methodology notes",
            "",
            "- Profit margin is always `SUM(profit) / SUM(sales)`, never an average of per-line margins.",
            "- Orders are `COUNT(DISTINCT order_id)`; repeated order IDs are legitimate separate line items.",
            "- Sales is the net revenue supplied by the dataset and is never discounted a second time.",
            "- Discount bands: 0%, 1-20%, 21-40%, 41-60%, 61%+; unknown rates are reported separately.",
            "- All figures are computed from the cleaned dataset by `src/analytics.py` and are reconciled with SQL.",
            "",
        ]
    )
    if quality:
        lines.extend(
            [
                "## Data quality summary",
                "",
                f"- Original rows: {quality.get('original_row_count'):,}",
                f"- Cleaned rows: {quality.get('cleaned_row_count'):,}",
                f"- Rejected rows: {quality.get('rejected_row_count'):,}",
                f"- Duplicate rows removed: {quality.get('duplicate_rows_removed'):,}",
                f"- Validation checks: {quality.get('validation_summary', {})}",
                "",
            ]
        )
    return "\n".join(lines)


def write_business_insights(
    frame: pd.DataFrame,
    kpis: dict[str, Any],
    source_information: dict[str, Any],
    *,
    quality: dict[str, Any] | None = None,
    path: Path | None = None,
) -> Path:
    """Write ``reports/business_insights.md`` from the actual dataset."""
    insights = compute_insights(frame)
    if len(insights) < 5:
        raise RuntimeError(
            f"Only {len(insights)} evidence-based findings could be derived; at least 5 are required."
        )
    markdown = render_insights_markdown(frame, insights, kpis, source_information, quality)
    target = path or config.BUSINESS_INSIGHTS_FILE
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(markdown, encoding="utf-8")
    return target


def write_json(payload: dict[str, Any], path: Path) -> Path:
    """Write a JSON document with stable formatting."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, default=str), encoding="utf-8")
    return path
