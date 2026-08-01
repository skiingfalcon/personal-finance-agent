"""Issuer-specific statement parsers, normalized to a canonical schema.

Import the concrete parser modules here so their ``@register_parser``
decorators run and populate the registry as soon as this package is
imported.
"""

from personal_finance_agent.data.parsers.amex import AmexParser
from personal_finance_agent.data.parsers.base import (
    CANONICAL_COLUMNS,
    StatementFormatError,
    StatementParser,
    detect_and_parse,
    detect_parser,
    load_transactions,
)

__all__ = [
    "AmexParser",
    "CANONICAL_COLUMNS",
    "StatementFormatError",
    "StatementParser",
    "detect_and_parse",
    "detect_parser",
    "load_transactions",
]
