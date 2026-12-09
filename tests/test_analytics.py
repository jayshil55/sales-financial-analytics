"""Financial analytics tests with hand-computed expectations."""

from __future__ import annotations

import math

import pandas as pd
import pytest

from src import analytics


def test_revenue_and_profit_totals(kpis: dict) -> None:
    assert kpis["total_revenue"] == pytest.approx(5600.0)
    assert kpis["total_profit"] == pytest.approx(900.0)
    assert kpis["units_sold"] == 16
    assert kpis["order_lines"] == 8


def test_distinct_orders_and_average_order_value(kpis: dict) -> None:
    assert kpis["total_orders"] == 7
    assert kpis["average_order_value"] == pytest.approx(5600.0 / 7)
    assert kpis["unique_customers"] == 5


def test_profit_margin_uses_totals_not_mean_of_line_margins(cleaned: pd.DataFrame, kpis: dict) -> None:
    expected = 900.0 / 5600.0 * 100.0
    assert kpis["profit_margin_pct"] == pytest.approx(expected)
    mean_of_margins = cleaned["profit_margin"].mean()
    assert not math.isclose(expected, mean_of_margins, rel_tol=1e-6)


def test_safe_divide_zero_denominator() -> None:
    assert analytics.safe_divide(10.0, 0.0) == 0.0
    assert analytics.safe_divide(None, 10.0) == 0.0
    assert analytics.safe_divide(10.0, None) == 0.0
    assert analytics.safe_divide(10.0, 4.0) == pytest.approx(2.5)


def test_growth_pct_handles_undefined_periods() -> None:
    assert analytics.growth_pct(120.0, 100.0) == pytest.approx(20.0)
    assert analytics.growth_pct(80.0, 100.0) == pytest.approx(-20.0)
    assert analytics.growth_pct(100.0, 0.0) is None
    assert analytics.growth_pct(100.0, None) is None


def test_zero_revenue_dataset_kpis() -> None:
    frame = pd.DataFrame(
        {
            "order_id": ["O-1", "O-1"],
            "customer_id": ["C-1", "C-1"],
            "sales": [0.0, 0.0],
            "profit": [0.0, 0.0],
            "quantity": [1, 1],
            "order_date": [pd.Timestamp("2023-01-01")] * 2,
        }
    )
    kpis = analytics.compute_kpis(frame)
    assert kpis["total_revenue"] == 0.0
    assert kpis["profit_margin_pct"] == 0.0
    assert kpis["average_order_value"] == 0.0
    assert kpis["total_orders"] == 1


def test_empty_dataset_is_handled(cleaned: pd.DataFrame) -> None:
    empty = cleaned.iloc[0:0]
    kpis = analytics.compute_kpis(empty)
    assert kpis["total_revenue"] == 0.0
    assert kpis["total_orders"] == 0
    assert kpis["profit_margin_pct"] == 0.0
    assert kpis["revenue_growth_pct"] is None
    assert analytics.compute_monthly_performance(empty).empty
    assert analytics.compute_regional_performance(empty).empty
    assert analytics.compute_category_performance(empty).empty
    assert analytics.compute_discount_band_performance(empty).empty


def test_monthly_performance(cleaned: pd.DataFrame) -> None:
    monthly = analytics.compute_monthly_performance(cleaned)
    assert len(monthly) == 7
    assert list(monthly["year_month"]) == [
        "2023-01",
        "2023-02",
        "2023-03",
        "2023-05",
        "2023-10",
        "2023-11",
        "2023-12",
    ]
    january = monthly.loc[monthly["year_month"] == "2023-01"].iloc[0]
    assert january["revenue"] == pytest.approx(1500.0)
    assert january["profit"] == pytest.approx(150.0)
    assert january["orders"] == 1
    assert monthly["revenue"].sum() == pytest.approx(5600.0)
    assert pd.isna(monthly["revenue_mom_growth_pct"].iloc[0])
    assert monthly["revenue_mom_growth_pct"].iloc[1] == pytest.approx((2000 - 1500) / 1500 * 100)


def test_yearly_performance_single_year_has_no_growth(cleaned: pd.DataFrame) -> None:
    yearly = analytics.compute_yearly_performance(cleaned)
    assert len(yearly) == 1
    assert yearly["revenue"].iloc[0] == pytest.approx(5600.0)
    assert pd.isna(yearly["revenue_yoy_growth_pct"].iloc[0])
    assert analytics.latest_yoy_growth(yearly)["growth_pct"] is None


