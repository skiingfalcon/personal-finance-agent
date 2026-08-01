"""Spending dashboard: metrics, charts, and tables. No LLM required.

Reuses the same aggregation logic the agent's tools use (via the tool
functions themselves, called directly as plain Python functions) so the
dashboard and the chat agent can never disagree about a number.
"""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import streamlit as st

from personal_finance_agent.data.categories import PAYMENTS_AND_CREDITS
from personal_finance_agent.tools.finance_tools import (
    find_recurring_charges,
    monthly_trend,
    spending_by_category,
    spending_by_merchant,
)

_CATEGORY_COLOR_SEQUENCE = px.colors.qualitative.Set3


def render_dashboard(df: pd.DataFrame) -> None:
    """Render the full dashboard for the currently loaded transactions."""
    _render_metrics_row(df)
    st.divider()

    col1, col2 = st.columns(2)
    with col1:
        _render_category_breakdown()
    with col2:
        _render_monthly_trend()

    st.divider()
    col3, col4 = st.columns(2)
    with col3:
        _render_top_merchants()
    with col4:
        _render_recurring_charges()

    st.divider()
    _render_transactions_table(df)


def _unwrap(tool_result: dict) -> dict | None:
    """Pull the JSON payload out of a tool's {status, content} envelope."""
    if tool_result.get("status") != "success":
        return None
    for block in tool_result.get("content", []):
        if "json" in block:
            return block["json"]
    return None


def _render_metrics_row(df: pd.DataFrame) -> None:
    charges = df[df["txn_type"] == "charge"]
    refunds = df[df["txn_type"] == "refund"]
    payments = df[df["txn_type"].isin(["payment", "statement_credit"])]
    net_spend = charges["amount"].sum() + refunds["amount"].sum()
    date_span_days = max((df["date"].max() - df["date"].min()).days, 1)

    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Total Spend", f"${net_spend:,.2f}")
    col2.metric("Transactions", f"{len(charges) + len(refunds):,}")
    col3.metric("Avg / Day", f"${net_spend / date_span_days:,.2f}")
    col4.metric("Payments & Credits", f"${payments['amount'].sum():,.2f}")

    st.caption(
        f"Data from {df['date'].min().date()} to {df['date'].max().date()} · "
        f"Sources: {', '.join(sorted(df['source_file'].unique()))}"
    )


def _render_category_breakdown() -> None:
    st.subheader("Spending by Category")
    payload = _unwrap(spending_by_category())
    if not payload or not payload["categories"]:
        st.info("No spend data to show.")
        return

    cat_df = pd.DataFrame(
        [{"category": k, "total": v["total"]} for k, v in payload["categories"].items()]
    )
    fig = px.pie(
        cat_df,
        names="category",
        values="total",
        hole=0.4,
        color_discrete_sequence=_CATEGORY_COLOR_SEQUENCE,
    )
    fig.update_traces(textposition="inside", textinfo="percent+label")
    st.plotly_chart(fig, use_container_width=True)


def _render_monthly_trend() -> None:
    st.subheader("Monthly Trend")
    payload = _unwrap(monthly_trend())
    if not payload or not payload["months"]:
        st.info("No spend data to show.")
        return

    rows = [
        {"month": month, "total": info["total"], "partial": info["partial_month"]}
        for month, info in sorted(payload["months"].items())
    ]
    trend_df = pd.DataFrame(rows)
    trend_df["label"] = trend_df.apply(
        lambda r: f"{r['month']} (partial)" if r["partial"] else r["month"], axis=1
    )
    fig = px.bar(trend_df, x="month", y="total", text="label")
    fig.update_traces(textposition="outside")
    fig.update_layout(yaxis_title="Total spend ($)", xaxis_title=None)
    st.plotly_chart(fig, use_container_width=True)

    if any(row["partial"] for row in rows):
        st.caption("Months marked *(partial)* don't cover the full calendar month.")


def _render_top_merchants() -> None:
    st.subheader("Top Merchants")
    payload = _unwrap(spending_by_merchant(top_n=15))
    if not payload or not payload["merchants"]:
        st.info("No spend data to show.")
        return
    merchants_df = pd.DataFrame(payload["merchants"])
    merchants_df.columns = ["Merchant", "Category", "Total ($)", "Count", "Avg ($)"]
    st.dataframe(merchants_df, use_container_width=True, hide_index=True)


def _render_recurring_charges() -> None:
    st.subheader("Recurring Charges")
    payload = _unwrap(find_recurring_charges())
    if not payload or not payload["recurring"]:
        st.info("No recurring charges detected.")
        return
    recurring_df = pd.DataFrame(payload["recurring"])
    recurring_df = recurring_df[
        ["merchant", "category", "typical_amount", "cadence_guess", "estimated_annual_cost"]
    ]
    recurring_df.columns = ["Merchant", "Category", "Typical Amount ($)", "Cadence", "Est. Annual ($)"]
    st.dataframe(recurring_df, use_container_width=True, hide_index=True)
    st.caption(
        f"Estimated total recurring spend: "
        f"${sum(r['estimated_annual_cost'] for r in payload['recurring']):,.2f} / year"
    )


def _render_transactions_table(df: pd.DataFrame) -> None:
    with st.expander("All transactions"):
        categories = sorted(c for c in df["category"].unique() if c != PAYMENTS_AND_CREDITS)
        selected = st.multiselect("Filter by category", options=categories, default=[])
        view = df if not selected else df[df["category"].isin(selected)]
        view = view.sort_values("date", ascending=False)[
            ["date", "display_name", "city", "state", "amount", "category", "txn_type", "source_file"]
        ]
        view.columns = ["Date", "Merchant", "City", "State", "Amount", "Category", "Type", "Source"]
        st.dataframe(view, use_container_width=True, hide_index=True)
