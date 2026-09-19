# FinPilot: Personal Finance Decision Support Agent

> AI Agent Hackathon 2026, Problem Statement 2
> This file is the **single source of truth** for the project. Every AI coding session (Antigravity) must read it first.

---

## 1. Problem Statement (original wording)

People make financial decisions across multiple areas such as spending, subscriptions, savings, bills, and short-term financial goals.

However, financial information is often spread across bank statements, credit card statements, bills, emails, and spreadsheets. Most people can see their transactions but do not have a simple system that explains where their money is going or helps them plan around upcoming obligations.

This makes it difficult to identify recurring expenses, anticipate cash-flow pressure, and understand how everyday spending affects financial goals.

### The Build

Build an AI-powered personal finance decision-support agent.

**The solution should:**

- Allow users to upload transaction statements, bills, and expense records.
- Automatically categorize transactions.
- Identify recurring payments and subscriptions.
- Detect unusual spending patterns.
- Summarize monthly income and expenses.
- Identify upcoming recurring financial obligations.
- Compare actual spending against user-defined budgets.
- Allow users to define financial goals such as saving for a purchase or building an emergency fund.
- Analyze how current spending patterns affect those goals.
- Generate personalized spending insights.
- Answer natural-language questions such as:
  - "Where did I spend the most this month?"
  - "Which subscriptions am I paying for?"
  - "What expenses increased compared with last month?"
  - "How much of my budget is already committed?"
- Generate a monthly financial summary with key observations and action items.

**The goal** is not to provide investment or financial advice, but to build an intelligent agent that helps users understand their financial data and make more informed everyday decisions.

---

## 2. Feature Checklist (every required feature)

Each feature has an ID so tasks, tests, and the demo video can reference it.

| ID | Feature | Module(s) | Status |
|----|---------|-----------|--------|
| F1 | Upload transaction statements, bills, and expense records (CSV first; Excel and PDF as stretch) | `src/ingest.py`, `pages/1_Upload.py` | [ ] |
| F2 | Automatically categorize transactions | `src/categorize.py` | [ ] |
| F3 | Identify recurring payments and subscriptions | `src/engine/recurring.py` | [ ] |
| F4 | Detect unusual spending patterns | `src/engine/anomalies.py` | [ ] |
| F5 | Summarize monthly income and expenses | `src/engine/summary.py` | [ ] |
| F6 | Identify upcoming recurring financial obligations | `src/engine/recurring.py` (`get_upcoming_obligations`) | [ ] |
| F7 | Compare actual spending against user-defined budgets | `src/engine/budgets.py` | [ ] |
| F8 | Let users define financial goals (saving for a purchase, emergency fund) | `src/engine/goals.py`, `pages/4_Budgets_Goals.py` | [ ] |
| F9 | Analyze how current spending patterns affect those goals | `src/engine/goals.py` | [ ] |
| F10 | Generate personalized spending insights | `src/insights.py` | [ ] |
| F11 | Natural-language Q&A (see F11a to F11d) | `src/agent.py`, `src/tools.py`, `pages/5_Chat.py` | [ ] |
| F11a | "Where did I spend the most this month?" | tool: `get_top_categories` | [ ] |
| F11b | "Which subscriptions am I paying for?" | tool: `list_subscriptions` | [ ] |
| F11c | "What expenses increased compared with last month?" | tool: `compare_months` | [ ] |
| F11d | "How much of my budget is already committed?" | tool: `get_committed_budget` | [ ] |
| F12 | Monthly financial summary with key observations and action items | `src/report.py`, `pages/6_Monthly_Report.py` | [ ] |

### Non-functional requirements (needed for the hackathon submission)

| ID | Requirement | Status |
|----|-------------|--------|
| N1 | Public, working **Agent Access Link** (deployed) | [ ] |
| N2 | Demo login credentials that work (username/password for the form) | [ ] |
| N3 | Sample data pre-loaded so evaluators see results immediately | [ ] |
| N4 | **Video demo** (2 to 3 minutes) uploaded with link sharing enabled | [ ] |
| N5 | Graceful error handling (bad file, empty data, API failure) | [ ] |
| N6 | Guardrail: the agent explains data, it does **not** give investment or financial advice | [ ] |
| N7 | Visible agent behavior: the UI shows which tools the agent used to answer | [ ] |

### Submission form fields (from the hackathon form)

- Team Name (required)
- Video Demo Link (required; Google Drive link with sharing enabled)
- Agent Access Link (evaluators will test it 2 to 3 times)
- Agent Credentials (for example `Username: ... Password: ...`)

---

## 3. Tech Stack

