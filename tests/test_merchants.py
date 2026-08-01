from __future__ import annotations

import pytest

from personal_finance_agent.data.merchants import merchant_key


@pytest.mark.parametrize(
    "raw,expected",
    [
        ("BT*DD *DOORDA", "DOORDA"),
        ("DD *DOORDASH", "DOORDASH"),
        ("TST* TAMBA - TOWNS S", "TAMBA - TOWNS S"),
        ("BP#5453345VERRAZANO", "BP"),
        ("DD/BR #304361", "DD/BR"),
        ("CTLP*CANTEEN", "CANTEEN"),
    ],
)
def test_processor_prefix_and_store_number_stripped(raw, expected):
    assert merchant_key(raw) == expected


def test_etsy_variants_converge_on_one_key():
    variants = ["ETSY, INC.   BROOKLY", "ETSY.COM*SEED", "ETSY.COM*THEG", "ETSY.COM*MULT"]
    keys = {merchant_key(v) for v in variants}
    assert keys == {"ETSY"}


def test_spothero_variants_converge():
    assert merchant_key("SPOTHERO 844-") == merchant_key("SPOTHERO 844-")
    assert merchant_key("SPOTHERO 844-") == "SPOTHERO"


def test_key_is_stable_and_deterministic():
    raw = "AMAZON MARKEPLACE NA"
    assert merchant_key(raw) == merchant_key(raw)
