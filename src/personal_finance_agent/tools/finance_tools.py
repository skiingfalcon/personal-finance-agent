"""Strands tools for analyzing categorized card transactions.

Every tool here is issuer-agnostic: they operate purely on the canonical
transaction schema produced by ``data/parsers`` and the ``category``
column added by ``data/categorizer``. Nothing in this module knows or
cares which card issuer the data came from — adding support for a new
card format never requires touching this file.

All tools read from the shared ``data.store`` (the DataFrame currently
loaded in the UI) and return JSON-serializable dicts wrapped as
``{"status": "success"|"error", "content": [{"json": ...}]}`` so the
agent can reliably reason over the results. Docstrings double as the
tool's spec shown to the LLM — keep them precise.
"""

from __future__ import annotations

import functools
from datetime import timedelta
from typing import Any

import pandas as pd
from strands import tool

from personal_finance_agent.data.categories import PAYMENTS_AND_CREDITS
from personal_finance_agent.data.store import DataNotLoadedError, get_transactions

_MONEY_DECIMALS = 2


def _error(message: str) -> dict[str, Any]:
    return {"status": "error", "content": [{"text": message}]}


def _success(payload: Any) -> dict[str, Any]:
    return {"status": "success", "content": [{"json": payload}]}


def _round(value: float) -> float:
    return round(float(value), _MONEY_DECIMALS)


def _spend_frame() -> pd.DataFrame:
    """Transactions that count as spend: charges netted against refunds.

    Excludes card payments and statement credits entirely (they aren't
    spend on anything, they're how the balance gets paid down or
    reimbursed).
    """
    df = get_transactions()
    return df[df["txn_type"].isin(["charge", "refund"])]


def _filter_date_range(
    df: pd.DataFrame, start_date: str | None, end_date: str | None
) -> pd.DataFrame:
    if start_date:
        df = df[df["date"] >= pd.Timestamp(start_date)]
    if end_date:
        df = df[df["date"] <= pd.Timestamp(end_date)]
    return df


def _with_data_or_error(fn):
    """Decorator: catch DataNotLoadedError uniformly across all tools.

    Uses functools.wraps so `inspect.signature`/`@tool` still see the
    wrapped function's real parameters (not `*args, **kwargs`) — the
    @tool decorator builds the LLM-facing input schema from the
    signature, so losing it would hide every tool's real arguments.
    """

    @functools.wraps(fn)
    def wrapper(*args, **kwargs):
        try:
            return fn(*args, **kwargs)
        except DataNotLoadedError as exc:
            return _error(str(exc))

    return wrapper


@tool
@_with_data_or_error
def get_data_overview() -> dict:
    """Get a high-level overview of the currently loaded transaction data.

    Returns the source files loaded, total transaction count, date range
    covered, total charges/refunds/payments, and the list of spend
    categories present. Call this first to orient yourself before
    answering questions about spending.
    """
    df = get_transactions()
    charges = df[df["txn_type"] == "charge"]
    refunds = df[df["txn_type"] == "refund"]
    payments = df[df["txn_type"].isin(["payment", "statement_credit"])]

    payload = {
        "source_files": sorted(df["source_file"].unique().tolist()),
        "transaction_count": int(len(df)),
        "date_range": {
            "start": df["date"].min().date().isoformat(),
            "end": df["date"].max().date().isoformat(),
        },
        "total_charges": _round(charges["amount"].sum()),
        "total_refunds": _round(refunds["amount"].sum()),
        "total_payments_and_credits": _round(payments["amount"].sum()),
        "net_spend": _round(charges["amount"].sum() + refunds["amount"].sum()),
        "categories": sorted(
            c for c in df["category"].unique().tolist() if c != PAYMENTS_AND_CREDITS
        ),
    }
    return _success(payload)


@tool
@_with_data_or_error
def spending_by_category(start_date: str | None = None, end_date: str | None = None) -> dict:
    """Get total spend broken down by category, optionally within a date range.

    Refunds are netted against their merchant's category. Card payments
    and statement credits are excluded (they aren't spend).

    Args:
        start_date: Optional ISO date (YYYY-MM-DD) to filter from, inclusive.
        end_date: Optional ISO date (YYYY-MM-DD) to filter to, inclusive.

    Returns:
        Per-category totals with amount, transaction count, and percent
        of total spend in the filtered range.
    """
    df = _filter_date_range(_spend_frame(), start_date, end_date)
    if df.empty:
        return _success({"categories": {}, "total_spend": 0.0})

    grouped = df.groupby("category")["amount"].agg(total="sum", count="count")
    total_spend = grouped["total"].sum()

    categories = {
        category: {
            "total": _round(row["total"]),
            "count": int(row["count"]),
            "pct_of_spend": _round(100 * row["total"] / total_spend) if total_spend else 0.0,
        }
        for category, row in grouped.sort_values("total", ascending=False).iterrows()
    }
    return _success({"categories": categories, "total_spend": _round(total_spend)})