| Layer | Technology | Why |
|-------|-----------|-----|
| Language | **Python 3.11+** | One language for data, agent, and UI |
| UI / Frontend | **Streamlit** (multipage app) | Fastest way to a clean, deployable UI; built-in charts, file upload, chat components |
| Charts | **Plotly** (via `st.plotly_chart`) | Interactive charts that look good in a demo video |
| Data processing | **pandas**, **numpy** | Deterministic, accurate numbers (no LLM math) |
| Storage | **SQLite** (via `sqlite3` / SQLAlchemy) | Zero-setup local database for transactions, budgets, goals, category cache |
| LLM | **One LLM API** behind a wrapper in `src/llm.py` (Gemini or Claude; provider chosen by env var) | Tool calling, JSON output, natural-language explanations. The wrapper makes swapping providers a one-file change |
| Agent pattern | **LLM tool/function calling** (custom lightweight loop in `src/agent.py`) | Transparent, easy to debug, and shows the tool trace in the UI |
| File parsing | `pandas.read_csv`, `openpyxl`; stretch: `pdfplumber` | Handles CSV/Excel first; PDF only if time permits |
| Auth | Simple demo login (`src/auth.py`) using env/secrets | Gives evaluators credentials without a full auth system |
| Config / secrets | `python-dotenv` locally, Streamlit **secrets** in deployment | API keys never enter the repo |
| Testing | **pytest** | Unit tests for the engine functions (numbers must be right) |
| Version control | **Git + GitHub** (branches and pull requests) | Two people working in parallel without overwriting each other |
| AI dev tool | **Google Antigravity** (agentic IDE) | Builds each phase from a written prompt |
| Deployment | **Streamlit Community Cloud** (alt: Render) | Free public URL for the Agent Access Link |

### Proposed repository structure

```
finpilot/
├── app.py                      # Streamlit entry point + login + navigation
├── requirements.txt
├── .env.example                # Template only, never real keys
├── .gitignore
├── README.md
├── FinPilot_Project_Spec.md    # This file
├── FinPilot_Team_Manual.md     # Team guide + phase prompts
├── data/
│   ├── sample_transactions.csv
│   └── generate_sample_data.py
├── src/
│   ├── schema.py               # Standard transaction schema + constants
│   ├── db.py                   # SQLite helpers
│   ├── ingest.py               # File parsing + normalization
│   ├── categorize.py           # Rules + LLM fallback + cache
│   ├── engine/
│   │   ├── __init__.py         # Public function signatures (the "contract")
│   │   ├── summary.py
│   │   ├── recurring.py
│   │   ├── anomalies.py
│   │   ├── budgets.py
│   │   ├── goals.py
│   │   └── compare.py
│   ├── llm.py                  # Provider wrapper
│   ├── tools.py                # Tool registry exposed to the agent
│   ├── agent.py                # Tool-calling loop + guardrails
│   ├── insights.py             # Personalized insights
│   ├── report.py               # Monthly financial summary
│   └── auth.py                 # Demo login
├── pages/
│   ├── 1_Upload.py
│   ├── 2_Dashboard.py
│   ├── 3_Subscriptions.py
│   ├── 4_Budgets_Goals.py
│   ├── 5_Chat.py
│   └── 6_Monthly_Report.py
└── tests/
    ├── test_categorize.py
    ├── test_recurring.py
    ├── test_anomalies.py
    ├── test_budgets_goals.py
    └── test_agent_tools.py
```

---

## 4. Methodology

### 4.1 Core principle: **deterministic engine + LLM reasoning layer**

Financial numbers must be **exactly right**, and LLMs are unreliable at arithmetic. So the system is split in two:

1. **Deterministic engine (Python/pandas):** computes every number: totals, categories, recurring payments, anomalies, budget usage, goal projections. It is unit-tested.
2. **LLM layer:** never calculates. It (a) chooses which engine tool to call, (b) reads the returned structured data, and (c) explains the result in plain language with insights and action items.

> Rule: **every number the user sees must come from an engine function.** The LLM only phrases it.

### 4.2 Agent workflow (Perceive → Analyze → Reason → Respond)

```
User uploads data / asks a question
        │
        ▼
1. PERCEIVE   → ingest.py parses + normalizes files into the standard schema
        │
        ▼
2. ANALYZE    → categorize.py + engine/* compute structured facts (JSON)
        │
        ▼
3. REASON     → agent.py: LLM selects tools (function calling), receives real data,
                may call multiple tools in sequence
        │
        ▼
4. RESPOND    → LLM writes a grounded answer / insight / report;
                UI shows the answer AND the tool trace ("Used: list_subscriptions → get_upcoming_obligations")
```

### 4.3 Method used for each capability

