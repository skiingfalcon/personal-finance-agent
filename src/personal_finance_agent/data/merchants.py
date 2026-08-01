"""Turn messy, truncated merchant strings into stable lookup keys.

Card statement exports truncate and mangle merchant names in inconsistent
ways (point-of-sale processor prefixes, store numbers, order-id suffixes,
Apple Pay wrapping, fixed-width truncation). ``merchant_key`` normalizes a
raw merchant string into a stable key that:

- Groups the same real-world merchant together even when the raw text
  differs slightly between transactions (e.g. two different DoorDash
  truncations should produce the same key).
- Is used as the cache key for categorization, so it must be a pure,
  deterministic function of the input string — no I/O, no randomness.

It intentionally does not need to be pretty (that's what ``display_name``
is for) — only stable.
"""

from __future__ import annotations

import re

# Payment-processor / point-of-sale prefixes that appear before the real
# merchant name. Order matters: longer/more specific patterns first.
_PROCESSOR_PREFIXES = [
    r"^TST\*\s*",  # Toast POS: "TST* TAMBA - TOWNS"
    r"^SP\s+",  # generic storefront prefix: "SP MOONBREW"
    r"^BT\*",  # "BT*DD *DOORDASH" (Apple Pay / bank transfer wrapper)
    r"^FSP\*",  # "FSP*VICTORIA PARKING"
    r"^FRG\*",  # "FRG*FANATICS"
    r"^CTLP\*",  # "CTLP*CANTEEN", "CTLP*AIRLINE"
    r"^FH\*\s*",  # "FH* ST ELIAS", "FH* MILLERS LANDING"
    r"^D J\*",  # "D J*WSJ ONLINE"
    r"^PY\s*\*",  # "PY *KBC06", "PY *SLED DOG"
    r"^SQ\s*\*",  # Square
    r"^DD\s*\*",  # "DD *DOORDASH" (non-BT variant)
]

# Trailing junk to strip after the merchant name: store/order numbers,
# phone-number fragments (full or truncated), and truncated order-id
# suffixes. Order matters: applied top to bottom, repeatedly.
_TRAILING_JUNK = [
    r"\s*#\s*\d{2,}.*$",  # "STAPLES 00147" / "DD/BR #304361" -> before number
    r"\s*\d{3}-\d{3}-\d{4}.*$",  # full phone numbers
    r"\s*\d{2,4}-$",  # truncated phone-fragment tail: "SPOTHERO 844-" -> "SPOTHERO"
    r"\*[A-Z0-9]{2,}$",  # order-id suffix: "ETSY.COM*SEED..." -> "ETSY.COM"
]

# Known multi-word legal suffixes that show up mid-truncation and should
# be dropped so all variants of a merchant collapse to one key, e.g.
# "ETSY, INC." and "ETSY.COM*SEED..." both become "ETSY".
_LEGAL_SUFFIXES = re.compile(r"[,.]?\s*(INC\.?|LLC\.?|CO\.?|CORP\.?)\b.*$", re.IGNORECASE)
_DOTCOM_SUFFIX = re.compile(r"\.COM\b.*$", re.IGNORECASE)


def clean_merchant(raw: str) -> str:
    """Strip Apple Pay wrapper, processor prefixes, and known junk.

    Returns the merchant substring with prefixes/suffixes removed but
    otherwise unmodified casing/spacing (still "raw-ish"). Use
    ``merchant_key`` for a normalized lookup key.
    """
    text = raw.strip()
    for pattern in _PROCESSOR_PREFIXES:
        text = re.sub(pattern, "", text, flags=re.IGNORECASE)
    return text.strip()


def merchant_key(raw: str) -> str:
    """Derive a stable, cache-safe key for a raw merchant string.

    Steps: strip processor prefixes, strip trailing store numbers / phone
    fragments / order-id suffixes / legal & domain suffixes, uppercase,
    collapse whitespace and punctuation runs. Deterministic — same input
    always yields same key.
    """
    text = clean_merchant(raw).upper()
    # Apply trailing-junk patterns repeatedly: stripping one suffix can
    # expose another (e.g. an order-id suffix sitting after a store
    # number that only appears once the first strip removes trailing
    # whitespace).
    for _ in range(3):
        stripped = text
        for pattern in _TRAILING_JUNK:
            stripped = re.sub(pattern, "", stripped)
        if stripped == text:
            break
        text = stripped
    # Collapse known legal-entity / dot-com suffixes so variants of the
    # same merchant (e.g. "ETSY, INC." vs "ETSY.COM*SEED...") converge on
    # one key. Try legal suffix first (handles "X, INC."), then a bare
    # ".COM" tail if nothing was stripped.
    without_legal = _LEGAL_SUFFIXES.sub("", text)
    text = without_legal if without_legal.strip() else text
    without_dotcom = _DOTCOM_SUFFIX.sub("", text)
    text = without_dotcom if without_dotcom.strip() else text
    # Collapse repeated whitespace and stray punctuation left over from
    # truncation (e.g. trailing "-", "#", "*", ",").
    text = re.sub(r"[\s\-_/#*,.]+$", "", text)
    text = re.sub(r"\s+", " ", text)
    text = text.strip()
    return text or raw.strip().upper()


def display_name(key: str) -> str:
    """Human-friendly title-cased version of a merchant key, for UI display."""
    # Title-case but keep common short acronyms upper (DMV, WSJ, CVS, ...).
    words = key.split(" ")
    out = []
    for word in words:
        if len(word) <= 4 and word.isalpha() and word.isupper():
            out.append(word)
        else:
            out.append(word.capitalize())
    return " ".join(out)
