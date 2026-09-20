"""FinPilot Monthly Financial Report Module (Feature F12).

Generates a structured, comprehensive monthly report combining deterministic facts
with analytical narrative, concrete action items, and Markdown rendering.
"""

import json
import logging
from typing import Any, Dict, List, Optional
import pandas as pd

from src.insights import build_facts, generate_insights
from src.llm import ask, LLMError

logger = logging.getLogger(__name__)


def _generate_fallback_report(facts: Dict[str, Any]) -> Dict[str, Any]:
    """Generate a high-quality deterministic report without requiring LLM calls."""
    month = facts.get("month", "the month")
    summary = facts.get("monthly_summary", {})
    income = summary.get("total_income", 0.0)
    expenses = summary.get("total_expenses", 0.0)
    net_savings = summary.get("net_savings", 0.0)
    savings_rate = summary.get("savings_rate", 0.0)

    # 1. Overview Narrative
    if net_savings >= 0:
        cashflow_narrative = f"You achieved positive net savings of INR {net_savings:,.2f} ({savings_rate:.1f}% savings rate)."
    else:
        cashflow_narrative = f"You had a monthly deficit of INR {abs(net_savings):,.2f} as expenses exceeded income."

    overview = (
        f"In {month}, total income was INR {income:,.2f} against total expenses of INR {expenses:,.2f}. "
        f"{cashflow_narrative}"
    )

    # 2. Key Observations
    key_observations: List[str] = []
    
    # Top categories
    top_cats = facts.get("top_categories", [])
    if top_cats:
        top_names = [f"{c['category']} (INR {c.get('total_amount', 0.0):,.2f}, {c.get('percentage', c.get('percentage_of_total', 0.0)):.1f}%)" for c in top_cats[:3]]
        key_observations.append(f"Top 3 spending categories were {', '.join(top_names)}.")

    # MoM Changes
    mom = facts.get("month_over_month", {})
    increased = mom.get("increased_categories", [])
    if increased:
        top_inc = increased[0]
        key_observations.append(
            f"{top_inc.get('category')} experienced the largest expenditure surge: up INR {top_inc.get('diff_amount', 0.0):,.2f} "
            f"(+{top_inc.get('diff_pct', 0.0):.1f}%) compared to {mom.get('month_a', 'last month')}."
        )

    # Anomalies
    anomalies = facts.get("anomalies", [])
    if anomalies:
        key_observations.append(
            f"Detected {len(anomalies)} anomalous transactions; largest was {anomalies[0].get('merchant')} "
            f"for INR {anomalies[0].get('amount', 0.0):,.2f} ({anomalies[0].get('anomaly_reason')})."
        )

    # Subscriptions
    subs = facts.get("subscriptions", [])
    price_changed = [s for s in subs if s.get("price_changed")]
    if price_changed:
        s0 = price_changed[0]
        key_observations.append(
            f"Subscription price increase identified: {s0.get('merchant')} increased from INR {s0.get('previous_amount', 0.0):,.2f} "
            f"to INR {s0.get('current_amount', 0.0):,.2f} (+{s0.get('price_change_pct', 0.0):.1f}%)."
        )

    # Budgets
    budget_check = facts.get("budgets", {}).get("check", [])
    if isinstance(budget_check, dict):
        categories_over = budget_check.get("categories_over_budget", [])
    elif isinstance(budget_check, list):
        categories_over = [c for c in budget_check if c.get("status") in ["over", "over_budget"]]
    else:
        categories_over = []

    if categories_over:
        over_strs = [f"{c['category']} (+INR {abs(c.get('remaining', 0.0)):,.2f} over limit)" for c in categories_over]
        key_observations.append(f"Exceeded set budget limits in {len(categories_over)} categories: {', '.join(over_strs)}.")

    # Goals
    goals = facts.get("goals", [])
    for g in goals:
        if not g.get("on_track"):
            key_observations.append(
                f"Goal '{g.get('goal_name')}' is behind schedule: projected gap of INR {g.get('gap_per_month', 0.0):,.2f}/month."
            )

    # 3. Concrete Action Items
    action_items: List[str] = []

    # Subscription review
    if price_changed:
        for s in price_changed:
            action_items.append(
                f"Review the {s.get('merchant')} subscription (INR {s.get('current_amount', 0.0):,.2f}/month, price up {s.get('price_change_pct', 0.0):.1f}%)."
            )

    # Budget overruns
    if categories_over:
        for c in categories_over[:2]:
            action_items.append(
                f"Implement spending controls in {c['category']} to avoid exceeding the INR {c.get('limit', 0.0):,.2f} monthly limit."
            )

    # Goal cutback suggestions
    for g in goals:
        if not g.get("on_track") and g.get("suggestions"):
            for sug in g.get("suggestions", [])[1:3]:  # pick top reduction tips
                action_items.append(f"Goal '{g.get('goal_name')}': {sug}")

    # Fallback action if list is empty
    if not action_items:
        if top_cats:
            action_items.append(f"Monitor {top_cats[0]['category']} spending which constituted your largest monthly outlay.")
        action_items.append("Maintain recurring review of monthly automated subscriptions and upcoming obligations.")

    return {
        "month": month,
        "overview": overview,
        "key_observations": key_observations[:5],
        "action_items": action_items[:5],
        "facts": facts,
    }


