from __future__ import annotations

from pathlib import Path

import pytest

SAMPLE_DATA_DIR = Path(__file__).resolve().parents[1] / "sample_data"


@pytest.fixture
def activity3_path() -> str:
    return str(SAMPLE_DATA_DIR / "activity-3.csv")


@pytest.fixture
def activity4_path() -> str:
    return str(SAMPLE_DATA_DIR / "activity-4.csv")


@pytest.fixture(autouse=True)
def isolated_cache_dir(tmp_path, monkeypatch):
    """Every test gets its own category cache dir, never the user's real one."""
    monkeypatch.setenv("PFA_CACHE_DIR", str(tmp_path / "cache"))


@pytest.fixture(autouse=True)
def clear_store():
    """Reset the shared transaction store before and after each test."""
    from personal_finance_agent.data import store

    store.clear()
    yield
    store.clear()
