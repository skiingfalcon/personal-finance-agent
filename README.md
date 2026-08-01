# 💳 Personal Finance Agent

A Streamlit application that analyzes American Express statement exports and
shows you where your money goes. Upload one or more Amex `Date,Description,Amount`
CSV exports and get a spending dashboard plus a chat panel powered by
[Strands Agents](https://strandsagents.com/) and Amazon Bedrock.

The design principle throughout: **the LLM reasons, deterministic code computes.**
Every dollar figure shown in the dashboard or spoken by the chat agent comes from
a pandas computation over your actual transactions — never from the model's
imagination.

---

## 🧭 How it works

### End-to-end data flow

```mermaid
flowchart LR
    subgraph Ingest
        A[CSV upload /<br/>sample data] --> B{Parser registry<br/>matches header?}
        B -- "Date,Description,Amount" --> C[AmexParser]
        B -- unknown --> X[StatementFormatError]
        C --> D[Canonical schema<br/>date · merchant · city · state<br/>amount · txn_type · month]
        D --> E[Cross-file dedupe<br/>+ date sort]
    end

    subgraph Categorize
        E --> F[Categorizer]
        F --> G[category column added]
    end

    subgraph Serve
        G --> H[(store.py<br/>in-process DataFrame)]
        H --> I[Dashboard<br/>charts & tables]
        H --> J[9 pandas @tools]
        J --> K[Strands Agent<br/>Bedrock Claude]
        K --> L[Chat panel]
    end
```

Key property: the **dashboard and the chat agent read through the same tool
functions**, so they can never disagree about a number.

### Categorization pipeline (rules first, LLM last)

```mermaid
flowchart TD
    A[distinct merchant_key] --> B{txn_type is payment /<br/>statement credit?}
    B -- yes --> P[Payments & Credits<br/>excluded from all spend math]
    B -- no --> C{in JSON cache?}
    C -- hit --> D[cached category<br/>zero cost]
    C -- miss --> E{rulebook regex<br/>matches?}
    E -- yes --> F[rule category<br/>written to cache]
    E -- no --> G[collected into batch]
    G --> H{use_llm enabled +<br/>AWS reachable?}
    H -- yes --> I[ONE batched Bedrock call<br/>Pydantic structured output]
    H -- no / error --> U[Uncategorized<br/>never crashes]
    I --> J[validated categories<br/>written to cache]
```

On the bundled sample data (302 transactions, ~145 distinct merchants), the
rulebook resolves all but **6** merchants — so a full categorization run costs
at most one LLM call, and repeat runs cost **zero** (disk cache).

### Chat: how a question becomes a grounded answer

```mermaid
sequenceDiagram
    participant U as User
    participant S as Streamlit chat panel
    participant AG as Strands Agent (Bedrock)
    participant T as finance_tools.py
    participant ST as store.py

    U->>S: "What are my recurring subscriptions?"
    S->>AG: agent(prompt)  — sync call
    AG->>T: find_recurring_charges(min_occurrences=3)
    T->>ST: get_transactions()
    ST-->>T: canonical DataFrame
    T-->>AG: {status: success, json: [...]}
    AG->>AG: reason over tool result only
    AG-->>S: grounded answer with real numbers
    S-->>U: rendered response
```

The system prompt forbids the model from estimating numbers; if the store is
empty, tools return a structured error telling it to ask the user to load data.

---

## ✂️ Core pointcuts

The places where you'd cut into the system to extend or change behavior — each
is a single, deliberate seam:

| Pointcut | Where | What you can do there |
|---|---|---|
| **Parser registry** | `data/parsers/base.py` → `@register_parser` | Add a new card issuer: subclass `StatementParser`, declare a `format_signature` (column set), emit the canonical schema. Auto-detected by header. Nothing downstream changes. |
| **Canonical schema** | `data/parsers/base.py` → `CANONICAL_COLUMNS` | The contract every parser must satisfy and everything downstream depends on. Widen it here (e.g. add `currency`) and every layer sees it. |
| **Merchant normalization** | `data/merchants.py` → `_PROCESSOR_PREFIXES`, `_TRAILING_JUNK` | Teach the key-generator about a new POS prefix (`TST*`, `SQ *`, …) or junk suffix so merchant variants collapse to one stable key. Keys are cache keys — stability matters more than beauty. |
| **Category taxonomy + rulebook** | `data/categories.py` → `ALL_CATEGORIES`, `_RULES` | Add/rename categories, or add `(regex, category)` rules. Ordered, first match wins — put specific rules (`AMAZON WEB SERVICES`) before general ones (`AMAZON`). Every rule you add removes an LLM call. |
| **Categorization cache** | `~/.cache/personal-finance-agent/merchant_categories.json` (`PFA_CACHE_DIR`) | Hand-edit a wrong assignment (set `"source": "manual"`), or delete the file to force full re-categorization. |
| **LLM fallback** | `data/categorizer.py` → `_categorize_unknowns_via_llm` | Swap the model, change the batching prompt, or replace Bedrock entirely. It's the only place categorization touches a network. |
| **Tool surface** | `tools/finance_tools.py` → `ALL_TOOLS` | Add a new `@tool` (budget checks, category caps, YoY comparisons…). Docstrings *are* the LLM-facing spec — write them precisely. Registering in `ALL_TOOLS` wires it into both the agent and (optionally) the dashboard. |
| **Agent policy** | `agent.py` → `SYSTEM_PROMPT`, `create_finance_agent()` | Change model (`PFA_MODEL_ID`), region, temperature, conversation-window size, or the behavioral rules ("always call a tool for numbers"). |
| **Data hand-off** | `data/store.py` | The single seam between UI and tools. Swap the module-global for a per-session or database-backed store to go multi-user. |

---

## 🛠️ Agent skills

What the chat agent can do, and how to invoke it (any natural phrasing works —
these map to the nine tools):

| Skill | Backing tool | Example prompts |
|---|---|---|
| Orient itself in your data | `get_data_overview` | *"What data do you have?"* · *"What period does this cover?"* |
| Category breakdown | `spending_by_category` | *"Where does my money go?"* · *"How much on dining in July?"* |
| Trends over time | `monthly_trend` | *"Is my spending going up?"* · *"Show my grocery trend"* (knows partial months aren't "low-spend" months) |
| Merchant ranking | `spending_by_merchant` | *"Top 10 merchants"* · *"Who do I pay the most for food delivery?"* |
| Subscription detection | `find_recurring_charges` | *"What are my recurring subscriptions?"* · *"What's my annual subscription burn?"* |
| Transaction search | `search_transactions` | *"Find all my Alaska trip charges"* · *"Any charges in Las Vegas?"* |
| Big-ticket review | `largest_transactions` | *"What were my 5 biggest purchases?"* |
| Period comparison | `summarize_period` | *"Summarize July vs June"* · *"How did the first week of July compare to the week before?"* |
| Payment reconciliation | `list_payments_and_credits` | *"Did my card payment post?"* · *"What credits did I get this month?"* |

Compound questions compose tools automatically — *"How much did the Alaska trip
cost and what was the biggest expense on it?"* triggers `search_transactions` +
`largest_transactions` in one turn.

---

## 🤔 Design reflections

Decisions made during the modernization, and why:

- **Local pandas tools instead of a sandboxed code interpreter.** The original
  design shipped raw CSVs to Bedrock AgentCore's code interpreter and let the
  model write its own analysis code. Deterministic, tested tools are faster,
  free, reproducible, and need no extra IAM permissions — and the LLM turns out
  to be much better at *choosing and composing* tools than at writing ad-hoc
  pandas from scratch every session.
- **Rules → cache → LLM, in that order.** Merchant categorization is 95%
  repetition. Burning a model call per merchant per run would be slow, costly,
  and — worse — *inconsistent between runs*. The rulebook makes the common case
  deterministic; the cache makes the LLM's one-time judgments permanent.
- **Slice first, strip second.** Amex's fixed-width description field counts
  the `AplPay ` prefix inside the 20-char merchant column. Stripping the prefix
  before slicing shifted city/state by 7 chars for every Apple Pay row — the
  subtlest bug in the codebase, now pinned by a regression test.
- **Dedupe by max-per-file, not global uniqueness.** Two identical same-day
  Amazon charges in one export are real purchases; the same row appearing in
  two overlapping exports is a duplicate. Occurrence-numbering within each
  parsed file, then deduping on `(date, description, amount, occurrence)`,
  handles both correctly.
- **Synchronous chat over streaming.** `agent(prompt)` under a spinner instead
  of bridging `stream_async` into Streamlit's rerun model — the async-generator
  misuse was exactly the class of bug that broke the original code. Streaming
  is a documented later upgrade, not a day-one requirement.
- **Offline-first.** AWS credentials gate only the chat panel and the LLM
  categorization fallback. Parsing, categorization-by-rules, and the entire
  dashboard work with zero cloud setup — and so does the whole test suite.

---

## 📋 Requirements

- Python 3.11+
- [uv](https://docs.astral.sh/uv/) package manager
  (`curl -LsSf https://astral.sh/uv/install.sh | sh`)
- AWS credentials with Amazon Bedrock model access — **optional**, only needed
  for the chat panel and LLM categorization of unrecognized merchants.

## 🛠️ Installation & running

```bash
./install.sh          # or: uv sync
uv run python run_app.py
```

Open `http://localhost:8501`, then in the sidebar either upload your own Amex
CSV export(s) or click **Load sample data**.

## 📊 Data format

Amex's online statement export: three columns, dates newest-first.

```csv
Date,Description,Amount
07/26/2026,AplPay LYFT         855-280-0278        CA,20.85
07/25/2026,AMAZON MARKEPLACE NA PA,18.49
07/10/2026,ONLINE PAYMENT - THANK YOU,-1600.00
```

- Dates are `MM/DD/YYYY`.
- **Positive amounts are charges; negative amounts are card payments, statement
  credits, or merchant refunds.** Payments and statement credits are excluded
  from all spend totals; refunds are netted into their merchant's category.
- Merchant/city/state are packed into a fixed-width `Description` field — the
  parser handles the slicing, Apple Pay prefix stripping, and short-row
  fallbacks.

## ⚙️ Configuration

Environment variables (a `.env` file is supported):

| Variable | Default | Purpose |
|---|---|---|
| `AWS_REGION` | `us-east-1` | Bedrock region |
| `AWS_PROFILE` / standard AWS env vars | — | Credentials (standard boto3 chain) |
| `PFA_MODEL_ID` | `global.anthropic.claude-sonnet-4-6` | Bedrock model for chat + categorization |
| `PFA_CACHE_DIR` | `~/.cache/personal-finance-agent` | Merchant categorization cache location |

## 🏷️ Spend categories

Food Delivery & Meal Kits · Dining & Restaurants · Coffee & Snacks ·
Groceries & Alcohol · Shopping & Retail · Home & Hardware · Gas & Convenience ·
Rideshare & Transit · Parking & Tolls · Travel & Lodging ·
Entertainment & Attractions · Subscriptions & Digital · Health & Wellness ·
Fees & Government — plus the special **Payments & Credits** (never counted as
spend) and **Uncategorized** (rulebook + LLM both missed it).

## 🧪 Testing

```bash
uv run pytest
```

39 tests, entirely offline against the bundled sample data — no AWS credentials
needed (LLM calls are mocked). Coverage includes the fixed-width slicing
regression, cross-file dedupe semantics, rulebook coverage, cache round-trips,
and every tool's happy path + empty-store error path.

## 🔒 Limitations

- Single-user, single-session: loaded transactions live in a shared in-process
  store (see the **Data hand-off** pointcut above for the multi-user seam).
- Only American Express statement exports are supported today (see the
  **Parser registry** pointcut for adding more).

## 📄 License

No LICENSE file is currently included in this repository.
