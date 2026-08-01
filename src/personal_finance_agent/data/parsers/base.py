"""Card-agnostic statement parsing.

Each credit card issuer exports CSVs in its own shape. To keep the rest of
the app (categorizer, tools, UI) completely unaware of which card a
transaction came from, every parser normalizes its issuer's format into one
canonical schema (see ``CANONICAL_COLUMNS``). Adding support for a new
issuer means writing one new ``StatementParser`` subclass and registering
it — nothing downstream changes.
"""

from __future__ import annotations

import io
from abc import ABC, abstractmethod
from pathlib import Path
from typing import IO, Union

import pandas as pd

# Columns every parser must produce, in this order. Downstream code
# (categorizer, tools, UI) depends only on this schema, never on any
# issuer-specific column.
CANONICAL_COLUMNS = [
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

StatementSource = Union[str, Path, IO[bytes], IO[str]]


class StatementFormatError(ValueError):
    """Raised when a file doesn't match any registered issuer format."""


class StatementParser(ABC):
    """Base class for a single issuer's statement CSV format."""

    #: Human-readable issuer name, e.g. "American Express".
    name: str

    #: Exact set of column headers this parser expects. Used to detect
    #: whether a given CSV matches this issuer's export format.
    format_signature: frozenset[str]

    @classmethod
    def matches(cls, columns: set[str]) -> bool:
        """Return True if ``columns`` looks like this issuer's export."""
        return columns == set(cls.format_signature)

    @abstractmethod
    def parse(self, source: StatementSource, source_name: str) -> pd.DataFrame:
        """Parse a single statement file into the canonical schema.

        Args:
            source: Path, file-like object, or buffer containing the CSV.
            source_name: Label for this file (e.g. original filename),
                recorded in the ``source_file`` column for traceability.

        Returns:
            DataFrame with exactly ``CANONICAL_COLUMNS`` columns.
        """
        raise NotImplementedError


_PARSERS: list[type[StatementParser]] = []


def register_parser(parser_cls: type[StatementParser]) -> type[StatementParser]:
    """Class decorator: register a parser so ``detect_and_parse`` can find it."""
    _PARSERS.append(parser_cls)
    return parser_cls


def _read_header_columns(source: StatementSource) -> set[str]:
    """Peek at just the header row to identify the issuer format."""
    if isinstance(source, (str, Path)):
        header_df = pd.read_csv(source, nrows=0)
    else:
        # File-like objects: read header then rewind so parse() can re-read.
        header_df = pd.read_csv(source, nrows=0)
        source.seek(0)
    return set(header_df.columns)


def detect_parser(source: StatementSource) -> StatementParser:
    """Pick the registered parser whose format_signature matches ``source``."""
    columns = _read_header_columns(source)
    for parser_cls in _PARSERS:
        if parser_cls.matches(columns):
            return parser_cls()
    supported = ", ".join(sorted(p.name for p in _PARSERS))
    raise StatementFormatError(
        f"Unrecognized statement format with columns {sorted(columns)}. "
        f"Supported formats: {supported or '(none registered)'}."
    )


def detect_and_parse(source: StatementSource, source_name: str) -> pd.DataFrame:
    """Detect the issuer format and parse ``source`` into the canonical schema."""
    parser = detect_parser(source)
    return parser.parse(source, source_name)


def load_transactions(
    sources: list[tuple[StatementSource, str]],
) -> pd.DataFrame:
    """Load and combine multiple statement files into one canonical DataFrame.

    Args:
        sources: List of (source, source_name) pairs. ``source`` may be a
            path or a file-like object (e.g. a Streamlit UploadedFile);
            ``source_name`` is a label used for dedupe bookkeeping and
            display (typically the original filename).

    Returns:
        Combined, deduplicated, date-sorted DataFrame with
        ``CANONICAL_COLUMNS``. Empty DataFrame (correct dtypes, zero rows)
        if ``sources`` is empty.
    """
    if not sources:
        return _empty_canonical_frame()

    frames = []
    for parse_id, (source, name) in enumerate(sources):
        frame = detect_and_parse(source, name)
        frame = frame.assign(_parse_id=parse_id)
        frames.append(frame)
    combined = pd.concat(frames, ignore_index=True)
    combined = _dedupe_across_files(combined)
    combined = combined.drop(columns="_parse_id")
    combined = combined.sort_values("date", kind="stable").reset_index(drop=True)
    return combined[CANONICAL_COLUMNS]


def _dedupe_across_files(df: pd.DataFrame) -> pd.DataFrame:
    """Drop duplicate rows introduced by overlapping statement exports.

    Legitimate same-day, same-amount, same-description charges can occur
    within a single file (e.g. two identical Amazon orders). Those must
    survive. What must NOT survive is the same statement period being
    uploaded twice (e.g. re-uploading the same export, or two exports
    whose date ranges overlap).

    Strategy: number repeated (date, description, amount) rows with a
    running occurrence count computed independently *within each
    originating DataFrame* (tracked via a per-parse-call id, not the
    user-facing ``source_file`` label — two uploads can legitimately
    share a filename). Across all files, keep only one row per
    (date, description, amount, occurrence) — the effective row count
    becomes ``max`` across files rather than the sum, so re-uploading the
    same file (or an overlapping export) is a no-op, while distinct
    repeats within one file are preserved.
    """
    key_cols = ["date", "description", "amount"]
    df = df.copy()
    df["_occurrence"] = df.groupby(["_parse_id", *key_cols]).cumcount()
    deduped = df.drop_duplicates(subset=[*key_cols, "_occurrence"], keep="first")
    return deduped.drop(columns="_occurrence")


def _empty_canonical_frame() -> pd.DataFrame:
    empty = pd.DataFrame(columns=CANONICAL_COLUMNS)
    empty["date"] = pd.to_datetime(empty["date"])
    empty["amount"] = empty["amount"].astype(float)
    empty["is_apple_pay"] = empty["is_apple_pay"].astype(bool)
    empty["month"] = pd.PeriodIndex(empty["date"], freq="M")
    return empty
