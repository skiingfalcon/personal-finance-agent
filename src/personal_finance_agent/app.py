"""Personal Finance Agent — Streamlit application.

Upload one or more American Express statement CSV exports (or load the
bundled sample data) to get a spending dashboard, plus a chat panel to
ask the finance agent follow-up questions.
"""

from __future__ import annotations

from pathlib import Path

import streamlit as st
from dotenv import load_dotenv

from personal_finance_agent.data import store
from personal_finance_agent.data.categorizer import categorize
from personal_finance_agent.data.parsers import StatementFormatError, load_transactions
from personal_finance_agent.ui.chat import render_chat
from personal_finance_agent.ui.dashboard import render_dashboard

load_dotenv()

SAMPLE_DATA_DIR = Path(__file__).resolve().parents[2] / "sample_data"


def main() -> None:
    st.set_page_config(page_title="Personal Finance Agent", layout="wide")
    st.title("💳 Personal Finance Agent")

    _render_sidebar()

    if "transactions" not in st.session_state:
        st.info("Upload a statement CSV or click **Load sample data** in the sidebar to get started.")
        return

    # Re-sync the module-level tool store with this session's data on
    # every rerun, since Streamlit shares module globals across sessions.
    store.set_transactions(st.session_state.transactions)

    dashboard_tab, chat_tab = st.tabs(["📊 Dashboard", "💬 Chat"])
    with dashboard_tab:
        render_dashboard(st.session_state.transactions)
    with chat_tab:
        render_chat()


def _render_sidebar() -> None:
    with st.sidebar:
        st.header("Data")
        use_llm = st.toggle(
            "Use LLM for unknown merchants",
            value=True,
            help="Off = fully offline categorization using rules only. "
            "On = uncategorized merchants are sent to Bedrock in one batch "
            "and cached (requires AWS credentials).",
        )

        uploaded_files = st.file_uploader(
            "Upload statement CSV(s)", type="csv", accept_multiple_files=True
        )
        if uploaded_files:
            _load_and_store(
                [(f, f.name) for f in uploaded_files], use_llm=use_llm, label="uploaded files"
            )

        st.divider()
        if st.button("Load sample data", use_container_width=True):
            sample_files = sorted(SAMPLE_DATA_DIR.glob("*.csv"))
            if not sample_files:
                st.error(f"No sample CSVs found in {SAMPLE_DATA_DIR}")
            else:
                _load_and_store(
                    [(str(p), p.name) for p in sample_files], use_llm=use_llm, label="sample data"
                )

        if "transactions" in st.session_state:
            st.divider()
            if st.button("Clear loaded data", use_container_width=True):
                del st.session_state["transactions"]
                store.clear()
                st.rerun()


def _load_and_store(sources: list, use_llm: bool, label: str) -> None:
    try:
        with st.spinner(f"Parsing {label}..."):
            df = load_transactions(sources)
        if df.empty:
            st.warning("No transactions found in the provided file(s).")
            return
        with st.spinner("Categorizing transactions..."):
            df = categorize(df, use_llm=use_llm)
        st.session_state.transactions = df
        st.success(f"Loaded {len(df)} transactions from {label}.")
        st.rerun()
    except StatementFormatError as exc:
        st.error(str(exc))


if __name__ == "__main__":
    main()
