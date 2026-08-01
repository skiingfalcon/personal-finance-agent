"""Assign a spend category to every transaction.

Three-tier pipeline, run once per distinct ``merchant_key`` (not per row,
so a merchant with 50 transactions costs one lookup):

1. Transaction type: payments and statement credits are always
   "Payments & Credits" — they're not spend, and there's nothing to
   categorize.
2. The deterministic rulebook in ``categories.py``.
3. Anything left over is batched into a single LLM structured-output
   call, so an unfamiliar merchant costs one shared request no matter
   how many unknown merchants appear. Results are cached to disk so
   repeat runs over the same data never re-call the LLM.

The LLM step is best-effort: any failure (no AWS credentials, network
error, throttling) falls back to "Uncategorized" and logs a warning. The
dashboard must never crash because Bedrock is unreachable.
"""

from __future__ import annotations

import json
import logging
import os
import tempfile
import time
from pathlib import Path
from typing import Literal

import pandas as pd
from pydantic import BaseModel

from personal_finance_agent.data.categories import (
    LLM_ASSIGNABLE_CATEGORIES,
    PAYMENTS_AND_CREDITS,
    UNCATEGORIZED,
    match_category,
)
from personal_finance_agent.data.merchants import clean_merchant

logger = logging.getLogger(__name__)

_NON_SPEND_TXN_TYPES = {"payment", "statement_credit"}


def _cache_path() -> Path:
    override = os.getenv("PFA_CACHE_DIR")
    if override:
        base = Path(override)
    else:
        xdg = os.getenv("XDG_CACHE_HOME")
        base = Path(xdg) if xdg else Path.home() / ".cache"
    base = base / "personal-finance-agent"
    base.mkdir(parents=True, exist_ok=True)
    return base / "merchant_categories.json"


def _load_cache(path: Path) -> dict[str, dict]:
    if not path.exists():
        return {}
    try:
        with path.open("r") as f:
            return json.load(f)
    except (json.JSONDecodeError, OSError) as exc:
        logger.warning("Could not read category cache at %s: %s", path, exc)
        return {}


def _save_cache(path: Path, cache: dict[str, dict]) -> None:
    """Write the cache atomically (temp file + rename) to avoid corruption."""
    try:
        fd, tmp_name = tempfile.mkstemp(dir=path.parent, suffix=".tmp")
        with os.fdopen(fd, "w") as f:
            json.dump(cache, f, indent=2, sort_keys=True)
        os.replace(tmp_name, path)
    except OSError as exc:
        logger.warning("Could not write category cache at %s: %s", path, exc)


class MerchantAssignment(BaseModel):
    merchant_key: str
    category: Literal[tuple(LLM_ASSIGNABLE_CATEGORIES)]  # type: ignore[valid-type]


class CategorizationBatch(BaseModel):
    assignments: list[MerchantAssignment]


def _build_llm_prompt(unknowns: pd.DataFrame) -> str:
    """Build a batched categorization prompt for all unknown merchants.

    Args:
        unknowns: one row per distinct unknown merchant_key, with sample
            merchant_raw/city/state columns for context.
    """
    lines = [
        "Assign each merchant below to exactly one spend category from this list:",
        ", ".join(LLM_ASSIGNABLE_CATEGORIES) + ".",
        "",
        "Merchants (key | example raw description | city, state):",
    ]
    for _, row in unknowns.iterrows():
        location = ", ".join(v for v in (row.get("city"), row.get("state")) if v)
        lines.append(f"- {row['merchant_key']} | {row['merchant_raw']} | {location or 'unknown'}")
    lines.append("")
    lines.append(
        "Return one assignment per merchant_key listed above. If truly ambiguous, "
        f'use "{UNCATEGORIZED}".'
    )
    return "\n".join(lines)


def _categorize_unknowns_via_llm(unknowns: pd.DataFrame) -> dict[str, str]:
    """Batch-categorize unknown merchants with one LLM call.

    Returns a dict of merchant_key -> category. Never raises — on any
    failure, returns an empty dict and logs a warning, so callers fall
    back to Uncategorized.
    """
    if unknowns.empty:
        return {}
    try:
        # Imported lazily so importing this module never requires
        # strands/boto3 credentials to be configured (offline rule-only
        # categorization must work with zero AWS setup).
        from strands import Agent
        from strands.models import BedrockModel

        model = BedrockModel(
            model_id=os.getenv("PFA_MODEL_ID", "global.anthropic.claude-sonnet-4-6"),
            region_name=os.getenv("AWS_REGION", "us-east-1"),
            temperature=0.0,
        )
        agent = Agent(model=model, callback_handler=None)
        prompt = _build_llm_prompt(unknowns)
        result = agent(prompt, structured_output_model=CategorizationBatch)
        batch = result.structured_output
        if batch is None:
            logger.warning("LLM categorization returned no structured output.")
            return {}
        valid_keys = set(unknowns["merchant_key"])
        return {
            a.merchant_key: a.category
            for a in batch.assignments
            if a.merchant_key in valid_keys
        }
    except Exception:  # noqa: BLE001 - categorization must never crash the app
        logger.warning("LLM categorization failed; leaving merchants Uncategorized.", exc_info=True)
        return {}


def categorize(df: pd.DataFrame, use_llm: bool = True) -> pd.DataFrame:
    """Return a copy of ``df`` with a ``category`` column added.

    Args:
        df: canonical transaction DataFrame (see data/parsers/base.py).
        use_llm: if False, skip the LLM fallback entirely and leave
            unrecognized merchants as "Uncategorized" — lets the
            dashboard run fully offline with zero AWS calls.
    """
    df = df.copy()
    if df.empty:
        df["category"] = pd.Series(dtype=str)
        return df

    cache_path = _cache_path()
    cache = _load_cache(cache_path)

    categories: dict[str, str] = {}
    unknown_keys: set[str] = set()

    for key, group in df.groupby("merchant_key"):
        txn_type = group["txn_type"].iloc[0]
        if txn_type in _NON_SPEND_TXN_TYPES:
            categories[key] = PAYMENTS_AND_CREDITS
            continue
        if key in cache:
            categories[key] = cache[key]["category"]
            continue
        rule_hit = match_category(clean_merchant(group["merchant_raw"].iloc[0]))
        if rule_hit is not None:
            categories[key] = rule_hit
            cache[key] = {"category": rule_hit, "source": "rule", "ts": None}
            continue
        unknown_keys.add(key)

    if unknown_keys and use_llm:
        unknowns_df = (
            df[df["merchant_key"].isin(unknown_keys)]
            .groupby("merchant_key")
            .first()
            .reset_index()[["merchant_key", "merchant_raw", "city", "state"]]
        )
        llm_results = _categorize_unknowns_via_llm(unknowns_df)
        for key in unknown_keys:
            category = llm_results.get(key, UNCATEGORIZED)
            categories[key] = category
            cache[key] = {
                "category": category,
                "source": "llm" if key in llm_results else "llm_failed",
                "ts": None,
            }
    else:
        for key in unknown_keys:
            categories[key] = UNCATEGORIZED

    _save_cache(cache_path, cache)

    df["category"] = df["merchant_key"].map(categories).fillna(UNCATEGORIZED)
    return df
