"""Chat panel: ask the finance agent follow-up questions about spending."""

from __future__ import annotations

import streamlit as st

from personal_finance_agent.agent import create_finance_agent

SUGGESTED_QUESTIONS = [
    "What are my recurring subscriptions?",
    "Where did I spend the most last month?",
    "What was my biggest single purchase?",
]


def render_chat() -> None:
    """Render the chat panel. Assumes transaction data is already loaded."""
    if "chat_messages" not in st.session_state:
        st.session_state.chat_messages = []

    for message in st.session_state.chat_messages:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])

    if not st.session_state.chat_messages:
        st.caption("Try asking:")
        cols = st.columns(len(SUGGESTED_QUESTIONS))
        for col, question in zip(cols, SUGGESTED_QUESTIONS):
            if col.button(question, use_container_width=True):
                _handle_user_message(question)
                st.rerun()

    prompt = st.chat_input("Ask about your spending...")
    if prompt:
        _handle_user_message(prompt)
        st.rerun()


def _handle_user_message(prompt: str) -> None:
    st.session_state.chat_messages.append({"role": "user", "content": prompt})

    if "agent" not in st.session_state:
        try:
            st.session_state.agent = create_finance_agent()
        except Exception as exc:  # noqa: BLE001
            st.session_state.chat_messages.append(
                {
                    "role": "assistant",
                    "content": (
                        "Couldn't start the chat agent — check that AWS credentials with "
                        f"Bedrock access are configured.\n\n```\n{exc}\n```"
                    ),
                }
            )
            return

    try:
        with st.spinner("Thinking..."):
            result = st.session_state.agent(prompt)
        st.session_state.chat_messages.append({"role": "assistant", "content": str(result)})
    except Exception as exc:  # noqa: BLE001
        st.session_state.chat_messages.append(
            {
                "role": "assistant",
                "content": (
                    "Something went wrong answering that — check your AWS credentials and "
                    f"Bedrock model access.\n\n```\n{exc}\n```"
                ),
            }
        )
