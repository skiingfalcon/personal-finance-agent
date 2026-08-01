"""Parser for American Express online statement CSV exports.

Format: three columns, ``Date,Description,Amount``. Dates are
``MM/DD/YYYY``, newest first. Amounts follow Amex's convention: a
**positive** amount is a charge (money spent); a **negative** amount is a
card payment, a statement credit, or a merchant refund.

The ``Description`` field is fixed-width when it reaches the full 42
characters exported by Amex: merchant name in columns [0:20), city in
[20:40), 2-letter state code in [40:42). Shorter descriptions (special
rows like "ONLINE PAYMENT - THANK YOU", or merchants with very short
names) don't have city/state and are handled by a fallback ladder.
"""

from __future__ import annotations

import re

import pandas as pd

from personal_finance_agent.data.merchants import clean_merchant, display_name, merchant_key
from personal_finance_agent.data.parsers.base import (
    CANONICAL_COLUMNS,
    StatementParser,
    StatementSource,
    register_parser,
)

_APPLE_PAY_PREFIX = re.compile(r"^AplPay\s+", flags=re.IGNORECASE)
_PAYMENT_RE = re.compile(r"^(ONLINE|MOBILE) PAYMENT - THANK YOU", flags=re.IGNORECASE)
_STATEMENT_CREDIT_RE = re.compile(r"^Platinum .*Credit$", flags=re.IGNORECASE)
_STATE_RE = re.compile(r"^[A-Z]{2}$")


def _split_description(desc: str) -> tuple[str, str | None, str | None]:
    """Split a raw description into (merchant, city, state).

    The fixed-width columns are relative to the *original* description,
    including any "AplPay " prefix (Amex counts it as part of the
    20-char merchant field) — so this must run on ``desc`` before the
    prefix is stripped, otherwise every Apple Pay row's city/state slice
    shifts left by 7 characters and gets mangled.

    Fallback ladder, from most to least specific:
    1. Full 42-char fixed width with a valid 2-letter state in [40:42).
    2. Longer than 20 chars: merchant = [0:20), city = rest (no state).
    3. Otherwise: the whole string is the merchant, no city/state.
    """
    if len(desc) >= 42 and _STATE_RE.match(desc[40:42]):
        merchant = desc[0:20].strip()
        city = desc[20:40].strip()
        state = desc[40:42].strip()
        return merchant, (city or None), state

    if len(desc) > 20:
        merchant = desc[0:20].strip()
        city = desc[20:].strip()
        return merchant, (city or None), None

    return desc.strip(), None, None


def _classify_txn_type(description: str, amount: float) -> str:
    if _PAYMENT_RE.match(description):
        return "payment"
    if _STATEMENT_CREDIT_RE.match(description):
        return "statement_credit"
    if amount < 0:
        return "refund"
    return "charge"


@register_parser
class AmexParser(StatementParser):
    """Parses American Express `Date,Description,Amount` CSV exports."""

    name = "American Express"
    format_signature = frozenset({"Date", "Description", "Amount"})

    def parse(self, source: StatementSource, source_name: str) -> pd.DataFrame:
        raw = pd.read_csv(source, dtype={"Description": str})
        missing = self.format_signature - set(raw.columns)
        if missing:
            raise ValueError(f"Amex CSV missing expected columns: {sorted(missing)}")

        rows = []
        for _, row in raw.iterrows():
            description = str(row["Description"])
            amount = float(row["Amount"])
            date = pd.to_datetime(row["Date"], format="%m/%d/%Y")

            is_apple_pay = bool(_APPLE_PAY_PREFIX.match(description))
            # Slice on the ORIGINAL description: Amex's fixed-width
            # columns include the "AplPay " prefix, so stripping it
            # before slicing would shift city/state left by 7 chars.
            merchant_field, city, state = _split_description(description)
            merchant_raw = _APPLE_PAY_PREFIX.sub("", merchant_field).strip()
            txn_type = _classify_txn_type(description, amount)

            if txn_type in ("payment", "statement_credit"):
                key = txn_type
                name = description.strip()
            else:
                cleaned = clean_merchant(merchant_raw)
                key = merchant_key(merchant_raw)
                name = display_name(key) if key else cleaned

            rows.append(
                {
                    "date": date,
                    "description": description,
                    "merchant_raw": merchant_raw,
                    "merchant_key": key,
                    "display_name": name,
                    "city": city,
                    "state": state,
                    "is_apple_pay": is_apple_pay,
                    "amount": amount,
                    "txn_type": txn_type,
                    "source_file": source_name,
                }
            )

        df = pd.DataFrame(rows)
        if df.empty:
            df = pd.DataFrame(columns=[c for c in CANONICAL_COLUMNS if c != "month"])
        df["month"] = pd.PeriodIndex(df["date"], freq="M")
        return df[CANONICAL_COLUMNS]
