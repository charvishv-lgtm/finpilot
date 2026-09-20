"""FinPilot Tool Registry Module.

Exposes deterministic engine functions as structured tools for the LLM agent.
Includes parameter schemas, descriptive docstrings with example user queries,
and deterministic execution handlers.
"""

from typing import Any, Callable, Dict, List, Optional
import pandas as pd

from src.db import load_transactions
import src.engine as engine


def search_transactions(
    df: pd.DataFrame,
    query: Optional[str] = None,
    category: Optional[str] = None,
    min_amount: Optional[float] = None,
    max_amount: Optional[float] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """Search and filter transactions with optional keyword, category, amount, and date filters."""
    if df is None or df.empty:
        return []

    res = df.copy()
    if not pd.api.types.is_datetime64_any_dtype(res["date"]):
        res["date"] = pd.to_datetime(res["date"])

    if query:
        q = str(query).upper()
        res = res[
            res["merchant"].str.upper().str.contains(q, na=False)
            | res["description"].str.upper().str.contains(q, na=False)
        ]

    if category:
        c = str(category).lower()
        res = res[res["category"].str.lower() == c]

    if min_amount is not None:
        res = res[res["amount"] >= float(min_amount)]

    if max_amount is not None:
        res = res[res["amount"] <= float(max_amount)]

    if start_date:
        res = res[res["date"] >= pd.to_datetime(start_date)]

    if end_date:
        res = res[res["date"] <= pd.to_datetime(end_date)]

    res = res.sort_values(by="date", ascending=False).head(50)

    output: List[Dict[str, Any]] = []
    for _, row in res.iterrows():
        output.append({
            "date": row["date"].strftime("%Y-%m-%d"),
            "description": str(row["description"]),
            "merchant": str(row["merchant"]),
            "amount": float(row["amount"]),
            "type": str(row["type"]),
            "category": str(row["category"]),
        })
    return output


# Tool Definitions Catalog
TOOLS_DEFINITIONS: List[Dict[str, Any]] = [
    {
        "name": "get_monthly_summary",
        "description": "Calculates monthly income, expenses, net savings, savings rate, and category breakdowns. Answers: 'How much did I spend this month?', 'What were my total savings in March 2026?', 'Summarize my income and expenses for February'.",
        "parameters": {
            "type": "object",
            "properties": {
                "month": {
                    "type": "string",
                    "description": "Target month in 'YYYY-MM' format (e.g., '2026-03'). Defaults to the latest month in data.",
                }
            },
            "required": ["month"],
        },
    },
    {
        "name": "get_top_categories",
        "description": "Retrieves the top N spending categories sorted by highest expenditure for a given month. Answers: 'Where did I spend the most this month?', 'What are my top spending categories?', 'Which category had the largest expenses in March 2026?'",
        "parameters": {
            "type": "object",
            "properties": {
                "month": {
                    "type": "string",
                    "description": "Target month in 'YYYY-MM' format (e.g., '2026-03').",
                },
                "n": {
                    "type": "integer",
                    "description": "Number of top categories to return (default 5).",
                },
            },
            "required": ["month"],
        },
    },
    {
        "name": "list_subscriptions",
        "description": "Identifies recurring payments, subscriptions, and periodic bills with cadences (monthly, weekly, yearly), estimated amounts, next due dates, and flagged price changes. Answers: 'Which subscriptions am I paying for?', 'What recurring bills do I have?', 'Did any subscription increase in price?'",
        "parameters": {
            "type": "object",
            "properties": {},
        },
    },
    {
        "name": "get_upcoming_obligations",
        "description": "Projects upcoming recurring bills and financial obligations due in the next N days. Answers: 'What bills are due soon?', 'What upcoming payments do I have in the next 30 days?', 'How much do I need for upcoming recurring obligations?'",
        "parameters": {
            "type": "object",
            "properties": {
                "days": {
                    "type": "integer",
                    "description": "Number of lookahead days (default 30).",
                }
            },
        },
    },
    {
        "name": "compare_months",
        "description": "Compares spending, income, and category-level changes between two months. Answers: 'What expenses increased compared with last month?', 'Compare my February and March spending', 'Why did my spending go up between January and February?'",
        "parameters": {
            "type": "object",
            "properties": {
                "month_a": {
                    "type": "string",
                    "description": "Base month in 'YYYY-MM' format (e.g. '2026-02').",
                },
                "month_b": {
                    "type": "string",
                    "description": "Comparison month in 'YYYY-MM' format (e.g. '2026-03').",
                },
            },
            "required": ["month_a", "month_b"],
        },
    },
    {
        "name": "check_budget",
        "description": "Compares actual category spending against user-defined budget limits for a given month. Answers: 'Am I over budget in Dining?', 'How am I tracking against my budgets this month?', 'Which budgets are exceeded?'",
        "parameters": {
            "type": "object",
            "properties": {
                "month": {
                    "type": "string",
                    "description": "Target month in 'YYYY-MM' format (e.g. '2026-03').",
                }
            },
            "required": ["month"],
        },
    },
    {
        "name": "get_committed_budget",
        "description": "Calculates how much of the budget is already committed (actual spent so far + upcoming recurring obligations in the month). Answers: 'How much of my budget is already committed?', 'What is my remaining uncommitted budget for this month?'",
        "parameters": {
            "type": "object",
            "properties": {
                "month": {
                    "type": "string",
                    "description": "Target month in 'YYYY-MM' format (e.g. '2026-03').",
                }
            },
            "required": ["month"],
        },
    },
    {
        "name": "detect_anomalies",
        "description": "Detects unusual spending patterns such as single transaction spikes (>3x category median), duplicate charges, category surges, and large new merchants for a given month. Answers: 'Were there any unusual transactions this month?', 'Did I get charged twice?', 'Are there any spending anomalies?'",
        "parameters": {
            "type": "object",
            "properties": {
                "month": {
                    "type": "string",
                    "description": "Target month in 'YYYY-MM' format (e.g. '2026-03').",
                }
            },
            "required": ["month"],
        },
    },
    {
        "name": "goal_progress",
        "description": "Analyzes progress toward financial goals, required monthly savings, and projections. Answers: 'How is my emergency fund goal progressing?', 'Will I reach my savings goal on time?', 'What changes should I make to hit my goal?'",
        "parameters": {
            "type": "object",
            "properties": {
                "goal_id": {
                    "type": "string",
                    "description": "Optional goal identifier or name (e.g. 'Emergency Fund').",
                }
            },
        },
    },
    {
        "name": "search_transactions",
        "description": "Searches and filters historical transactions by keyword, merchant, category, amount range, or date range. Answers: 'Show me all Starbucks transactions', 'How much did I spend at IKEA?', 'Find transactions above 10,000 INR in January'.",
        "parameters": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Keyword search across merchant and description."},
                "category": {"type": "string", "description": "Specific category name (e.g. 'Dining', 'Shopping')."},
                "min_amount": {"type": "number", "description": "Minimum transaction amount in INR."},
                "max_amount": {"type": "number", "description": "Maximum transaction amount in INR."},
                "start_date": {"type": "string", "description": "Start date in 'YYYY-MM-DD' format."},
                "end_date": {"type": "string", "description": "End date in 'YYYY-MM-DD' format."},
            },
        },
    },
    {
        "name": "generate_monthly_report",
        "description": "Generates an executive monthly financial report with overview, key observations, and data-grounded action items for a given month. Answers: 'Generate my monthly report', 'Give me a summary report for March 2026', 'Create my monthly financial review'.",
        "parameters": {
            "type": "object",
            "properties": {
                "month": {
                    "type": "string",
                    "description": "Target month in 'YYYY-MM' format (e.g., '2026-03'). Defaults to latest month.",
                }
            },
        },
    },
]


