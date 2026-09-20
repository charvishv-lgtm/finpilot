"""FinPilot Insights Generator Module (Feature F10).

Builds a structured facts dictionary solely from deterministic engine functions,
and generates grounded, concise insights (4-6 items) using an LLM with strict grounding
or a deterministic rule-based fallback if the LLM call fails.
"""

import json
import logging
from typing import Any, Dict, List, Optional
import pandas as pd

from src.engine.summary import get_monthly_summary, get_top_categories
from src.engine.compare import compare_months
from src.engine.recurring import list_subscriptions, get_upcoming_obligations
from src.engine.anomalies import detect_anomalies
from src.engine.budgets import check_budget, get_committed_budget
from src.engine.goals import goal_progress
from src.llm import ask, LLMError

logger = logging.getLogger(__name__)


def build_facts(
    df: pd.DataFrame,
    budgets: Optional[Dict[str, float]] = None,
    goals: Optional[List[Dict[str, Any]]] = None,
    month: Optional[str] = None,
) -> Dict[str, Any]:
    """Build a comprehensive, deterministic facts dictionary for a specific month.

    Args:
        df (pd.DataFrame): Normalized transactions dataframe.
        budgets (Optional[Dict[str, float]]): Monthly budget limits per category.
        goals (Optional[List[Dict[str, Any]]]): List of financial goal definitions.
        month (Optional[str]): Month in 'YYYY-MM' format. If None, latest month is used.

    Returns:
        Dict[str, Any]: Compact facts dictionary containing summary, top categories,
            MoM comparisons, recurring/subscriptions, anomalies, budgets, and goals.
    """
    if df is None or df.empty:
        return {
            "month": month or "",
            "monthly_summary": {},
            "top_categories": [],
            "month_over_month": {},
            "subscriptions": [],
            "upcoming_obligations": [],
            "anomalies": [],
            "budgets": {},
            "goals": [],
        }

    df_copy = df.copy()
    df_copy["date"] = pd.to_datetime(df_copy["date"], errors="coerce")
    valid_dates = df_copy["date"].dropna()

    if not month:
        if not valid_dates.empty:
            month = valid_dates.max().strftime("%Y-%m")
        else:
            month = "2026-03"

    # Reference date for upcoming/goal calculations
    matching = df_copy[df_copy["date"].dt.strftime("%Y-%m") == month]
    if not matching.empty:
        ref_date = matching["date"].max().strftime("%Y-%m-%d")
    else:
        ref_date = f"{month}-01"

    # 1. Monthly Summary
    monthly_summary = get_monthly_summary(df, month=month)

    # 2. Top Categories
    top_categories = get_top_categories(df, month=month, n=5)

    # 3. Month over Month changes
    # Find previous month present in dataset
    all_months = sorted(df_copy["date"].dt.strftime("%Y-%m").dropna().unique().tolist())
    mom_data: Dict[str, Any] = {}
    if month in all_months:
        idx = all_months.index(month)
        if idx > 0:
            prev_month = all_months[idx - 1]
            mom_data = compare_months(df, prev_month, month)
        else:
            # Try calendar previous month
            y, m = map(int, month.split("-"))
            prev_m = 12 if m == 1 else m - 1
            prev_y = y - 1 if m == 1 else y
            prev_str = f"{prev_y:04d}-{prev_m:02d}"
            if prev_str in all_months:
                mom_data = compare_months(df, prev_str, month)

    # 4. Subscriptions & upcoming obligations
    subs = list_subscriptions(df)
    upcoming = get_upcoming_obligations(df, days=30, reference_date=ref_date)

    # 5. Anomalies
    anomalies = detect_anomalies(df, month=month)

    # 6. Budgets
    budget_data: Dict[str, Any] = {}
    if budgets:
        budget_data = {
            "check": check_budget(df, budgets, month=month),
            "committed": get_committed_budget(df, budgets, month=month),
        }

    # 7. Goals
    goal_data: List[Dict[str, Any]] = []
    if goals:
        for g in goals:
            try:
                prog = goal_progress(df, g, reference_date=ref_date)
                goal_data.append(prog)
            except Exception as e:
                logger.warning("Error evaluating goal %s: %s", g.get("name"), e)

    return {
        "month": month,
        "reference_date": ref_date,
        "monthly_summary": monthly_summary,
        "top_categories": top_categories,
        "month_over_month": mom_data,
        "subscriptions": subs,
        "upcoming_obligations": upcoming,
        "anomalies": anomalies,
        "budgets": budget_data,
        "goals": goal_data,
    }