| Capability | Method |
|-----------|--------|
| **Ingestion** | Column-name mapping (e.g., `Txn Date`, `Narration`, `Withdrawal`/`Deposit` → standard `date, description, amount, type`), date-format detection, duplicate-row check, validation with friendly errors |
| **Categorization** | **Hybrid:** (1) keyword/merchant rules first, (2) unknown merchants sent to the LLM in batches with a strict JSON output, (3) results cached in SQLite (`merchant_category_cache`) so the same merchant is never classified twice. User can correct a category and the correction is saved |
| **Recurring / subscriptions** | Normalize merchant names → group by merchant → require 2 or more occurrences → compute the median interval; if it is close to 7, 14, 30 (or 365) days (±3 days) and amounts vary by ±10%, mark it recurring. Next due date = last date + interval |
| **Upcoming obligations** | Project next due dates from the recurring set within a chosen window (for example, the next 30 days) and total the amount |
| **Anomaly detection** | (a) per-category z-score or "more than 3× median" for single transactions, (b) same merchant + same amount within 2 days → possible duplicate, (c) category spend this month more than 50% above the 3-month average, (d) large first-time merchant. Each anomaly includes a plain-English reason |
| **Monthly summary** | Group by month: total income, total expenses, net savings, savings rate, top categories |
| **Budget comparison** | User sets a monthly limit per category. Compute actual vs. limit, % used, remaining. **Committed** = spent so far + upcoming recurring obligations still due this month |
| **Goals** | User defines name, target amount, deadline, current saved. Compute required monthly saving vs. average actual monthly net savings → on track / shortfall. **What-if suggestions** are computed deterministically (for example, "reducing Dining by ₹X/month closes the gap") |
| **Insights** | Engine builds a compact "facts" JSON (top changes, subscriptions, anomalies, budget status, goal status) → LLM turns the facts into personalized insights. The prompt forbids adding numbers that are not in the facts |
| **Chat Q&A** | Tool-calling loop (max 4 to 5 tool calls per question). Tools listed below. The system prompt enforces the guardrails |
| **Monthly report** | Facts JSON for the month → LLM writes: overview, key observations, and action items → rendered in the UI and downloadable (Markdown/PDF) |

### 4.4 Agent tools (exposed to the LLM)

| Tool | Answers / used for |
|------|---------------------|
| `get_monthly_summary(month)` | Income, expenses, net savings (F5) |
| `get_top_categories(month, n)` | "Where did I spend the most this month?" (F11a) |
| `list_subscriptions()` | "Which subscriptions am I paying for?" (F3, F11b) |
| `get_upcoming_obligations(days)` | Upcoming recurring payments (F6) |
| `compare_months(month_a, month_b)` | "What expenses increased compared with last month?" (F11c) |
| `check_budget(month)` | Actual vs. budget (F7) |
| `get_committed_budget(month)` | "How much of my budget is already committed?" (F11d) |
| `detect_anomalies(month)` | Unusual spending (F4) |
| `goal_progress(goal_id)` | Goal impact analysis (F8, F9) |
| `search_transactions(query, filters)` | Look up specific transactions |
| `generate_monthly_report(month)` | Monthly summary with actions (F12) |

### 4.5 Guardrails and reliability

- **No investment or financial advice.** The system prompt restricts the agent to explaining the user's own data. It declines requests such as "which stock should I buy" and redirects to the data.
- **Grounding:** if a tool returns no data, the agent says so instead of guessing.
- **Transparency:** the UI displays the tool trace for each answer (N7).
- **Failure handling:** if the LLM API fails or is rate-limited, the dashboard (pure engine) still works and chat shows a friendly fallback.
- **Privacy:** sample data only in the demo; no real bank data is committed to Git; `.env` is git-ignored.

### 4.6 Development methodology

- **Phased, incremental delivery:** Setup → Ingestion → Engine → Agent → UI → Hardening → Deployment → Submission. A demo-able app exists early; polish comes later.
- **Contract-first parallel work:** the standard schema and engine function signatures are agreed (stubbed) in Phase 0, so two people can build in parallel without waiting for each other.
- **Ownership by file:** each teammate owns specific files/folders to avoid merge conflicts.
- **Git flow:** short-lived feature branches → pull request → the other teammate reviews → merge into `main`. `main` always runs.
- **Test the numbers:** pytest for every engine function using the sample dataset with known expected results.
- **Prompt-driven AI development:** each phase has a written prompt for Antigravity that references this spec.

---

## 5. Out of Scope

- Investment, tax, or credit advice
- Real bank integrations (Plaid/Account Aggregator)
- Multi-currency conversion
- Production-grade authentication