@tool
@_with_data_or_error
def monthly_trend(category: str | None = None) -> dict:
    """Get total spend per month, optionally filtered to one category.

    Flags the first and last month in the data as "partial" when they
    don't start on the 1st or end on the last day of the month, so you
    don't mistake a partial month for a genuinely low-spend month.

    Args:
        category: Optional exact category name to filter to (see
            get_data_overview or spending_by_category for valid values).
    """
    df = _spend_frame()
    if category:
        df = df[df["category"] == category]
    if df.empty:
        return _success({"months": {}})

    grouped = df.groupby("month")["amount"].agg(total="sum", count="count").sort_index()

    min_date, max_date = df["date"].min(), df["date"].max()
    months = {}
    for period, row in grouped.iterrows():
        month_start = period.start_time
        month_end = period.end_time.normalize()
        is_partial = (period == grouped.index.min() and min_date > month_start) or (
            period == grouped.index.max() and max_date < month_end
        )
        months[str(period)] = {
            "total": _round(row["total"]),
            "count": int(row["count"]),
            "partial_month": bool(is_partial),
        }
    return _success({"months": months})


@tool
@_with_data_or_error
def spending_by_merchant(
    top_n: int = 10,
    category: str | None = None,
    start_date: str | None = None,
    end_date: str | None = None,
) -> dict:
    """Get the top merchants by total spend, optionally filtered.

    Args:
        top_n: Number of top merchants to return, ranked by total spend.
        category: Optional exact category name to filter to.
        start_date: Optional ISO date (YYYY-MM-DD) to filter from, inclusive.
        end_date: Optional ISO date (YYYY-MM-DD) to filter to, inclusive.
    """
    df = _filter_date_range(_spend_frame(), start_date, end_date)
    if category:
        df = df[df["category"] == category]
    if df.empty:
        return _success({"merchants": []})

    grouped = (
        df.groupby(["merchant_key", "display_name", "category"])["amount"]
        .agg(total="sum", count="count")
        .reset_index()
        .sort_values("total", ascending=False)
        .head(top_n)
    )
    merchants = [
        {
            "merchant": row["display_name"],
            "category": row["category"],
            "total": _round(row["total"]),
            "count": int(row["count"]),
            "avg": _round(row["total"] / row["count"]),
        }
        for _, row in grouped.iterrows()
    ]
    return _success({"merchants": merchants})


@tool
@_with_data_or_error
def find_recurring_charges(min_occurrences: int = 3) -> dict:
    """Find likely recurring/subscription charges (e.g. streaming, tolls, memberships).

    A merchant is flagged as recurring when it appears in at least
    ``min_occurrences`` distinct months with a consistent charge amount
    (low variation between charges). Returns the typical amount, how many
    months it was seen, first/last seen dates, a cadence guess, and an
    estimated annual cost.

    Args:
        min_occurrences: Minimum number of distinct months a merchant
            must appear in to be considered recurring.
    """
    df = get_transactions()
    charges = df[df["txn_type"] == "charge"]
    if charges.empty:
        return _success({"recurring": []})

    recurring = []
    for (key, name, category), group in charges.groupby(
        ["merchant_key", "display_name", "category"]
    ):
        distinct_months = group["month"].nunique()
        if distinct_months < min_occurrences:
            continue
        amounts = group["amount"]
        mean_amount = amounts.mean()
        coeff_of_variation = (amounts.std(ddof=0) / mean_amount) if mean_amount else 0.0
        is_stable_amount = coeff_of_variation < 0.15 or amounts.nunique() == 1
        if not is_stable_amount:
            continue

        span_days = (group["date"].max() - group["date"].min()).days
        occurrences = len(group)
        cadence = "weekly" if span_days and occurrences / max(span_days / 7, 1) >= 0.8 else "monthly"

        recurring.append(
            {
                "merchant": name,
                "category": category,
                "typical_amount": _round(mean_amount),
                "months_seen": int(distinct_months),
                "occurrences": int(occurrences),
                "first_seen": group["date"].min().date().isoformat(),
                "last_seen": group["date"].max().date().isoformat(),
                "cadence_guess": cadence,
                "estimated_annual_cost": _round(
                    mean_amount * (52 if cadence == "weekly" else 12)
                ),
            }
        )

    recurring.sort(key=lambda r: r["estimated_annual_cost"], reverse=True)
    return _success({"recurring": recurring})


@tool
@_with_data_or_error
def search_transactions(query: str, limit: int = 50) -> dict:
    """Search all transactions (charges, refunds, payments) by merchant, description, or city.

    Case-insensitive substring match against description, merchant name,
    and city. Useful for questions like "how much did I spend at Uber"
    or "find my Alaska trip charges".

    Args:
        query: Text to search for.
        limit: Maximum number of matching rows to return.
    """
    df = get_transactions()
    mask = (
        df["description"].str.contains(query, case=False, na=False)
        | df["display_name"].str.contains(query, case=False, na=False)
        | df["city"].str.contains(query, case=False, na=False)
    )
    matches = df[mask].sort_values("date", ascending=False).head(limit)
    results = [
        {
            "date": row["date"].date().isoformat(),
            "merchant": row["display_name"],
            "description": row["description"],
            "city": row["city"],
            "state": row["state"],
            "amount": _round(row["amount"]),
            "category": row["category"],
            "txn_type": row["txn_type"],
        }
        for _, row in matches.iterrows()
    ]
    return _success({"matches": results, "total_matches": int(mask.sum())})