def _generate_fallback_insights(facts: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Deterministic rule-based fallback generating 4 to 6 structured insights."""
    insights: List[Dict[str, Any]] = []
    month = facts.get("month", "")
    summary = facts.get("monthly_summary", {})
    income = summary.get("total_income", 0.0)
    expenses = summary.get("total_expenses", 0.0)
    net_savings = summary.get("net_savings", 0.0)
    savings_rate = summary.get("savings_rate", 0.0)

    # 1. Budget Alerts / Overruns
    budgets_info = facts.get("budgets", {}).get("check", [])
    if isinstance(budgets_info, dict):
        categories_over = budgets_info.get("categories_over_budget", [])
        categories_warning = budgets_info.get("categories_warning", [])
    elif isinstance(budgets_info, list):
        categories_over = [c for c in budgets_info if c.get("status") in ["over", "over_budget"]]
        categories_warning = [c for c in budgets_info if c.get("status") in ["warning", "warning_near_limit"]]
    else:
        categories_over, categories_warning = [], []

    if categories_over:
        names = [f"{c['category']} (spent INR {c.get('spent', 0.0):,.2f} vs limit INR {c.get('limit', 0.0):,.2f})" for c in categories_over]
        insights.append({
            "title": f"Budget Exceeded in {len(categories_over)} Categories",
            "detail": f"In {month}, spending exceeded your set limits in: {'; '.join(names)}.",
            "severity": "alert",
        })
    elif categories_warning:
        names = [f"{c['category']} ({c.get('pct_used', c.get('utilization_pct', 0.0)):.1f}% used)" for c in categories_warning]
        insights.append({
            "title": "Categories Nearing Budget Limit",
            "detail": f"In {month}, the following categories used over 80% of budget: {', '.join(names)}.",
            "severity": "warning",
        })

    # 2. Anomalies Detected
    anomalies = facts.get("anomalies", [])
    if anomalies:
        top_anom = anomalies[0]
        insights.append({
            "title": "Unusual Spending Detected",
            "detail": (
                f"Flagged {len(anomalies)} anomalies in {month}. Largest: {top_anom.get('merchant', 'Transaction')} "
                f"of INR {top_anom.get('amount', 0.0):,.2f} ({top_anom.get('anomaly_reason', 'Spike')})."
            ),
            "severity": "warning",
        })

    # 3. Month-over-Month Spending Shifts
    mom = facts.get("month_over_month", {})
    increased = mom.get("increased_categories", [])
    if increased:
        top_inc = increased[0]
        insights.append({
            "title": f"Sharp Spend Increase in {top_inc.get('category')}",
            "detail": (
                f"Spending in {top_inc.get('category')} increased by INR {top_inc.get('diff_amount', 0.0):,.2f} "
                f"(+{top_inc.get('diff_pct', 0.0):.1f}%) compared to {mom.get('month_a', 'last month')} "
                f"(INR {top_inc.get('amount_a', 0.0):,.2f} -> INR {top_inc.get('amount_b', 0.0):,.2f})."
            ),
            "severity": "info" if top_inc.get("diff_pct", 0) < 50 else "warning",
        })

    # 4. Subscription Changes / Upcoming Renewals
    subs = facts.get("subscriptions", [])
    price_changed_subs = [s for s in subs if s.get("price_changed")]
    if price_changed_subs:
        s0 = price_changed_subs[0]
        insights.append({
            "title": f"Subscription Price Increase: {s0.get('merchant')}",
            "detail": (
                f"{s0.get('merchant')} changed price from INR {s0.get('previous_amount', 0.0):,.2f} to "
                f"INR {s0.get('current_amount', 0.0):,.2f} (+{s0.get('price_change_pct', 0.0):.1f}%)."
            ),
            "severity": "warning",
        })
    elif subs:
        total_sub_monthly = sum(s.get("amount", 0.0) for s in subs if s.get("frequency") == "monthly")
        insights.append({
            "title": "Active Subscriptions Tracking",
            "detail": f"You currently maintain {len(subs)} recurring subscriptions totaling approx INR {total_sub_monthly:,.2f}/month.",
            "severity": "info",
        })

    # 5. Goal Progress
    goals = facts.get("goals", [])
    if goals:
        behind_goals = [g for g in goals if not g.get("on_track")]
        if behind_goals:
            bg = behind_goals[0]
            insights.append({
                "title": f"Savings Goal Behind: {bg.get('goal_name')}",
                "detail": (
                    f"Target is INR {bg.get('target_amount', 0.0):,.2f} by {bg.get('deadline')}. "
                    f"Required savings of INR {bg.get('required_monthly_savings', 0.0):,.2f}/month has a gap of "
                    f"INR {bg.get('gap_per_month', 0.0):,.2f}/month."
                ),
                "severity": "warning",
            })
        else:
            g0 = goals[0]
            insights.append({
                "title": f"Goal on Track: {g0.get('goal_name')}",
                "detail": f"Saved INR {g0.get('current_saved', 0.0):,.2f} of INR {g0.get('target_amount', 0.0):,.2f} ({g0.get('progress_pct', 0.0):.1f}%).",
                "severity": "success",
            })

    # 6. Overall Cash Flow & Savings Rate
    if len(insights) < 4:
        if net_savings >= 0:
            insights.append({
                "title": "Positive Monthly Net Savings",
                "detail": (
                    f"Total income of INR {income:,.2f} exceeded expenses of INR {expenses:,.2f}, resulting in net savings "
                    f"of INR {net_savings:,.2f} ({savings_rate:.1f}% savings rate)."
                ),
                "severity": "success",
            })
        else:
            insights.append({
                "title": "Negative Cash Flow for Month",
                "detail": (
                    f"Expenses of INR {expenses:,.2f} exceeded income of INR {income:,.2f}, creating a deficit "
                    f"of INR {abs(net_savings):,.2f}."
                ),
                "severity": "alert",
            })

    # 7. Top Spending Category if needed to reach 4-6
    if len(insights) < 4:
        top_cats = facts.get("top_categories", [])
        if top_cats:
            tc = top_cats[0]
            insights.append({
                "title": f"Top Expense Category: {tc.get('category')}",
                "detail": f"{tc.get('category')} represents {tc.get('percentage', 0.0):.1f}% of total expenses at INR {tc.get('total_amount', 0.0):,.2f}.",
                "severity": "info",
            })

    # Return between 4 and 6 items
    return insights[:6]


def generate_insights(facts: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Generate 4 to 6 concise, grounded insights from deterministic facts.

    Uses LLM with strict grounding instructions, falling back to deterministic
    rules if the LLM is unavailable or fails.

    Args:
        facts (Dict[str, Any]): Structured financial facts dictionary.

    Returns:
        List[Dict[str, Any]]: List of insight items, each containing:
            - title (str): Short summary header.
            - detail (str): Specific data-backed sentence with merchant/category/amount.
            - severity (str): 'info' | 'warning' | 'alert' | 'success'.
    """
    system_prompt = (
        "You are FinPilot's analytical insight generator. Your role is strictly to explain the user's "
        "financial data based ONLY on the provided JSON facts without providing financial or investment advisory.\n\n"
        "STRICT RULES:\n"
        "1. Use ONLY numbers, names, and metrics present in the provided facts JSON.\n"
        "2. Do NOT invent, extrapolate, or hallucinate any financial figures or transactions.\n"
        "3. Provide NO investment advice, portfolio recommendations, or speculative financial advice.\n"
        "4. Be highly specific: name exact merchants, categories, and currency amounts (INR).\n"
        "5. Return EXACTLY a JSON array of 4 to 6 objects with fields:\n"
        "   - 'title': concise 3-7 word headline\n"
        "   - 'detail': 1-2 sentence specific factual explanation citing exact numbers\n"
        "   - 'severity': one of 'info', 'warning', 'alert', 'success'\n"
        "Output pure JSON array only."
    )

    user_prompt = f"Analyze the following financial facts for {facts.get('month', 'the period')} and return 4-6 insights:\n\n{json.dumps(facts, indent=2)}"

    try:
        raw_response = ask(prompt=user_prompt, system=system_prompt, json_mode=True, temperature=0.1)
        # Parse JSON
        parsed = json.loads(raw_response)
        if isinstance(parsed, dict) and "insights" in parsed:
            parsed = parsed["insights"]
        if isinstance(parsed, list) and len(parsed) >= 2:
            validated = []
            for item in parsed:
                if isinstance(item, dict) and "title" in item and "detail" in item:
                    sev = str(item.get("severity", "info")).lower()
                    if sev not in ["info", "warning", "alert", "success"]:
                        sev = "info"
                    validated.append({
                        "title": str(item["title"]),
                        "detail": str(item["detail"]),
                        "severity": sev,
                    })
            if len(validated) >= 3:
                return validated[:6]
    except Exception as e:
        logger.info("LLM insight generation failed (%s), using deterministic fallback.", e)

    return _generate_fallback_insights(facts)
