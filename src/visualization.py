"""Plotly chart builders and the shared dashboard visual theme."""

from __future__ import annotations

from typing import Any, Sequence

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots

# Navy / blue / teal / neutral palette used across the dashboard and notebook.
NAVY = "#0B1F3A"
BLUE = "#1F6FEB"
TEAL = "#14B8A6"
SKY = "#38BDF8"
SLATE = "#475569"
MUTED = "#94A3B8"
RED = "#DC2626"
AMBER = "#F59E0B"
GREEN = "#059669"
GRID = "#E2E8F0"
SURFACE = "#F8FAFC"

COLORWAY: Sequence[str] = (BLUE, TEAL, NAVY, SKY, AMBER, SLATE, RED, MUTED)

FONT_FAMILY = "Inter, Segoe UI, Helvetica, Arial, sans-serif"


def apply_layout(
    figure: go.Figure,
    *,
    height: int = 360,
    title: str | None = None,
    show_legend: bool = True,
    margin: dict[str, int] | None = None,
) -> go.Figure:
    """Apply the shared visual theme to a Plotly figure."""
    figure.update_layout(
        template=None,
        height=height,
        title=dict(
            text=title or "",
            font=dict(family=FONT_FAMILY, size=15, color=NAVY),
            x=0.01,
            xanchor="left",
        ),
        font=dict(family=FONT_FAMILY, size=12, color=SLATE),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        colorway=list(COLORWAY),
        showlegend=show_legend,
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        margin=margin or dict(l=10, r=16, t=52 if title else 18, b=10),
        hoverlabel=dict(font=dict(family=FONT_FAMILY, size=12)),
    )
    figure.update_xaxes(showgrid=False, linecolor=GRID, tickfont=dict(size=11), zeroline=False)
    figure.update_yaxes(
        showgrid=True,
        gridcolor=GRID,
        zeroline=True,
        zerolinecolor=MUTED,
        zerolinewidth=1,
        tickfont=dict(size=11),
    )
    return figure


def currency_axis(figure: go.Figure, axis: str = "y", compact: bool = True) -> go.Figure:
    """Format an axis as USD, optionally in compact thousands."""
    keyword = f"{axis}axis"
    if compact:
        figure.update_layout(**{keyword: dict(tickprefix="$", tickformat=",.0f")})
    else:
        figure.update_layout(**{keyword: dict(tickprefix="$", tickformat=",.2f")})
    return figure


def percent_axis(figure: go.Figure, axis: str = "y") -> go.Figure:
    """Format an axis in percent points."""
    figure.update_layout(**{f"{axis}axis": dict(ticksuffix="%")})
    return figure


def empty_figure(message: str, height: int = 260) -> go.Figure:
    """Placeholder figure used when a filter produces no rows."""
    figure = go.Figure()
    figure.add_annotation(
        text=message,
        xref="paper",
        yref="paper",
        x=0.5,
        y=0.5,
        showarrow=False,
        font=dict(size=13, color=MUTED, family=FONT_FAMILY),
    )
    figure.update_xaxes(visible=False)
    figure.update_yaxes(visible=False)
    figure.update_layout(
        height=height,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        margin=dict(l=10, r=10, t=10, b=10),
    )
    return figure


def _guard(frame: pd.DataFrame | None) -> bool:
    return frame is None or len(frame) == 0


def revenue_profit_trend(monthly: pd.DataFrame, height: int = 380) -> go.Figure:
    """Monthly revenue bars with the profit line on a secondary axis."""
    if _guard(monthly):
        return empty_figure("No monthly data for the current selection.", height)

    figure = make_subplots(specs=[[{"secondary_y": True}]])
    figure.add_trace(
        go.Bar(
            x=monthly["year_month"],
            y=monthly["revenue"],
            name="Revenue",
            marker_color=BLUE,
            marker_line_width=0,
            hovertemplate="%{x}<br>Revenue $%{y:,.0f}<extra></extra>",
        ),
        secondary_y=False,
    )
    figure.add_trace(
        go.Scatter(
            x=monthly["year_month"],
            y=monthly["profit"],
            name="Profit",
            mode="lines+markers",
            line=dict(color=TEAL, width=2.5),
            marker=dict(size=5),
            hovertemplate="%{x}<br>Profit $%{y:,.0f}<extra></extra>",
        ),
        secondary_y=True,
    )
    apply_layout(figure, height=height, title="Monthly revenue and profit")
    figure.update_yaxes(title_text="Revenue (USD)", tickprefix="$", tickformat=",.0f", secondary_y=False)
    figure.update_yaxes(title_text="Profit (USD)", tickprefix="$", tickformat=",.0f", secondary_y=True, showgrid=False)
    return figure


