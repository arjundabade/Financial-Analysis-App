"""Builds the PRD-required charts from computed stats, styled to match the app's dark theme."""

import pandas as pd
import plotly.express as px

# Mirrors chartCategoricalColors in .streamlit/config.toml so charts feel
# consistent with the rest of the (native Streamlit) UI.
CHART_COLORS = ["#60A5FA", "#34D399", "#A78BFA", "#F87171", "#FBBF24", "#38BDF8", "#94A3B8"]

MAX_CHART_CATEGORIES = 6


def _group_small_categories(totals: pd.Series, max_categories: int = MAX_CHART_CATEGORIES) -> pd.Series:
    """Keep the top N categories by spend; combine the rest into 'Other' so
    charts don't show a wall of tiny, hard-to-read slices/bars.
    """
    if len(totals) <= max_categories:
        return totals
    top = totals.iloc[:max_categories]
    other_total = totals.iloc[max_categories:].sum()
    return pd.concat([top, pd.Series({"Other": other_total})])


def _apply_dark_style(fig):
    """Shared styling so every chart matches the app's dark theme and stays readable."""
    fig.update_layout(
        template="plotly_dark",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(size=14, color="#F1F5F9", family="Inter, sans-serif"),
        title_font_size=18,
        legend=dict(font=dict(size=13)),
        margin=dict(l=40, r=20, t=50, b=40),
        hoverlabel=dict(font_size=13),
    )
    return fig


def category_pie_chart(stats):
    totals = _group_small_categories(stats["category_totals"])
    fig = px.pie(
        names=totals.index,
        values=totals.values,
        title="Category Breakdown",
        hole=0.45,
        color_discrete_sequence=CHART_COLORS,
    )
    fig.update_traces(
        textinfo="percent+label",
        textfont_size=13,
        hovertemplate="%{label}: $%{value:,.2f} (%{percent})<extra></extra>",
    )
    return _apply_dark_style(fig)


def category_bar_chart(stats):
    totals = _group_small_categories(stats["category_totals"])
    fig = px.bar(
        x=totals.index,
        y=totals.values,
        title="Top Spending Categories",
        labels={"x": "Category", "y": "Total Spent ($)"},
        color=totals.index,
        color_discrete_sequence=CHART_COLORS,
    )
    fig.update_traces(hovertemplate="%{x}: $%{y:,.2f}<extra></extra>")
    fig.update_layout(showlegend=False)
    return _apply_dark_style(fig)


def monthly_line_chart(stats):
    monthly = stats["monthly_spending"]
    fig = px.line(
        x=monthly.index.astype(str),
        y=monthly.values,
        title="Monthly Spending",
        labels={"x": "Month", "y": "Total Spent ($)"},
        markers=True,
        color_discrete_sequence=CHART_COLORS,
    )
    fig.update_traces(hovertemplate="%{x}: $%{y:,.2f}<extra></extra>")
    return _apply_dark_style(fig)
