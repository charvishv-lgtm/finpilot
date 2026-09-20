"""FinPilot Financial Goals Engine Module.

Analyzes progress toward savings goals (purchases or emergency funds),
projects completion timelines, and deterministically computes category cutback suggestions.
All math is strictly deterministic in Python/pandas.
"""

from datetime import date, datetime
from typing import Any, Dict, List, Optional, Union
import numpy as np
import pandas as pd

from src.engine.summary import get_monthly_summary

DISCRETIONARY_CATEGORIES = ["Dining", "Shopping", "Entertainment", "Subscriptions"]


def goal_progress(
    df: pd.DataFrame,
    goal: Dict[str, Any],
    reference_date: Optional[Union[str, date, datetime]] = None,
) -> Dict[str, Any]:
    """Analyze progress toward a financial goal and project completion or required adjustments.

    Args:
        df (pd.DataFrame): Standard transactions DataFrame.
        goal (Dict[str, Any]): Goal spec with keys:
            {
                "name": str,
                "target_amount": float,
                "current_saved": float (or current_amount),
                "deadline": str ("YYYY-MM-DD"),
                "type": str ("purchase" | "emergency_fund"),
                "months_of_expenses": int (optional, for emergency funds)
            }
        reference_date (Optional): Starting date for calculation (defaults to max date in df).

    Returns:
        Dict[str, Any]: Complete goal progress metrics and deterministic suggestions.
    """
    if goal is None:
        goal = {}

    work_df = df.copy() if df is not None and not df.empty else pd.DataFrame()
    if not work_df.empty and not pd.api.types.is_datetime64_any_dtype(work_df["date"]):
        work_df["date"] = pd.to_datetime(work_df["date"])

    # Determine reference date
    if reference_date is None:
        ref_dt = work_df["date"].max() if not work_df.empty else pd.Timestamp.now()
    elif isinstance(reference_date, str):
        ref_dt = pd.to_datetime(reference_date)
    else:
        ref_dt = pd.to_datetime(reference_date)

    goal_name = goal.get("name", "Savings Goal")
    goal_type = goal.get("type", "purchase")
    goal_id = goal.get("id", goal.get("goal_id", 1))

    # 1. Historical monthly expenses and savings analysis (last 3-4 months)
    recent_months: List[str] = []
    if not work_df.empty:
        all_months = sorted(list(work_df["date"].dt.strftime("%Y-%m").unique()))
        recent_months = all_months[-3:] if len(all_months) >= 3 else all_months

    monthly_savings_list: List[float] = []
    monthly_expenses_list: List[float] = []
    discretionary_spend_map: Dict[str, List[float]] = {cat: [] for cat in DISCRETIONARY_CATEGORIES}

    for m in recent_months:
        summary = get_monthly_summary(work_df, m)
        monthly_savings_list.append(summary["net_savings"])
        monthly_expenses_list.append(summary["total_expenses"])

        m_df = work_df[(work_df["date"].dt.strftime("%Y-%m") == m) & (work_df["type"].str.lower() == "debit")]
        cat_sums = m_df.groupby("category")["amount"].sum().to_dict()
        for cat in DISCRETIONARY_CATEGORIES:
            discretionary_spend_map[cat].append(float(cat_sums.get(cat, 0.0)))

    avg_actual_monthly_savings = float(np.mean(monthly_savings_list)) if monthly_savings_list else 0.0
    avg_monthly_expenses = float(np.mean(monthly_expenses_list)) if monthly_expenses_list else 0.0

    # 2. Target Amount calculation
    target_amount = float(goal.get("target_amount", 0.0))
    if goal_type == "emergency_fund" and target_amount <= 0.0:
        months_cov = int(goal.get("months_of_expenses", 6))
        target_amount = round(months_cov * (avg_monthly_expenses if avg_monthly_expenses > 0 else 30000.0), 2)
    elif target_amount <= 0.0:
        target_amount = 100000.0

    current_saved = float(goal.get("current_saved", goal.get("current_amount", 0.0)))
    remaining_amount = max(0.0, round(target_amount - current_saved, 2))
    progress_pct = round((current_saved / target_amount * 100), 2) if target_amount > 0 else 100.0

    # 3. Timeline & Months Remaining
    deadline_str = goal.get("deadline", "2026-12-31")
    try:
        deadline_dt = pd.to_datetime(deadline_str)
        days_left = (deadline_dt - ref_dt).days
        months_left = max(1, int(np.ceil(days_left / 30.44))) if days_left > 0 else 1
    except Exception:
        months_left = 6
        deadline_str = (ref_dt + pd.DateOffset(months=6)).strftime("%Y-%m-%d")

    # 4. Required Savings vs Actual Savings
    if remaining_amount == 0:
        required_monthly_savings = 0.0
    else:
        required_monthly_savings = round(remaining_amount / months_left, 2)

    gap_per_month = max(0.0, round(required_monthly_savings - avg_actual_monthly_savings, 2))
    projected_shortfall = round(gap_per_month * months_left, 2)
    on_track = bool(avg_actual_monthly_savings >= required_monthly_savings or remaining_amount == 0)
    status = "achieved" if remaining_amount == 0 else ("on_track" if on_track else "behind")

    # 5. Projected Completion Date
    if remaining_amount == 0:
        projected_completion_date = "Goal Achieved"
    elif avg_actual_monthly_savings > 0:
        months_needed = int(np.ceil(remaining_amount / avg_actual_monthly_savings))
        projected_completion_date = (ref_dt + pd.DateOffset(months=months_needed)).strftime("%Y-%m-%d")
    else:
        projected_completion_date = "Indefinite (net monthly savings <= 0)"

    # 6. Deterministic Suggestions
    suggestions: List[str] = []
    if remaining_amount == 0:
        suggestions.append("Congratulations! You have already fully achieved this financial goal.")
    elif on_track:
        suggestions.append(
            f"You are currently on track! Maintaining your average net savings of INR {avg_actual_monthly_savings:,.2f}/month will reach your target before {deadline_str}."
        )
    else:
        suggestions.append(
            f"Monthly shortfall is INR {gap_per_month:,.2f}/month (Projected total gap: INR {projected_shortfall:,.2f})."
        )
        # Compute discretionary savings options
        avg_discretionary = {cat: float(np.mean(vals)) if vals else 0.0 for cat, vals in discretionary_spend_map.items()}
        sorted_disc = sorted(avg_discretionary.items(), key=lambda x: x[1], reverse=True)

        for cat, avg_spend in sorted_disc[:3]:
            if avg_spend > 500.0:
                cut_10 = round(avg_spend * 0.10, 2)
                cut_20 = round(avg_spend * 0.20, 2)
                pct_gap_closed_20 = min(100.0, round((cut_20 / gap_per_month * 100), 1)) if gap_per_month > 0 else 100.0

                if cut_20 >= gap_per_month:
                    suggestions.append(
                        f"Reducing {cat} spending by INR {gap_per_month:,.2f}/month (currently averaging INR {avg_spend:,.2f}/month) will fully close your monthly gap."
                    )
                else:
                    suggestions.append(
                        f"Reducing {cat} by 20% (saves INR {cut_20:,.2f}/month) closes {pct_gap_closed_20}% of your required monthly savings deficit."
                    )

    return {
        "goal_name": goal_name,
        "goal_id": goal_id,
        "type": goal_type,
        "target_amount": round(target_amount, 2),
        "current_saved": round(current_saved, 2),
        "current_amount": round(current_saved, 2),
        "remaining_amount": round(remaining_amount, 2),
        "progress_pct": progress_pct,
        "deadline": deadline_str,
        "months_left": months_left,
        "months_remaining": months_left,
        "required_monthly_savings": required_monthly_savings,
        "avg_actual_monthly_savings": round(avg_actual_monthly_savings, 2),
        "gap_per_month": gap_per_month,
        "projected_shortfall": projected_shortfall,
        "on_track": on_track,
        "status": status,
        "projected_completion_date": projected_completion_date,
        "suggestions": suggestions,
        "suggested_actions": suggestions,
    }