def monthly_metric_trend(
    monthly: pd.DataFrame,
    value_column: str,
    label: str,
    color: str = TEAL,
    height: int = 340,
    as_percent: bool = False,
) -> go.Figure:
    """Single-series monthly trend with optional percent formatting."""
    if _guard(monthly):
        return empty_figure(f"No {label.lower()} data for the current selection.", height)

    figure = px.line(
        monthly,
        x="year_month",
        y=value_column,
        markers=True,
        labels={value_column: label, "year_month": "Month"},
    )
    figure.update_traces(line=dict(color=color, width=2.5), marker=dict(size=5), name=label)
    apply_layout(figure, height=height, title=f"Monthly {label.lower()}", show_legend=False)
    if as_percent:
        figure.update_yaxes(ticksuffix="%", title_text=label)
    else:
        figure.update_yaxes(tickprefix="$", tickformat=",.0f", title_text=f"{label} (USD)")
    return figure


def category_donut(category: pd.DataFrame, height: int = 360) -> go.Figure:
    """Revenue share by category."""
    if _guard(category):
        return empty_figure("No category data for the current selection.", height)

    figure = px.pie(
        category,
        names="category",
        values="revenue",
        hole=0.55,
        color_discrete_sequence=[BLUE, TEAL, NAVY, SKY],
    )
    figure.update_traces(
        textposition="outside",
        textinfo="percent+label",
        hovertemplate="%{label}<br>Revenue $%{value:,.0f}<br>%{percent}<extra></extra>",
    )
    apply_layout(figure, height=height, title="Category revenue contribution")
    figure.update_layout(legend=dict(orientation="h", y=-0.1, x=0.5, xanchor="center"))
    return figure


def bar_profit(
    frame: pd.DataFrame,
    label_column: str,
    title: str,
    *,
    value_column: str = "profit",
    height: int = 380,
    horizontal: bool = True,
    currency: bool = True,
) -> go.Figure:
    """Bar chart that colours negative values red and positive values blue."""
    if _guard(frame):
        return empty_figure("No data for the current selection.", height)

    working = frame.copy()
    colors = [RED if value < 0 else BLUE for value in working[value_column]]
    if horizontal:
        figure = go.Figure(
            go.Bar(
                x=working[value_column],
                y=working[label_column],
                orientation="h",
                marker_color=colors,
                hovertemplate="%{y}<br>$%{x:,.0f}<extra></extra>",
            )
        )
        figure.update_yaxes(autorange="reversed")
        if currency:
            figure.update_xaxes(tickprefix="$", tickformat=",.0f")
        else:
            figure.update_xaxes(ticksuffix="%")
    else:
        figure = go.Figure(
            go.Bar(
                x=working[label_column],
                y=working[value_column],
                marker_color=colors,
                hovertemplate="%{x}<br>$%{y:,.0f}<extra></extra>",
            )
        )
        if currency:
            figure.update_yaxes(tickprefix="$", tickformat=",.0f")
        else:
            figure.update_yaxes(ticksuffix="%")

    apply_layout(figure, height=height, title=title, show_legend=False)
    return figure


def grouped_revenue_profit(
    frame: pd.DataFrame,
    label_column: str,
    title: str,
    height: int = 380,
    orient: str = "v",
) -> go.Figure:
    """Revenue versus profit grouped bars for a dimension."""
    if _guard(frame):
        return empty_figure("No data for the current selection.", height)

    working = frame.copy()
    if orient == "v":
        figure = go.Figure()
        figure.add_bar(x=working[label_column], y=working["revenue"], name="Revenue", marker_color=BLUE)
        figure.add_bar(x=working[label_column], y=working["profit"], name="Profit", marker_color=TEAL)
    else:
        figure = go.Figure()
        figure.add_bar(y=working[label_column], x=working["revenue"], name="Revenue", marker_color=BLUE, orientation="h")
        figure.add_bar(y=working[label_column], x=working["profit"], name="Profit", marker_color=TEAL, orientation="h")
        figure.update_yaxes(autorange="reversed")

    apply_layout(figure, height=height, title=title)
    figure.update_layout(barmode="group")
    if orient == "v":
        figure.update_yaxes(tickprefix="$", tickformat=",.0f")
    else:
        figure.update_xaxes(tickprefix="$", tickformat=",.0f")
    return figure


def margin_bar(
    frame: pd.DataFrame,
    label_column: str,
    title: str,
    *,
    height: int = 380,
    horizontal: bool = True,
) -> go.Figure:
    """Profit margin (percent) bars coloured by sign."""
    return bar_profit(
        frame,
        label_column,
        title,
        value_column="profit_margin_pct",
        height=height,
        horizontal=horizontal,
        currency=False,
    )


def discount_band_chart(bands: pd.DataFrame, height: int = 380) -> go.Figure:
    """Profit by discount band, ordered from no discount to deep discounts."""
    if _guard(bands):
        return empty_figure("No discount data for the current selection.", height)

    working = bands.copy()
    colors = [RED if value < 0 else TEAL for value in working["profit"]]
    figure = go.Figure()
    figure.add_bar(
        x=working["discount_band"],
        y=working["profit"],
        marker_color=colors,
        customdata=np.stack([working["revenue"], working["profit_margin_pct"], working["orders"]], axis=-1),
        hovertemplate=(
            "Discount band: %{x}<br>Profit $%{y:,.0f}<br>"
            "Revenue $%{customdata[0]:,.0f}<br>Margin %{customdata[1]:.1f}%<br>"
            "Orders %{customdata[2]:,.0f}<extra></extra>"
        ),
        name="Profit",
    )
    apply_layout(figure, height=height, title="Profit by discount band", show_legend=False)
    figure.update_yaxes(tickprefix="$", tickformat=",.0f")
    return figure


