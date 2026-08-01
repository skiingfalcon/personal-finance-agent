"""Factory for the personal finance chat agent.

The agent never sees raw transaction rows — it only has access to the
deterministic pandas tools in ``tools/finance_tools.py``, which read from
the shared ``data.store``. This keeps every number the agent reports
traceable to a tool call rather than an LLM guess.
"""

from __future__ import annotations

import os

from strands import Agent
from strands.agent.conversation_manager import SlidingWindowConversationManager
from strands.models import BedrockModel

from personal_finance_agent.data.categories import ALL_CATEGORIES
from personal_finance_agent.tools import ALL_TOOLS

DEFAULT_MODEL_ID = "global.anthropic.claude-sonnet-4-6"

SYSTEM_PROMPT = f"""You are a personal spending analyst. You help the user understand
where their money goes based on their credit card transaction history.

Data model:
- Every transaction has a category, one of: {", ".join(ALL_CATEGORIES)}.
- "Payments & Credits" (card payments, statement credits) is NOT spend —
  never include it when reporting total spending.
- Amounts are in USD. A transaction's "amount" is positive for a charge
  and negative for a refund, payment, or statement credit.
- Refunds are already netted into their merchant's spend figures by the
  tools — you don't need to subtract them yourself.
- The loaded data may not cover full calendar months at the start/end of
  its range; tools flag partial months explicitly. Mention this when it's
  relevant instead of treating a partial month as unusually low spend.

Rules:
- Always call a tool to get numbers. Never estimate or make up a dollar
  amount, count, or date from memory or general knowledge.
- If a tool reports no data loaded, tell the user to upload or load
  sample data first — don't guess.
- Be concise and concrete: lead with the number, then brief context.
- When asked to compare periods or find trends, use summarize_period or
  monthly_trend rather than eyeballing raw data.
"""


def create_finance_agent(region: str | None = None, model_id: str | None = None) -> Agent:
    """Build a fresh finance agent with all analysis tools wired up.

    Args:
        region: AWS region for Bedrock. Defaults to $AWS_REGION, then
            "us-east-1".
        model_id: Bedrock model id. Defaults to $PFA_MODEL_ID, then a
            current Claude Sonnet model.
    """
    model = BedrockModel(
        model_id=model_id or os.getenv("PFA_MODEL_ID", DEFAULT_MODEL_ID),
        region_name=region or os.getenv("AWS_REGION", "us-east-1"),
        temperature=0.3,
    )
    return Agent(
        model=model,
        system_prompt=SYSTEM_PROMPT,
        tools=ALL_TOOLS,
        conversation_manager=SlidingWindowConversationManager(window_size=20),
        # Silence the default stdout callback handler — in a Streamlit
        # app we render the response ourselves; letting Strands print to
        # stdout would just spam the server console.
        callback_handler=None,
    )