def execute_tool(name: str, args: Dict[str, Any], df: Optional[pd.DataFrame] = None) -> Any:
    """Execute a tool by name with arguments and the loaded transactions DataFrame.

    Returns:
        JSON-serializable Python data (dict, list, or primitive).
    """
    if df is None:
        df = load_transactions()

    from src.db import load_budgets, load_goals

    # Determine default month if needed
    latest_month = "2026-03"
    if df is not None and not df.empty:
        if pd.api.types.is_datetime64_any_dtype(df["date"]):
            latest_month = df["date"].max().strftime("%Y-%m")
        else:
            latest_month = pd.to_datetime(df["date"]).max().strftime("%Y-%m")

    clean_args = dict(args) if args else {}

    if name == "get_monthly_summary":
        m = clean_args.get("month") or latest_month
        return engine.get_monthly_summary(df, m)

    elif name == "get_top_categories":
        m = clean_args.get("month") or latest_month
        n = int(clean_args.get("n", 5))
        return engine.get_top_categories(df, m, n)

    elif name == "list_subscriptions":
        return engine.list_subscriptions(df)

    elif name == "get_upcoming_obligations":
        days = int(clean_args.get("days", 30))
        return engine.get_upcoming_obligations(df, days)

    elif name == "compare_months":
        m_a = clean_args.get("month_a", "2026-02")
        m_b = clean_args.get("month_b", latest_month)
        return engine.compare_months(df, m_a, m_b)

    elif name == "check_budget":
        m = clean_args.get("month") or latest_month
        budgets = load_budgets()
        if not budgets:
            budgets = {"Dining": 6000.0, "Groceries": 10000.0, "Transport": 4000.0, "Shopping": 5000.0}
        return engine.check_budget(df, budgets, m)

    elif name == "get_committed_budget":
        m = clean_args.get("month") or latest_month
        budgets = load_budgets()
        if not budgets:
            budgets = {"Dining": 6000.0, "Groceries": 10000.0, "Transport": 4000.0, "Shopping": 5000.0}
        return engine.get_committed_budget(df, budgets, m)

    elif name == "detect_anomalies":
        m = clean_args.get("month") or latest_month
        return engine.detect_anomalies(df, m)

    elif name == "goal_progress":
        goals = load_goals()
        target_name = clean_args.get("goal_id")
        goal = None
        if goals and target_name:
            for g in goals:
                if str(g.get("id")) == str(target_name) or str(g.get("name")).lower() == str(target_name).lower():
                    goal = g
                    break
        if not goal and goals:
            goal = goals[0]
        if not goal:
            goal = {
                "id": "g1",
                "name": clean_args.get("goal_id") or "Emergency Fund",
                "target_amount": 150000.0,
                "current_saved": 40000.0,
                "deadline": "2026-12-31",
                "type": "emergency_fund",
            }
        return engine.goal_progress(df, goal)

    elif name == "generate_monthly_report":
        from src.report import generate_monthly_report
        m = clean_args.get("month") or latest_month
        budgets = load_budgets()
        if not budgets:
            budgets = {"Dining": 6000.0, "Groceries": 10000.0, "Transport": 4000.0, "Shopping": 5000.0}
        goals = load_goals()
        return generate_monthly_report(df, budgets=budgets, goals=goals, month=m)

    elif name == "search_transactions":
        return search_transactions(
            df=df,
            query=clean_args.get("query"),
            category=clean_args.get("category"),
            min_amount=clean_args.get("min_amount"),
            max_amount=clean_args.get("max_amount"),
            start_date=clean_args.get("start_date"),
            end_date=clean_args.get("end_date"),
        )

    else:
        return {"error": f"Unknown tool: '{name}'"}