@tool
@_with_data_or_error
def largest_transactions(
    n: int = 10, start_date: str | None = None, end_date: str | None = None
) -> dict:
    """Get the largest individual charges, optionally within a date range.

    Args:
        n: Number of top charges to return.
        start_date: Optional ISO date (YYYY-MM-DD) to filter from, inclusive.
        end_date: Optional ISO date (YYYY-MM-DD) to filter to, inclusive.
    """
    df = _filter_date_range(get_transactions(), start_date, end_date)
    charges = df[df["txn_type"] == "charge"].sort_values("amount", ascending=False).head(n)
    results = [
        {
            "date": row["date"].date().isoformat(),
            "merchant": row["display_name"],
            "amount": _round(row["amount"]),
            "category": row["category"],
        }
        for _, row in charges.iterrows()
    ]
    return _success({"largest_transactions": results})


@tool
@_with_data_or_error
def summarize_period(start_date: str, end_date: str) -> dict:
    """Summarize spending for a specific date range, compared to the prior equal-length period.

    Returns total spend, top 5 categories, top 5 merchants, the single
    largest transaction, total refunds/credits received, and the percent
    change versus the immediately preceding period of the same length
    (useful for "how did this month compare to last month"-style
    questions).

    Args:
        start_date: ISO date (YYYY-MM-DD), inclusive.
        end_date: ISO date (YYYY-MM-DD), inclusive.
    """
    df = get_transactions()
    start_ts, end_ts = pd.Timestamp(start_date), pd.Timestamp(end_date)
    period_days = (end_ts - start_ts).days + 1

    current = _filter_date_range(_spend_frame(), start_date, end_date)
    prev_end = start_ts - timedelta(days=1)
    prev_start = prev_end - timedelta(days=period_days - 1)
    previous = _filter_date_range(_spend_frame(), prev_start.date().isoformat(), prev_end.date().isoformat())

    current_total = current["amount"].sum()
    previous_total = previous["amount"].sum()
    pct_change = (
        _round(100 * (current_total - previous_total) / previous_total)
        if previous_total
        else None
    )

    top_categories = (
        current.groupby("category")["amount"].sum().sort_values(ascending=False).head(5)
    )
    top_merchants = (
        current.groupby("display_name")["amount"].sum().sort_values(ascending=False).head(5)
    )
    charges_only = current[current["txn_type"] == "charge"]
    largest = charges_only.loc[charges_only["amount"].idxmax()] if not charges_only.empty else None

    refunds_and_credits = _filter_date_range(get_transactions(), start_date, end_date)
    refunds_and_credits = refunds_and_credits[
        refunds_and_credits["txn_type"].isin(["refund", "statement_credit"])
    ]

    payload = {
        "period": {"start": start_date, "end": end_date},
        "total_spend": _round(current_total),
        "vs_previous_period": {
            "previous_period": {
                "start": prev_start.date().isoformat(),
                "end": prev_end.date().isoformat(),
            },
            "previous_total": _round(previous_total),
            "pct_change": pct_change,
        },
        "top_categories": {k: _round(v) for k, v in top_categories.items()},
        "top_merchants": {k: _round(v) for k, v in top_merchants.items()},
        "largest_transaction": (
            {
                "merchant": largest["display_name"],
                "amount": _round(largest["amount"]),
                "date": largest["date"].date().isoformat(),
            }
            if largest is not None
            else None
        ),
        "refunds_and_credits_received": _round(refunds_and_credits["amount"].sum()),
    }
    return _success(payload)


@tool
@_with_data_or_error
def list_payments_and_credits() -> dict:
    """List all card payments, statement credits, and refunds (non-spend transactions).

    Useful for confirming whether a card payment posted, or checking
    statement credits and refunds received.
    """
    df = get_transactions()
    non_spend = df[df["txn_type"].isin(["payment", "statement_credit", "refund"])].sort_values(
        "date", ascending=False
    )
    results = [
        {
            "date": row["date"].date().isoformat(),
            "description": row["description"],
            "amount": _round(row["amount"]),
            "type": row["txn_type"],
        }
        for _, row in non_spend.iterrows()
    ]
    return _success({"items": results})


ALL_TOOLS = [
    get_data_overview,
    spending_by_category,
    monthly_trend,
    spending_by_merchant,
    find_recurring_charges,
    search_transactions,
    largest_transactions,
    summarize_period,
    list_payments_and_credits,
]