def test_latest_yoy_growth_with_two_years(cleaned: pd.DataFrame) -> None:
    second_year = cleaned.copy()
    second_year["order_year"] = 2024
    second_year["sales"] = second_year["sales"] * 1.25
    combined = pd.concat([cleaned, second_year], ignore_index=True)
    yearly = analytics.compute_yearly_performance(combined)
    growth = analytics.latest_yoy_growth(yearly)
    assert growth["latest_year"] == 2024
    assert growth["previous_year"] == 2023
    assert growth["growth_pct"] == pytest.approx(25.0)


def test_category_performance(cleaned: pd.DataFrame) -> None:
    categories = analytics.compute_category_performance(cleaned).set_index("category")
    assert categories.loc["Technology", "revenue"] == pytest.approx(2000.0)
    assert categories.loc["Furniture", "revenue"] == pytest.approx(2700.0)
    assert categories.loc["Furniture", "profit"] == pytest.approx(350.0)
    assert categories.loc["Office Supplies", "profit"] == pytest.approx(150.0)
    assert categories["revenue"].sum() == pytest.approx(5600.0)
    assert categories["revenue_share_pct"].sum() == pytest.approx(100.0)


def test_regional_performance(cleaned: pd.DataFrame) -> None:
    regional = analytics.compute_regional_performance(cleaned).set_index("region")
    assert regional.loc["Central", "revenue"] == pytest.approx(2500.0)
    assert regional.loc["Central", "profit"] == pytest.approx(290.0)
    assert regional.loc["East", "revenue"] == pytest.approx(2800.0)
    assert regional.loc["West", "revenue"] == pytest.approx(300.0)
    assert regional["revenue"].sum() == pytest.approx(5600.0)


def test_segment_performance(cleaned: pd.DataFrame) -> None:
    segments = analytics.compute_segment_performance(cleaned).set_index("segment")
    assert segments.loc["Consumer", "revenue"] == pytest.approx(2700.0)
    assert segments.loc["Corporate", "revenue"] == pytest.approx(2000.0)
    assert segments.loc["Home Office", "revenue"] == pytest.approx(900.0)


def test_discount_band_performance(cleaned: pd.DataFrame) -> None:
    bands = analytics.compute_discount_band_performance(cleaned).set_index("discount_band")
    assert bands.loc["0% (No Discount)", "revenue"] == pytest.approx(1700.0)
    assert bands.loc["1-20%", "revenue"] == pytest.approx(2500.0)
    assert bands.loc["1-20%", "profit"] == pytest.approx(350.0)
    assert bands.loc["21-40%", "revenue"] == pytest.approx(600.0)
    assert bands.loc["Unknown", "revenue"] == pytest.approx(800.0)
    assert bands["revenue"].sum() == pytest.approx(5600.0)
    assert bands["profit"].sum() == pytest.approx(900.0)


def test_loss_making_products(cleaned: pd.DataFrame) -> None:
    losses = analytics.compute_loss_making_products(cleaned)
    assert len(losses) == 1
    assert losses.iloc[0]["product_name"] == "Table A"
    assert losses.iloc[0]["profit"] == pytest.approx(-50.0)


def test_customer_concentration(cleaned: pd.DataFrame) -> None:
    concentration = analytics.compute_customer_concentration(cleaned)
    assert len(concentration) == 5
    assert concentration.iloc[0]["customer_id"] == "C-2"
    assert concentration.iloc[0]["revenue"] == pytest.approx(2000.0)
    assert concentration["cumulative_share_pct"].iloc[-1] == pytest.approx(100.0)
    summary = analytics.summarize_customer_concentration(concentration)
    assert summary["customers"] == 5
    assert summary["top_10_share_pct"] == pytest.approx(100.0)


def test_reconciliation_detects_mismatch(kpis: dict) -> None:
    from src.database import QueryResult

    def result(name: str, **row: float) -> QueryResult:
        return QueryResult(name=name, description="", rows=[row], columns=list(row))

    matched = {
        "total_revenue": result("total_revenue", total_revenue=5600.0),
        "total_profit": result("total_profit", total_profit=900.0),
        "overall_profit_margin": result("overall_profit_margin", profit_margin_pct=900 / 5600 * 100),
        "distinct_orders": result("distinct_orders", total_orders=7),
        "average_order_value": result("average_order_value", average_order_value=5600 / 7),
        "units_sold": result("units_sold", units_sold=16, unique_customers=5),
    }
    assert analytics.reconcile_kpis(kpis, matched)["passed"] is True

    mismatched = dict(matched)
    mismatched["total_revenue"] = result("total_revenue", total_revenue=5601.0)
    reconciliation = analytics.reconcile_kpis(kpis, mismatched)
    assert reconciliation["passed"] is False
    assert "total_revenue" in reconciliation["failed_metrics"]
