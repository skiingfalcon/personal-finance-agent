"""In-process holder for the currently loaded transaction DataFrame.

Strands ``@tool`` functions are plain module-level functions — they don't
receive the DataFrame as an argument, the LLM calls them with only the
parameters described in each tool's docstring. This module is the
hand-off point: the UI loads and categorizes a DataFrame, calls
``set_transactions``, and every tool call afterward reads the same data
via ``get_transactions``.

Caveat: this is a single process-wide global, so it is only correct for a
single-user, single-session deployment (which matches this project's
local Streamlit use case). The Streamlit app re-calls
``set_transactions`` at the top of every script rerun so the store always
mirrors the active session's data before any tool runs.
"""

from __future__ import annotations

import pandas as pd


class DataNotLoadedError(RuntimeError):
    """Raised when a tool is called before any transactions are loaded."""


_transactions: pd.DataFrame | None = None


def set_transactions(df: pd.DataFrame) -> None:
    """Replace the currently loaded transaction data."""
    global _transactions
    _transactions = df


def get_transactions() -> pd.DataFrame:
    """Return the currently loaded transaction DataFrame.

    Raises:
        DataNotLoadedError: if no data has been loaded yet.
    """
    if _transactions is None:
        raise DataNotLoadedError(
            "No transaction data has been loaded yet. Upload a statement CSV "
            "or load the sample data first."
        )
    return _transactions


def has_transactions() -> bool:
    return _transactions is not None and not _transactions.empty


def clear() -> None:
    """Reset the store (mainly for tests)."""
    global _transactions
    _transactions = None