def discount_margin_chart(bands: pd.DataFrame, height: int = 340) -> go.Figure:
    """Profit margin by discount band."""
    if _guard(bands):
        return empty_figure("No discount data for the current selection.", height)

    colors = [RED if value < 0 else BLUE for value in bands["profit_margin_pct"]]
    figure = go.Figure(
        go.Bar(
            x=bands["discount_band"],
            y=bands["profit_margin_pct"],
            marker_color=colors,
            hovertemplate="%{x}<br>Margin %{y:.1f}%<extra></extra>",
            name="Profit margin",
        )
    )
    apply_layout(figure, height=height, title="Profit margin by discount band", show_legend=False)
    figure.update_yaxes(ticksuffix="%")
    return figure


def pareto_chart(concentration: pd.DataFrame, height: int = 380) -> go.Figure:
    """Cumulative share of revenue by customer rank."""
    if _guard(concentration):
        return empty_figure("No customer data for the current selection.", height)

    sample = concentration
    if len(sample) > 400:
        step = max(1, len(sample) // 400)
        sample = pd.concat([sample.iloc[::step], sample.tail(1)]).drop_duplicates(subset=["revenue_rank"])

    figure = px.line(
        sample,
        x="revenue_rank",
        y="cumulative_share_pct",
        labels={"revenue_rank": "Customers (ranked by revenue)", "cumulative_share_pct": "Cumulative revenue share"},
    )
    figure.update_traces(line=dict(color=TEAL, width=2.5))
    figure.add_hline(y=80, line_dash="dot", line_color=MUTED, annotation_text="80% of revenue")
    apply_layout(figure, height=height, title="Customer revenue concentration", show_legend=False)
    figure.update_yaxes(ticksuffix="%")
    return figure


def revenue_vs_profit_scatter(frame: pd.DataFrame, height: int = 420) -> go.Figure:
    """Order-line revenue against profit, coloured by discount band."""
    if _guard(frame):
        return empty_figure("No order lines for the current selection.", height)

    sample = frame
    if len(sample) > 4000:
        sample = sample.sample(4000, random_state=42)

    figure = px.scatter(
        sample,
        x="sales",
        y="profit",
        color="discount_band",
        opacity=0.65,
        labels={"sales": "Revenue (USD)", "profit": "Profit (USD)", "discount_band": "Discount band"},
        color_discrete_map={
            "0% (No Discount)": TEAL,
            "1-20%": BLUE,
            "21-40%": AMBER,
            "41-60%": "#EA580C",
            "61%+": RED,
            "Unknown": MUTED,
        },
    )
    figure.update_traces(marker=dict(size=5, line=dict(width=0)))
    figure.add_hline(y=0, line_color=MUTED, line_width=1)
    apply_layout(figure, height=height, title="Order-line revenue versus profit")
    figure.update_xaxes(tickprefix="$", tickformat=",.0f")
    figure.update_yaxes(tickprefix="$", tickformat=",.0f")
    return figure


def growth_bar(
    yearly: pd.DataFrame,
    value_column: str,
    title: str,
    *,
    height: int = 340,
) -> go.Figure:
    """Year-over-year growth bars in percent."""
    if _guard(yearly) or value_column not in yearly.columns:
        return empty_figure("Growth needs at least two comparable periods.", height)

    working = yearly.dropna(subset=[value_column]).copy()
    if working.empty:
        return empty_figure("Growth needs at least two comparable periods.", height)

    colors = [RED if value < 0 else TEAL for value in working[value_column]]
    figure = go.Figure(
        go.Bar(
            x=working["order_year"].astype(str),
            y=working[value_column],
            marker_color=colors,
            hovertemplate="%{x}<br>Growth %{y:.1f}%<extra></extra>",
            name=title,
        )
    )
    apply_layout(figure, height=height, title=title, show_legend=False)
    figure.update_yaxes(ticksuffix="%")
    return figure


def state_leaderboard(states: pd.DataFrame, limit: int = 15, height: int = 420) -> go.Figure:
    """Top states by revenue with profit overlaid as a line."""
    if _guard(states):
        return empty_figure("No state data for the current selection.", height)

    top = states.head(limit)
    figure = make_subplots(specs=[[{"secondary_y": True}]])
    figure.add_trace(
        go.Bar(x=top["state"], y=top["revenue"], name="Revenue", marker_color=BLUE),
        secondary_y=False,
    )
    figure.add_trace(
        go.Scatter(
            x=top["state"],
            y=top["profit"],
            name="Profit",
            mode="lines+markers",
            line=dict(color=TEAL, width=2.5),
        ),
        secondary_y=True,
    )
    apply_layout(figure, height=height, title=f"Top {len(top)} states by revenue")
    figure.update_yaxes(tickprefix="$", tickformat=",.0f", secondary_y=False)
    figure.update_yaxes(tickprefix="$", tickformat=",.0f", secondary_y=True, showgrid=False)
    return figure
