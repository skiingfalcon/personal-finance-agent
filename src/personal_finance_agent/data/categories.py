"""Spending category taxonomy and the deterministic merchant rulebook.

Categorization runs in three tiers (see ``categorizer.py``):
  1. Transaction type (payments/statement credits are never "spend").
  2. This rulebook — a curated, ordered list of regexes matched against a
     cleaned merchant string. First match wins.
  3. An LLM fallback for anything the rulebook doesn't recognize.

Keeping the rulebook in one place, as data, means the fast/free/
deterministic path handles the vast majority of real transactions and the
LLM is only ever asked about genuinely novel merchants.
"""

from __future__ import annotations

import re

# --- Special, non-spend categories -----------------------------------
# Assigned directly from txn_type in categorizer.py, never via regex match.
PAYMENTS_AND_CREDITS = "Payments & Credits"
UNCATEGORIZED = "Uncategorized"

# --- Spend categories ---------------------------------------------------
FOOD_DELIVERY = "Food Delivery & Meal Kits"
DINING = "Dining & Restaurants"
COFFEE_SNACKS = "Coffee & Snacks"
GROCERIES_ALCOHOL = "Groceries & Alcohol"
SHOPPING_RETAIL = "Shopping & Retail"
HOME_HARDWARE = "Home & Hardware"
GAS_CONVENIENCE = "Gas & Convenience"
RIDESHARE_TRANSIT = "Rideshare & Transit"
PARKING_TOLLS = "Parking & Tolls"
TRAVEL_LODGING = "Travel & Lodging"
ENTERTAINMENT = "Entertainment & Attractions"
SUBSCRIPTIONS_DIGITAL = "Subscriptions & Digital"
HEALTH_WELLNESS = "Health & Wellness"
FEES_GOVERNMENT = "Fees & Government"

ALL_CATEGORIES = [
    FOOD_DELIVERY,
    DINING,
    COFFEE_SNACKS,
    GROCERIES_ALCOHOL,
    SHOPPING_RETAIL,
    HOME_HARDWARE,
    GAS_CONVENIENCE,
    RIDESHARE_TRANSIT,
    PARKING_TOLLS,
    TRAVEL_LODGING,
    ENTERTAINMENT,
    SUBSCRIPTIONS_DIGITAL,
    HEALTH_WELLNESS,
    FEES_GOVERNMENT,
    PAYMENTS_AND_CREDITS,
    UNCATEGORIZED,
]

# Categories the LLM fallback is allowed to choose from (never the two
# special ones — those are assigned deterministically).
LLM_ASSIGNABLE_CATEGORIES = [c for c in ALL_CATEGORIES if c not in (PAYMENTS_AND_CREDITS,)]

