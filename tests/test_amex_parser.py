from __future__ import annotations

import pandas as pd
import pytest

from personal_finance_agent.data.parsers import StatementFormatError, load_transactions
from personal_finance_agent.data.parsers.amex import AmexParser


def test_single_file_row_count(activity3_path):
    df = load_transactions([(activity3_path, "activity-3.csv")])
    assert len(df) == 158


def test_combined_files_row_count(activity3_path, activity4_path):
    df = load_transactions(
        [(activity3_path, "activity-3.csv"), (activity4_path, "activity-4.csv")]
    )
    assert len(df) == 302


def test_reloading_same_file_is_a_noop(activity3_path):
    df = load_transactions([(activity3_path, "activity-3.csv"), (activity3_path, "activity-3.csv")])
    assert len(df) == 158


def test_same_day_duplicate_charges_within_one_file_survive(activity4_path):
    df = load_transactions([(activity4_path, "activity-4.csv")])
    dup = df[(df["amount"] == 33.97) & (df["date"] == pd.Timestamp("2026-06-24"))]
    assert len(dup) == 2


def test_full_width_description_slicing(activity3_path):
    df = load_transactions([(activity3_path, "activity-3.csv")])
    row = df[df["description"].str.contains("PARIS LV", na=False)].iloc[0]
    assert row["merchant_raw"] == "PARIS LV CASINO FRNT"
    assert row["city"] == "LAS VEGAS"
    assert row["state"] == "NV"


def test_apple_pay_prefix_does_not_shift_fixed_width_slicing(activity3_path):
    """Regression test: the AplPay prefix counts inside Amex's 42-char fixed
    width, so slicing must happen before stripping the prefix, not after."""
    df = load_transactions([(activity3_path, "activity-3.csv")])
    row = df[df["description"].str.contains(r"BT\*DD \*DOORDA", na=False, regex=True)].iloc[0]
    assert row["city"] == "SAN FRANCISCO"
    assert row["state"] == "CA"
    assert bool(row["is_apple_pay"]) is True


def test_short_row_no_state_no_city(activity3_path):
    df = load_transactions([(activity3_path, "activity-3.csv")])
    uber_rows = df[df["merchant_raw"] == "UBER"]
    assert len(uber_rows) >= 1
    assert uber_rows.iloc[0]["city"] is None
    assert uber_rows.iloc[0]["state"] is None


def test_quoted_description_row_parses(activity4_path):
    df = load_transactions([(activity4_path, "activity-4.csv")])
    row = df[df["description"].str.contains("ETSY, INC", na=False)]
    assert len(row) == 1
    assert row.iloc[0]["amount"] == 18.49


def test_txn_type_classification(activity3_path, activity4_path):
    df = load_transactions(
        [(activity3_path, "activity-3.csv"), (activity4_path, "activity-4.csv")]
    )

    payments = df[df["description"].str.contains("PAYMENT - THANK YOU", na=False)]
    assert (payments["txn_type"] == "payment").all()

    credits_ = df[df["description"] == "Platinum Resy Credit"]
    assert len(credits_) == 1
    assert credits_.iloc[0]["txn_type"] == "statement_credit"

    refund_rows = df[df["description"].str.contains("ETSY.COM", na=False) & (df["amount"] < 0)]
    assert (refund_rows["txn_type"] == "refund").all()


def test_charges_are_positive_and_payments_negative(activity3_path):
    df = load_transactions([(activity3_path, "activity-3.csv")])
    charges = df[df["txn_type"] == "charge"]
    assert (charges["amount"] > 0).all()
    non_charges = df[df["txn_type"] != "charge"]
    assert (non_charges["amount"] < 0).all()


def test_unrecognized_format_raises():
    import io

    bad_csv = io.StringIO("Foo,Bar\n1,2\n")
    with pytest.raises(StatementFormatError):
        load_transactions([(bad_csv, "bad.csv")])


def test_empty_sources_returns_empty_frame():
    df = load_transactions([])
    assert df.empty
    assert list(df.columns) == [
        "date",
        "description",
        "merchant_raw",
        "merchant_key",
        "display_name",
        "city",
        "state",
        "is_apple_pay",
        "amount",
        "txn_type",
        "source_file",
        "month",
    ]


def test_amex_parser_registered_by_signature():
    assert AmexParser.matches({"Date", "Description", "Amount"})
    assert not AmexParser.matches({"Date", "Description", "Amount", "Balance"})