def generate_monthly_report(
    df: pd.DataFrame,
    budgets: Optional[Dict[str, float]] = None,
    goals: Optional[List[Dict[str, Any]]] = None,
    month: Optional[str] = None,
) -> Dict[str, Any]:
    """Generate a structured monthly report for the specified month.

    Args:
        df (pd.DataFrame): Normalized transactions dataframe.
        budgets (Optional[Dict[str, float]]): Category budget limits.
        goals (Optional[List[Dict[str, Any]]]): Goal definitions.
        month (Optional[str]): Month in 'YYYY-MM'. If None, latest month is selected.

    Returns:
        Dict[str, Any]: Dictionary containing:
            - month (str): Evaluated month.
            - overview (str): High-level narrative summary.
            - key_observations (List[str]): List of key data-backed findings.
            - action_items (List[str]): Concrete, data-linked recommendations.
            - facts (Dict[str, Any]): Full deterministic facts dictionary.
    """
    facts = build_facts(df, budgets=budgets, goals=goals, month=month)
    eval_month = facts.get("month", "")

    system_prompt = (
        "You are FinPilot's Financial Report Analyst. Your task is to write a comprehensive, "
        "concise monthly financial report based STRICTLY on the provided facts JSON.\n\n"
        "STRICT CONSTRAINTS:\n"
        "1. Grounding: Use ONLY facts and numbers present in the input JSON. Do not invent any numbers or merchants.\n"
        "2. No Financial Advice: Do not provide investment advice, stock picks, or speculative portfolio recommendations. "
        "Focus on explaining past cashflow, budgets, goals, and recurring expenses.\n"
        "3. Concrete Action Items: Action items must be specific and directly reference actual merchants, categories, or amounts "
        "(e.g. 'Review Netflix subscription (INR 649/month, price up 30%)' or 'Reduce Dining by 20% to save INR 2,974/month').\n"
        "4. Output pure JSON format with keys:\n"
        "   - 'overview': A 2-3 sentence executive summary of income, expenses, and net cashflow.\n"
        "   - 'key_observations': Array of 4-6 concise bullet points explaining notable patterns, spikes, and anomalies.\n"
        "   - 'action_items': Array of 3-5 concrete, data-grounded action items."
    )

    user_prompt = f"Generate the monthly financial report for {eval_month} based on these facts:\n\n{json.dumps(facts, indent=2)}"

    try:
        raw_response = ask(prompt=user_prompt, system=system_prompt, json_mode=True, temperature=0.1)
        parsed = json.loads(raw_response)
        if isinstance(parsed, dict) and "overview" in parsed and "key_observations" in parsed and "action_items" in parsed:
            return {
                "month": eval_month,
                "overview": str(parsed["overview"]),
                "key_observations": [str(x) for x in parsed["key_observations"]],
                "action_items": [str(x) for x in parsed["action_items"]],
                "facts": facts,
            }
    except Exception as e:
        logger.info("LLM monthly report generation failed (%s), using deterministic fallback.", e)

    return _generate_fallback_report(facts)


def render_markdown(report: Dict[str, Any]) -> str:
    """Render a structured monthly report into clean, formatted Markdown.

    Args:
        report (Dict[str, Any]): The report dictionary produced by generate_monthly_report.

    Returns:
        str: GitHub / Streamlit compatible markdown formatted string.
    """
    month = report.get("month", "Month")
    overview = report.get("overview", "")
    key_obs = report.get("key_observations", [])
    action_items = report.get("action_items", [])
    facts = report.get("facts", {})
    summary = facts.get("monthly_summary", {})

    lines: List[str] = [
        f"# 📊 Monthly Financial Report - {month}",
        "",
        "## 📌 Executive Overview",
        overview,
        "",
        "### 💵 Key Metrics",
        f"| Metric | Amount |",
        f"| :--- | :--- |",
        f"| **Total Income** | INR {summary.get('total_income', 0.0):,.2f} |",
        f"| **Total Expenses** | INR {summary.get('total_expenses', 0.0):,.2f} |",
        f"| **Net Savings** | INR {summary.get('net_savings', 0.0):,.2f} |",
        f"| **Savings Rate** | {summary.get('savings_rate', 0.0):.1f}% |",
        "",
        "## 🔍 Key Observations",
    ]

    for obs in key_obs:
        lines.append(f"- {obs}")

    lines.extend([
        "",
        "## 🎯 Concrete Action Items",
    ])

    for item in action_items:
        lines.append(f"- [ ] {item}")

    # Add top categories table if available
    top_cats = facts.get("top_categories", [])
    if top_cats:
        lines.extend([
            "",
            "## 🏷️ Top Spending Categories",
            "| Category | Amount | Share |",
            "| :--- | :--- | :--- |",
        ])
        for c in top_cats:
            pct = c.get('percentage', c.get('percentage_of_total', 0.0))
            amt = c.get('total_amount', 0.0)
            lines.append(f"| {c['category']} | INR {amt:,.2f} | {pct:.1f}% |")

    lines.append("")
    return "\n".join(lines)