# Ordered (pattern, category) rules. Matched against the *cleaned,
# uppercased* merchant string (see merchants.merchant_key). First match
# wins, so more specific patterns must precede general ones — note
# "AMAZON WEB SERVICES" is checked before the general "AMAZON" shopping
# rule.
_RULES: list[tuple[str, str]] = [
    # --- Subscriptions & Digital (checked early: catches "AMAZON WEB
    # SERVICES" before the general Amazon shopping rule below) ---
    (r"AMAZON WEB SERVICES", SUBSCRIPTIONS_DIGITAL),
    (r"\bNYTIMES\b", SUBSCRIPTIONS_DIGITAL),
    (r"\bWSJ\b", SUBSCRIPTIONS_DIGITAL),
    (r"APPLE\.COM", SUBSCRIPTIONS_DIGITAL),
    (r"\bGOOGLE\b", SUBSCRIPTIONS_DIGITAL),
    (r"YOUTUBE ?PREMI", SUBSCRIPTIONS_DIGITAL),
    (r"\bSLING ?TV\b", SUBSCRIPTIONS_DIGITAL),
    (r"\bADOBE\b", SUBSCRIPTIONS_DIGITAL),
    (r"UBER ONE", SUBSCRIPTIONS_DIGITAL),
    # --- Food Delivery & Meal Kits ---
    (r"DOORDA", FOOD_DELIVERY),
    (r"\bDD\s*/\s*BR\b|\bDD\b.*DOORDA", FOOD_DELIVERY),
    (r"UBER EATS", FOOD_DELIVERY),
    (r"COOKUNITY", FOOD_DELIVERY),
    # --- Dining & Restaurants ---
    (r"\bMR DAK\b", DINING),
    (r"CHICK-FIL-A|\bCFA\b", DINING),
    (r"MCDONALD", DINING),
    (r"DOMINIQUE ANS", DINING),
    (r"\bTAMBA\b", DINING),
    (r"BUKHARA", DINING),
    (r"GYMKHANA", DINING),
    (r"SHOELESS JOE", DINING),
    (r"HOMESTEAD F\s*&\s*B", DINING),
    (r"HARBOR GRILL", DINING),
    (r"PORTHOLE", DINING),
    (r"DENALI THAI", DINING),
    (r"WILD CATCH", DINING),
    (r"\bCHE!?\s*CAMBRIDG", DINING),
    (r"TROPICAL SMOO", DINING),
    (r"WATERMARK FAL", DINING),
    (r"PANEANTICO", DINING),
    (r"\bJONES BE", DINING),
    (r"THE MONK", DINING),
    (r"BREEZY'?S", DINING),
    (r"PAPA\??S ORGANI", DINING),
    (r"BOSTON \s*&", DINING),
    (r"\bMCKINLEY\b", DINING),
    (r"\bAMC\b", ENTERTAINMENT),  # placed here so AMC doesn't collide w/ dining scan order
    # --- Coffee & Snacks ---
    (r"STARBUCKS", COFFEE_SNACKS),
    (r"TIM HORTONS", COFFEE_SNACKS),
    (r"BROOKLYN ROAS", COFFEE_SNACKS),
    (r"BLUESTONE LAN", COFFEE_SNACKS),
    (r"POLAR ESPRESS", COFFEE_SNACKS),
    (r"LA BALEINE", COFFEE_SNACKS),
    (r"\bCANTEEN\b|CTLP\*?CANTEEN", COFFEE_SNACKS),
    (r"BEEF JERKY", COFFEE_SNACKS),
    # --- Groceries & Alcohol ---
    (r"MET FRESH", GROCERIES_ALCOHOL),
    (r"A FRESH MARKE", GROCERIES_ALCOHOL),
    (r"FOODTOWN", GROCERIES_ALCOHOL),
    (r"SAFEWAY", GROCERIES_ALCOHOL),
    (r"WAL-?MART", GROCERIES_ALCOHOL),
    (r"WENGER", GROCERIES_ALCOHOL),
    (r"BREEZE HILL", GROCERIES_ALCOHOL),
    (r"HALLOCK CIDER", GROCERIES_ALCOHOL),
    (r"YOUNGS SOUTHO", GROCERIES_ALCOHOL),
    (r"WINE CEL", GROCERIES_ALCOHOL),
    (r"LIQUOR", GROCERIES_ALCOHOL),
    # --- Shopping & Retail ---
    (r"AMAZON(?! WEB)|\bAMZN\b", SHOPPING_RETAIL),
    (r"\bTEMU\b", SHOPPING_RETAIL),
    (r"\bETSY\b", SHOPPING_RETAIL),
    (r"\bADIDAS\b", SHOPPING_RETAIL),
    (r"\bSTAPLES\b", SHOPPING_RETAIL),
    (r"FANATICS", SHOPPING_RETAIL),
    (r"REDLINE360", SHOPPING_RETAIL),
    (r"FIFA OFFIC", SHOPPING_RETAIL),
    (r"MOONBREW", SHOPPING_RETAIL),
    # --- Home & Hardware ---
    (r"HOME\s*DEPO", HOME_HARDWARE),
    (r"TASKRABBIT", HOME_HARDWARE),
    # --- Gas & Convenience ---
    (r"EXXONMOBIL", GAS_CONVENIENCE),
    (r"^BP\b|\bBP#", GAS_CONVENIENCE),
    (r"\bSHELL\b", GAS_CONVENIENCE),
    (r"SHEETZ", GAS_CONVENIENCE),
    (r"SUNOCO", GAS_CONVENIENCE),
    (r"CHEVRON", GAS_CONVENIENCE),
    (r"CIRCLE\s*K", GAS_CONVENIENCE),
    (r"MARATHON", GAS_CONVENIENCE),
    (r"ROYAL FARMS", GAS_CONVENIENCE),
    (r"7-ELEVEN", GAS_CONVENIENCE),
    (r"VITUS ENERGY", GAS_CONVENIENCE),
    (r"AG TRAVEL PLA", GAS_CONVENIENCE),
    # --- Rideshare & Transit ---
    (r"\bLYFT\b", RIDESHARE_TRANSIT),
    (r"^UBER$", RIDESHARE_TRANSIT),
    (r"NYCT PAYGO", RIDESHARE_TRANSIT),
    (r"AMTRAK", RIDESHARE_TRANSIT),
    (r"CROSS SOUND FERRY", RIDESHARE_TRANSIT),
    (r"ALASKA RAILRO", RIDESHARE_TRANSIT),
    (r"RAILROADERS", RIDESHARE_TRANSIT),
    # --- Parking & Tolls ---
    (r"WAY\.COM", PARKING_TOLLS),
    (r"SPOTHERO", PARKING_TOLLS),
    (r"PARKMOBILE", PARKING_TOLLS),
    (r"PARKEDIN", PARKING_TOLLS),
    (r"VICTORIA PARKING", PARKING_TOLLS),
    (r"PASSNY", PARKING_TOLLS),
    # --- Travel & Lodging ---
    (r"HILTON", TRAVEL_LODGING),
    (r"TUNNEL INN", TRAVEL_LODGING),
    (r"\bSIXT\b", TRAVEL_LODGING),
    (r"ENTERPRISE", TRAVEL_LODGING),
    (r"VIATOR", TRAVEL_LODGING),
    (r"FLIGHTLINE", TRAVEL_LODGING),
    # --- Entertainment & Attractions ---
    (r"CASINO", ENTERTAINMENT),
    (r"BELLAGIO", ENTERTAINMENT),
    (r"PARIS LV", ENTERTAINMENT),
    (r"ADLER PLANETARIUM", ENTERTAINMENT),
    (r"NIAGARA PARKS", ENTERTAINMENT),
    (r"ALASKA WILDLI", ENTERTAINMENT),
    (r"ESS-GLACIER", ENTERTAINMENT),
    (r"MAJOR MARINE", ENTERTAINMENT),
    (r"LIBERTY CRUIS", ENTERTAINMENT),
    (r"ALASKA GEOGRA", ENTERTAINMENT),
    (r"BOSTON TEA PA", ENTERTAINMENT),
    (r"CAINES HEAD", ENTERTAINMENT),
    (r"MILLERS LANDING", ENTERTAINMENT),
    (r"ST ELIAS", ENTERTAINMENT),
    # --- Health & Wellness ---
    (r"\bCVS\b", HEALTH_WELLNESS),
    (r"\bUHC\b", HEALTH_WELLNESS),
    (r"RYZE", HEALTH_WELLNESS),
    # --- Fees & Government ---
    (r"\bDMV\b", FEES_GOVERNMENT),
    (r"COLUMBIA FACU", FEES_GOVERNMENT),
    (r"FISH\s*&\s*GAME", FEES_GOVERNMENT),
]

_COMPILED_RULES = [(re.compile(pattern, re.IGNORECASE), category) for pattern, category in _RULES]


def match_category(cleaned_merchant: str) -> str | None:
    """Return the first matching category for a cleaned merchant string.

    Returns ``None`` (not ``UNCATEGORIZED``) when nothing matches, so
    callers can distinguish "no rule fired" from "explicitly
    uncategorized" and route to the LLM fallback.
    """
    for pattern, category in _COMPILED_RULES:
        if pattern.search(cleaned_merchant):
            return category
    return None
