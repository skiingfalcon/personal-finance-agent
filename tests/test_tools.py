from __future__ import annotations

from personal_finance_agent.data import store
from personal_finance_agent.data.categorizer import categorize
from personal_finance_agent.data.parsers import load_transactions
from personal_finance_agent.tools import finance_tools


def _payload(result: dict):
    assert result["status"] == "success", result
    for block in result["content"]:
        if "json" in block:
            return block["json"]
    raise AssertionError(f"No json block in {result}")


def _load_into_store(activity3_path, activity4_path):
    df = load_transactions([(activity3_path, "activity-3.csv"), (activity4_path, "activity-4.csv")])
    df = categorize(df, use_llm=False)
    store.set_transactions(df)
    return df


def test_tools_error_cleanly_when_no_data_loaded():
    result = finance_tools.get_data_overview()
    assert result["status"] == "error"
    assert "loaded" in result["content"][0]["text"].lower()


def test_get_data_overview(activity3_path, activity4_path):
    _load_into_store(activity3_path, activity4_path)
    payload = _payload(finance_tools.get_data_overview())
    assert payload["transaction_count"] == 302
    assert payload["date_range"]["start"] == "2026-05-25"
    assert payload["date_range"]["end"] == "2026-07-26"


def test_spending_by_category_excludes_payments(activity3_path, activity4_path):
    _load_into_store(activity3_path, activity4_path)
    payload = _payload(finance_tools.spending_by_category())
    assert "Payments & Credits" not in payload["categories"]
    assert payload["total_spend"] > 0


def test_spending_by_merchant_top_n(activity3_path, activity4_path):
    _load_into_store(activity3_path, activity4_path)
    payload = _payload(finance_tools.spending_by_merchant(top_n=3))
    assert len(payload["merchants"]) == 3
    totals = [m["total"] for m in payload["merchants"]]
    assert totals == sorted(totals, reverse=True)


def test_find_recurring_charges_detects_nytimes(activity3_path, activity4_path):
    _load_into_store(activity3_path, activity4_path)
    payload = _payload(finance_tools.find_recurring_charges(min_occurrences=3))
    merchants = {r["merchant"] for r in payload["recurring"]}
    assert "Nytimes" in merchants


def test_search_transactions(activity3_path, activity4_path):
    _load_into_store(activity3_path, activity4_path)
    payload = _payload(finance_tools.search_transactions(query="doordash"))
    assert payload["total_matches"] > 0
    assert all("doordash" in m["description"].lower() or "doordash" in m["merchant"].lower()
               for m in payload["matches"])


def test_largest_transactions_sorted_desc(activity3_path, activity4_path):
    _load_into_store(activity3_path, activity4_path)
    payload = _payload(finance_tools.largest_transactions(n=5))
    amounts = [t["amount"] for t in payload["largest_transactions"]]
    assert amounts == sorted(amounts, reverse=True)


def test_summarize_period(activity3_path, activity4_path):
    _load_into_store(activity3_path, activity4_path)
    payload = _payload(
        finance_tools.summarize_period(start_date="2026-07-01", end_date="2026-07-31")
    )
    assert payload["total_spend"] > 0
    assert payload["vs_previous_period"]["previous_total"] > 0


def test_list_payments_and_credits(activity3_path, activity4_path):
    _load_into_store(activity3_path, activity4_path)
    payload = _payload(finance_tools.list_payments_and_credits())
    types = {item["type"] for item in payload["items"]}
    assert types <= {"payment", "statement_credit", "refund"}
    assert len(payload["items"]) > 0


def test_monthly_trend_flags_partial_months(activity3_path, activity4_path):
    _load_into_store(activity3_path, activity4_path)
    payload = _payload(finance_tools.monthly_trend())
    assert payload["months"]["2026-05"]["partial_month"] is True
    assert payload["months"]["2026-06"]["partial_month"] is False


def test_all_tools_have_docstrings_and_specs():
    for t in finance_tools.ALL_TOOLS:
        assert t.tool_spec["description"]
        assert t.tool_spec["name"]
