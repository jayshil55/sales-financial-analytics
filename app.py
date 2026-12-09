"""Streamlit dashboard for the Sales & Financial Analytics project.

Run with:  python -m streamlit run app.py
"""

from __future__ import annotations

import sys
from datetime import date
from pathlib import Path
from typing import Any, Sequence

import pandas as pd
import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src import analytics, clean_data, config, reporting  # noqa: E402
from src import visualization as viz  # noqa: E402

st.set_page_config(
    page_title="Sales & Financial Analytics",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

PAGES = (
    "Executive Overview",
    "Product Analytics",
    "Financial Analytics",
    "Customer & Regional Analytics",
    "Business Insights & Data Explorer",
)

THEME_CSS = """
<style>
    .block-container {padding-top: 2.2rem; padding-bottom: 3rem; max-width: 1500px;}
    h1, h2, h3, h4 {color: #0B1F3A; font-family: Inter, Segoe UI, Helvetica, Arial, sans-serif;}
    .hero {
        background: linear-gradient(100deg, #0B1F3A 0%, #1F6FEB 72%, #14B8A6 100%);
        color: #FFFFFF; padding: 22px 30px; border-radius: 14px; margin-bottom: 18px;
        box-shadow: 0 6px 18px rgba(11, 31, 58, 0.18);
    }
    .hero h1 {color: #FFFFFF; font-size: 1.75rem; margin: 0 0 4px 0;}
    .hero p {color: #DCE9FF; margin: 0; font-size: 0.92rem;}
    div[data-testid="stMetric"] {
        background: #F8FAFC; border: 1px solid #E2E8F0; border-radius: 10px;
        padding: 12px 16px;
    }
    div[data-testid="stMetricLabel"] p {font-size: 0.78rem; color: #475569; font-weight: 600;}
    div[data-testid="stMetricValue"] {font-size: 1.45rem; color: #0B1F3A;}
    .section-note {color: #64748B; font-size: 0.84rem; margin: -4px 0 10px 0;}
    .badge {
        display: inline-block; background: #DBEAFE; color: #1E3A8A; border-radius: 999px;
        padding: 2px 10px; font-size: 0.75rem; font-weight: 600; margin-right: 6px;
    }
    .badge-teal {background: #CCFBF1; color: #0F766E;}
    .badge-red {background: #FEE2E2; color: #B91C1C;}
    section[data-testid="stSidebar"] {background: #F8FAFC;}
</style>
"""


# ---------------------------------------------------------------------------
# Data access
# ---------------------------------------------------------------------------
@st.cache_data(show_spinner="Loading cleaned dataset…", max_entries=4)
def load_dataset(path_str: str, modified_ns: int) -> pd.DataFrame:
    """Load cleaned data, keyed on file path and modification time (no stale cache)."""
    return clean_data.load_cleaned_data(Path(path_str))


@st.cache_data(show_spinner=False, max_entries=2)
def load_insights(path_str: str, modified_ns: int) -> list[dict[str, Any]]:
    """Compute full-dataset business findings once per dataset version."""
    frame = clean_data.load_cleaned_data(Path(path_str))
    return [
        {
            "title": insight.title,
            "observation": insight.observation,
            "evidence": insight.evidence,
            "implication": insight.implication,
            "action": insight.action,
            "limitation": insight.limitation,
        }
        for insight in reporting.compute_insights(frame)
    ]


def money(value: float | None, decimals: int = 0) -> str:
    if value is None:
        return "n/a"
    return f"${value:,.{decimals}f}"


def pct(value: float | None, decimals: int = 1) -> str:
    if value is None:
        return "n/a"
    return f"{value:,.{decimals}f}%"


def render_hero(title: str, subtitle: str) -> None:
    st.markdown(
        f'<div class="hero"><h1>{title}</h1><p>{subtitle}</p></div>',
        unsafe_allow_html=True,
    )


_CHART_COUNTER: list[int] = [0]


def show_figure(figure: Any) -> None:
    """Render a Plotly chart with a unique key.

    Streamlit derives element IDs from chart content, so two identical figures
    (for example two empty-state placeholders) would collide without a key.
    """
    _CHART_COUNTER[0] += 1
    st.plotly_chart(
        figure,
        width="stretch",
        config={"displayModeBar": False},
        key=f"chart_{_CHART_COUNTER[0]}",
    )


def format_for_display(
    frame: pd.DataFrame,
    *,
    currency_columns: Sequence[str] = (),
    percent_columns: Sequence[str] = (),
    integer_columns: Sequence[str] = (),
    rename: dict[str, str] | None = None,
) -> pd.DataFrame:
    """Return a display copy with human-readable formatted values."""
    view = frame.copy()
    for column in currency_columns:
        if column in view.columns:
            view[column] = view[column].map(lambda value: "" if pd.isna(value) else f"${value:,.2f}")
    for column in percent_columns:
        if column in view.columns:
            view[column] = view[column].map(lambda value: "" if pd.isna(value) else f"{value:,.1f}%")
    for column in integer_columns:
        if column in view.columns:
            view[column] = view[column].map(lambda value: "" if pd.isna(value) else f"{int(value):,}")
    if rename:
        view = view.rename(columns={k: v for k, v in rename.items() if k in view.columns})
    return view


def kpi_cards(kpis: dict[str, Any]) -> None:
    """Render the headline KPI block for the current filter selection."""
    first = st.columns(4)
    first[0].metric("Total Revenue", money(kpis["total_revenue"]), help="Sum of net sales in USD.")
    first[1].metric("Total Profit", money(kpis["total_profit"]), help="Sum of order-line profit in USD.")
    first[2].metric("Profit Margin", pct(kpis["profit_margin_pct"], 2), help="Total profit / total revenue.")
    first[3].metric("Total Orders", f"{kpis['total_orders']:,}", help="Distinct order IDs.")

    second = st.columns(4)
    second[0].metric("Average Order Value", money(kpis["average_order_value"]), help="Revenue / distinct orders.")
    second[1].metric("Units Sold", f"{kpis['units_sold']:,}")
    second[2].metric("Unique Customers", f"{kpis['unique_customers']:,}")
    growth = kpis.get("revenue_growth_pct")
    second[3].metric(
        "Revenue Growth (YoY)",
        "n/a" if growth is None else pct(growth),
        help=f"Latest full year vs prior year ({kpis.get('revenue_growth_reference') or 'n/a'}).",
    )

    if kpis["total_profit"] < 0:
        st.markdown(
            f'<span class="badge badge-red">Loss-making selection</span>'
            f'<span class="section-note">Profit is negative for this filter: '
            f'{money(kpis["total_profit"])} across {kpis["loss_making_lines"]:,} loss-making order lines.</span>',
            unsafe_allow_html=True,
        )
    elif kpis["loss_making_lines"]:
        st.markdown(
            f'<span class="section-note">{kpis["loss_making_lines"]:,} of {kpis["order_lines"]:,} order lines '
            f'are loss-making, totalling {money(kpis["loss_amount"])}.</span>',
            unsafe_allow_html=True,
        )


def validate_selection(selection: list[Any], all_values: pd.Series, label: str) -> list[Any]:
    """Treat an empty multiselect as 'all values' and say so."""
    if not selection:
        st.sidebar.caption(f"No {label} selected — showing all {label} values.")
        return list(all_values)
    return selection


# ---------------------------------------------------------------------------
# Filters
# ---------------------------------------------------------------------------
def sidebar_filters(frame: pd.DataFrame) -> pd.DataFrame:
    st.sidebar.markdown("### Filters")
    min_date = frame["order_date"].min().date()
    max_date = frame["order_date"].max().date()

    selection = st.sidebar.date_input(
        "Date range",
        value=(min_date, max_date),
        min_value=min_date,
        max_value=max_date,
        help="Filter all KPIs and charts by order date.",
    )
    if isinstance(selection, (tuple, list)):
        start, end = (selection[0], selection[-1]) if selection else (min_date, max_date)
    else:
        start, end = selection, selection
    start = start or min_date
    end = end or max_date
    if start > end:
        start, end = end, start

    regions = st.sidebar.multiselect(
        "Region", sorted(frame["region"].dropna().unique().tolist()), default=None
    )
    regions = validate_selection(regions, frame["region"].dropna().unique(), "regions")
    categories = st.sidebar.multiselect(
        "Category", sorted(frame["category"].dropna().unique().tolist()), default=None
    )
    categories = validate_selection(categories, frame["category"].dropna().unique(), "categories")
    segments = st.sidebar.multiselect(
        "Customer segment", sorted(frame["segment"].dropna().unique().tolist()), default=None
    )
    segments = validate_selection(segments, frame["segment"].dropna().unique(), "segments")

    st.sidebar.caption("All monetary values are in USD.")
    if st.sidebar.button("Clear cached data", help="Reload the cleaned dataset from disk."):
        st.cache_data.clear()
        st.rerun()

    filtered = frame.loc[
        (frame["order_date"].dt.date >= start)
        & (frame["order_date"].dt.date <= end)
        & (frame["region"].isin(regions))
        & (frame["category"].isin(categories))
        & (frame["segment"].isin(segments))
    ]
    return filtered


def sidebar_dataset_info(frame: pd.DataFrame, path: Path) -> None:
    st.sidebar.markdown("### Dataset")
    st.sidebar.markdown(
        f"- **Order lines:** {len(frame):,}\n"
        f"- **Distinct orders:** {frame['order_id'].nunique():,}\n"
        f"- **Period:** {frame['order_date'].min():%Y-%m-%d} to {frame['order_date'].max():%Y-%m-%d}\n"
        f"- **Source:** {config.DATASET_NAME}\n"
        f"- **File:** `{path.name}`"
    )
    st.sidebar.caption(
        "Profit is order-line profit as supplied by the dataset (revenue after discount and cost), "
        "not audited net income."
    )


# ---------------------------------------------------------------------------
# Pages
# ---------------------------------------------------------------------------
def page_executive(filtered: pd.DataFrame, kpis: dict[str, Any]) -> None:
    render_hero(
        "Executive Overview",
        f"Headline financial performance for {filtered['order_date'].min():%d %b %Y} – "
        f"{filtered['order_date'].max():%d %b %Y} · {len(filtered):,} order lines · USD",
    )
    kpi_cards(kpis)

    monthly = analytics.compute_monthly_performance(filtered)
    categories = analytics.compute_category_performance(filtered)
    regional = analytics.compute_regional_performance(filtered)

    left, right = st.columns((1.6, 1))
    with left:
        show_figure(viz.revenue_profit_trend(monthly, height=400))
    with right:
        show_figure(viz.category_donut(categories, height=400))

    st.markdown("#### Regional performance")
    st.markdown(
        '<p class="section-note">Revenue leadership and margin do not always coincide; negative profit is red.</p>',
        unsafe_allow_html=True,
    )
    left, right = st.columns((1.4, 1))
    with left:
        show_figure(viz.grouped_revenue_profit(regional, "region", "Revenue and profit by region"))
    with right:
        show_figure(viz.margin_bar(regional, "region", "Profit margin by region"))
    st.dataframe(
        format_for_display(
            regional,
            currency_columns=("revenue", "profit"),
            percent_columns=("profit_margin_pct", "revenue_share_pct", "profit_share_pct"),
            integer_columns=("orders", "units", "customers", "states"),
            rename={"profit_margin_pct": "Margin", "revenue_share_pct": "Revenue share", "profit_share_pct": "Profit share"},
        ),
        hide_index=True,
        width="stretch",
    )

    st.info(
        "These KPIs and charts respond to the global filters. Full-dataset business findings are on "
        "**Business Insights & Data Explorer**."
    )


def page_products(filtered: pd.DataFrame) -> None:
    render_hero("Product Analytics", "Category, sub-category and product-level profitability.")
    categories = analytics.compute_category_performance(filtered)
    sub_categories = analytics.compute_sub_category_performance(filtered)
    products = analytics.compute_product_performance(filtered)

    left, right = st.columns(2)
    with left:
        show_figure(viz.grouped_revenue_profit(categories, "category", "Revenue and profit by category"))
    with right:
        show_figure(viz.margin_bar(categories, "category", "Profit margin by category", horizontal=False))

    st.markdown("#### Sub-category profitability")
    worst = sub_categories.sort_values("profit").head(12)
    best = sub_categories.sort_values("profit", ascending=False).head(12)
    left, right = st.columns(2)
    with left:
        show_figure(viz.bar_profit(best, "sub_category", "Top 12 sub-categories by profit", height=420))
    with right:
        show_figure(viz.bar_profit(worst, "sub_category", "Bottom 12 sub-categories by profit", height=420))

    st.markdown("#### Product leaderboards")
    top_revenue = products.sort_values("revenue", ascending=False).head(10)
    top_profit = products.sort_values("profit", ascending=False).head(10)
    bottom_profit = products.sort_values("profit", ascending=True).head(10)

    column = st.columns(2)
    with column[0]:
        show_figure(
            viz.bar_profit(
                top_revenue.sort_values("revenue"),
                "product_name",
                "Top 10 products by revenue",
                value_column="revenue",
                height=380,
            )
        )
    with column[1]:
        show_figure(viz.bar_profit(top_profit.sort_values("profit"), "product_name", "Top 10 products by profit", height=380))

    show_figure(
        viz.bar_profit(
            bottom_profit.sort_values("profit", ascending=False),
            "product_name",
            "Bottom 10 products by profit (losses preserved)",
            height=380,
        )
    )

    st.markdown("#### Product performance table")
    st.markdown(
        '<p class="section-note">Every product in the current selection; sort by profit to surface losses.</p>',
        unsafe_allow_html=True,
    )
    table = format_for_display(
        products,
        currency_columns=("revenue", "profit"),
        percent_columns=("profit_margin_pct", "revenue_share_pct", "profit_share_pct"),
        integer_columns=("orders", "units"),
        rename={"profit_margin_pct": "Margin", "revenue_share_pct": "Revenue share", "profit_share_pct": "Profit share"},
    )[["product_name", "category", "sub_category", "orders", "units", "revenue", "profit", "Margin"]]
    st.dataframe(table, hide_index=True, width="stretch", height=460)


def page_financial(filtered: pd.DataFrame, kpis: dict[str, Any]) -> None:
    render_hero("Financial Analytics", "Growth, margin quality, discount impact and loss analysis.")
    monthly = analytics.compute_monthly_performance(filtered)
    yearly = analytics.compute_yearly_performance(filtered)
    bands = analytics.compute_discount_band_performance(filtered)

    left, right = st.columns(2)
    with left:
        show_figure(viz.growth_bar(yearly, "revenue_yoy_growth_pct", "Year-over-year revenue growth"))
    with right:
        show_figure(viz.growth_bar(yearly, "profit_yoy_growth_pct", "Year-over-year profit growth"))

    st.markdown("#### Monthly performance")
    show_figure(viz.monthly_metric_trend(monthly, "revenue_mom_growth_pct", "Revenue MoM growth", color=viz.BLUE, as_percent=True))
    show_figure(viz.monthly_metric_trend(monthly, "profit_margin_pct", "Profit margin", as_percent=True))

    st.markdown("#### Revenue versus profit")
    show_figure(viz.revenue_vs_profit_scatter(filtered))

    st.markdown("#### Discount band analysis")
    st.markdown(
        '<p class="section-note">Sales is already net of discount; discount bands describe the recorded '
        'discount rate and are never applied to revenue a second time.</p>',
        unsafe_allow_html=True,
    )
    left, right = st.columns(2)
    with left:
        show_figure(viz.discount_band_chart(bands))
    with right:
        show_figure(viz.discount_margin_chart(bands))
    st.dataframe(
        format_for_display(
            bands,
            currency_columns=("revenue", "profit"),
            percent_columns=("average_discount_pct", "profit_margin_pct", "revenue_share_pct", "profit_share_pct"),
            integer_columns=("orders", "units", "loss_lines"),
            rename={"average_discount_pct": "Avg discount", "profit_margin_pct": "Margin"},
        ),
        hide_index=True,
        width="stretch",
    )

    st.markdown("#### Loss-making products")
    losses = analytics.compute_loss_making_products(filtered, limit=20)
    if losses.empty:
        st.success("No product in the current selection has negative total profit.")
    else:
        st.markdown(
            f'<span class="badge badge-red">Losses</span>'
            f'<span class="section-note">{kpis["loss_making_lines"]:,} order lines lose '
            f'{money(abs(kpis["loss_amount"]))} in total across the current selection.</span>',
            unsafe_allow_html=True,
        )
        st.dataframe(
            format_for_display(
                losses,
                currency_columns=("revenue", "profit"),
                percent_columns=("profit_margin_pct",),
                integer_columns=("orders", "units"),
                rename={"profit_margin_pct": "Margin"},
            )[["product_name", "category", "sub_category", "units", "revenue", "profit", "Margin"]],
            hide_index=True,
            width="stretch",
            height=420,
        )

    with st.expander("Monthly and annual performance tables"):
        st.dataframe(
            format_for_display(
                monthly,
                currency_columns=("revenue", "profit"),
                percent_columns=("profit_margin_pct", "revenue_mom_growth_pct", "profit_mom_growth_pct"),
                integer_columns=("orders", "units", "customers"),
            ),
            hide_index=True,
            width="stretch",
        )
        st.dataframe(
            format_for_display(
                yearly,
                currency_columns=("revenue", "profit"),
                percent_columns=("profit_margin_pct", "revenue_yoy_growth_pct", "profit_yoy_growth_pct"),
                integer_columns=("orders", "units", "customers"),
            ),
            hide_index=True,
            width="stretch",
        )


def page_customers(filtered: pd.DataFrame) -> None:
    render_hero("Customer & Regional Analytics", "Segment economics, geography and customer concentration.")
    segments = analytics.compute_segment_performance(filtered)
    regional = analytics.compute_regional_performance(filtered)
    states = analytics.compute_state_performance(filtered)
    top_customers = analytics.compute_top_customers(filtered, limit=20)
    concentration = analytics.compute_customer_concentration(filtered)
    concentration_summary = analytics.summarize_customer_concentration(concentration)

    st.markdown("#### Customer segments")
    left, right = st.columns((1.3, 1))
    with left:
        show_figure(viz.grouped_revenue_profit(segments, "segment", "Revenue and profit by segment"))
    with right:
        st.dataframe(
            format_for_display(
                segments,
                currency_columns=("revenue", "profit", "average_order_value"),
                percent_columns=("profit_margin_pct", "revenue_share_pct", "profit_share_pct"),
                integer_columns=("orders", "units", "customers"),
                rename={"profit_margin_pct": "Margin", "average_order_value": "AOV"},
            )[["segment", "customers", "orders", "revenue", "profit", "Margin", "AOV"]],
            hide_index=True,
            width="stretch",
        )

    st.markdown("#### Regional and state performance")
    left, right = st.columns(2)
    with left:
        show_figure(viz.grouped_revenue_profit(regional, "region", "Revenue and profit by region"))
    with right:
        show_figure(viz.margin_bar(regional, "region", "Profit margin by region"))
    show_figure(viz.state_leaderboard(states, limit=15))

    st.markdown("#### Top customers by revenue")
    st.dataframe(
        format_for_display(
            top_customers,
            currency_columns=("revenue", "profit", "average_order_value"),
            percent_columns=("profit_margin_pct",),
            integer_columns=("orders",),
            rename={"profit_margin_pct": "Margin", "average_order_value": "AOV"},
        )[["customer_id", "customer_name", "segment", "region", "orders", "revenue", "profit", "Margin"]],
        hide_index=True,
        width="stretch",
    )

    st.markdown("#### Customer concentration")
    left, right = st.columns((1.5, 1))
    with left:
        show_figure(viz.pareto_chart(concentration))
    with right:
        st.metric(
            "Top 10 customers",
            pct(concentration_summary.get("top_10_share_pct")),
            help="Share of revenue from the ten highest-revenue customers.",
        )
        st.metric(
            "Top 10% of customers",
            pct(concentration_summary.get("top_10_percent_share_pct")),
            help="Share of revenue from the top decile of customers.",
        )
        st.metric("Customers", f"{concentration_summary.get('customers', 0):,}")
        st.caption(
            "Concentration is measured on the current filter selection. High concentration increases "
            "revenue risk if key customers churn."
        )


def page_insights(full: pd.DataFrame, filtered: pd.DataFrame, path: Path) -> None:
    render_hero(
        "Business Insights & Data Explorer",
        "Findings are calculated on the full cleaned dataset; the explorer uses your filters.",
    )
    insights = load_insights(str(path), int(path.stat().st_mtime_ns))
    kpis = analytics.compute_kpis(full)

    st.markdown("#### Evidence-based findings — full dataset")
    st.caption(
        f"Computed on all {len(full):,} order lines "
        f"({full['order_date'].min():%Y-%m-%d} to {full['order_date'].max():%Y-%m-%d}), "
        "independent of the dashboard filters."
    )
    for index, insight in enumerate(insights, start=1):
        with st.expander(f"{index}. {insight['title']}", expanded=index == 1):
            st.markdown(f"**Observation.** {insight['observation']}")
            st.markdown("**Supporting evidence.**")
            for item in insight["evidence"]:
                st.markdown(f"- {item}")
            st.markdown(f"**Business implication.** {insight['implication']}")
            st.markdown(f"**Recommended action.** {insight['action']}")
            st.markdown(f"**Limitation.** {insight['limitation']}")

    st.markdown("#### Recommended actions")
    for insight in insights:
        st.markdown(f"- **{insight['title']}** → {insight['action']}")

    st.markdown("#### Dataset limitations")
    st.markdown(
        "- The Tableau Sample Superstore dataset is an educational/sample retail dataset, not audited financial data.\n"
        "- Profit is order-line profit from the source; overhead, marketing and taxes are not included.\n"
        "- No unit-cost, list-price or campaign fields exist, so discount effects are associations, not causal estimates.\n"
        "- The window is historical and static; no forecasting is claimed.\n"
        "- Geography covers the United States and Canada only."
    )

    st.divider()
    st.markdown("#### Data explorer — current filter selection")
    st.caption(
        f"{len(filtered):,} order lines match the global filters. "
        "Add the local filters below to narrow the table further."
    )

    left, middle, right = st.columns((1.4, 1, 1))
    search = left.text_input("Search product, customer or order ID", value="")
    minimum_sales = middle.number_input("Minimum line revenue (USD)", min_value=0.0, value=0.0, step=50.0)
    categories = sorted(filtered["category"].dropna().unique().tolist())
    chosen_categories = right.multiselect("Category (table only)", categories, default=[])

    explorer = filtered.copy()
    if search.strip():
        needle = search.strip().lower()
        mask = (
            explorer["product_name"].astype(str).str.lower().str.contains(needle, regex=False)
            | explorer["customer_name"].astype(str).str.lower().str.contains(needle, regex=False)
            | explorer["order_id"].astype(str).str.lower().str.contains(needle, regex=False)
        )
        explorer = explorer.loc[mask]
    if minimum_sales > 0:
        explorer = explorer.loc[explorer["sales"] >= minimum_sales]
    if chosen_categories:
        explorer = explorer.loc[explorer["category"].isin(chosen_categories)]

    columns = [
        "order_id",
        "order_date",
        "customer_id",
        "customer_name",
        "segment",
        "region",
        "state",
        "category",
        "sub_category",
        "product_name",
        "sales",
        "quantity",
        "discount",
        "profit",
        "profit_margin",
    ]
    available = [column for column in columns if column in explorer.columns]
    table = explorer[available].copy()
    if "order_date" in table.columns:
        table["order_date"] = table["order_date"].dt.strftime("%Y-%m-%d")

    st.caption(f"{len(table):,} rows shown. Sort or filter columns directly in the table.")
    st.dataframe(
        table,
        hide_index=True,
        width="stretch",
        height=420,
        column_config={
            "sales": st.column_config.NumberColumn("Sales (USD)", format="$%.2f"),
            "profit": st.column_config.NumberColumn("Profit (USD)", format="$%.2f"),
            "discount": st.column_config.NumberColumn("Discount", format="%.2f"),
            "profit_margin": st.column_config.NumberColumn("Margin %", format="%.2f"),
        },
    )

    st.download_button(
        "Download filtered data as CSV",
        data=table.to_csv(index=False).encode("utf-8"),
        file_name=f"filtered_sales_{date.today():%Y%m%d}.csv",
        mime="text/csv",
        help="Exports exactly the rows shown in the table above.",
    )
    st.caption(
        f"Full-dataset KPIs: revenue {money(kpis['total_revenue'])}, profit {money(kpis['total_profit'])}, "
        f"margin {pct(kpis['profit_margin_pct'], 2)} — see the pipeline reports for the signed-off values."
    )


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main() -> None:
    _CHART_COUNTER[0] = 0
    st.markdown(THEME_CSS, unsafe_allow_html=True)

    data_path = config.get_cleaned_data_path()
    if not data_path.exists():
        st.error(
            "The cleaned dataset was not found.\n\n"
            f"Expected: `{data_path}`\n\n"
            "Run the pipeline first:\n\n"
            "```bash\npython run_pipeline.py\n```"
        )
        st.stop()

    try:
        frame = load_dataset(str(data_path), int(data_path.stat().st_mtime_ns))
    except Exception as exc:  # surfaced to the user with a recovery path
        st.error(f"Could not load the cleaned dataset: {exc}")
        st.info("Re-run `python run_pipeline.py` to regenerate `data/processed/cleaned_sales.csv`.")
        st.stop()

    st.sidebar.markdown(
        '<div style="font-size:1.15rem;font-weight:700;color:#0B1F3A;">Sales & Financial<br/>Analytics</div>',
        unsafe_allow_html=True,
    )
    st.sidebar.caption("Python · SQLite · Streamlit · Plotly")
    page = st.sidebar.radio("Section", PAGES, label_visibility="collapsed")
    st.sidebar.divider()

    filtered = sidebar_filters(frame)
    sidebar_dataset_info(frame, data_path)
    st.sidebar.divider()
    st.sidebar.caption(f"Cleaned file updated: {pd.Timestamp(data_path.stat().st_mtime, unit='s'):%Y-%m-%d %H:%M}")

    if filtered.empty:
        st.warning(
            "No order lines match the current filters. Widen the date range or re-select a region, "
            "category or segment in the sidebar."
        )
        st.stop()

    kpis = analytics.compute_kpis(filtered)

    if page == "Executive Overview":
        page_executive(filtered, kpis)
    elif page == "Product Analytics":
        page_products(filtered)
    elif page == "Financial Analytics":
        page_financial(filtered, kpis)
    elif page == "Customer & Regional Analytics":
        page_customers(filtered)
    else:
        page_insights(frame, filtered, data_path)

    st.divider()
    st.caption(
        "Sales & Financial Analytics Dashboard · Source: Tableau Sample Superstore (educational dataset) · "
        "Currency: USD · Profit is order-line profit, not audited net income."
    )


if __name__ == "__main__":
    main()
