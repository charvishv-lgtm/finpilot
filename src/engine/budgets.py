"""FinPilot Budget Analysis Engine Module.

Computes budget utilization, flags overages & warnings, and calculates
committed budget (spent so far + upcoming recurring obligations in the month).
All math is strictly deterministic in Python/pandas.
"""

from datetime import date, datetime, timedelta
from typing import Any, Dict, List, Optional, Union
import pandas as pd

from src.engine.recurring import list_subscriptions


def _normalize_budgets(budgets: Union[List[Dict[str, Any]], Dict[str, float]]) -> Dict[str, float]:
    """Convert various budget input formats (dict or list of dicts) into {category: limit}."""
    if not budgets:
        return {}
    if isinstance(budgets, dict):
        return {str(k).strip(): float(v) for k, v in budgets.items()}
    if isinstance(budgets, list):
        res = {}
        for b in budgets:
            cat = str(b.get("category", "")).strip()
            lim = b.get("monthly_limit", b.get("limit", b.get("budget_limit", 0.0)))
            if cat:
                res[cat] = float(lim)
        return res
    return {}


def check_budget(
    df: pd.DataFrame,
    budgets: Union[List[Dict[str, Any]], Dict[str, float]],
    month: str,
) -> List[Dict[str, Any]]:
    """Compare actual category spending against user-defined budget limits for a given month.

    Args:
        df (pd.DataFrame): Standard transactions DataFrame.
        budgets (Union[List[Dict[str, Any]], Dict[str, float]]): Budget limits.
        month (str): Target month in 'YYYY-MM' format (e.g. '2026-03').

    Returns:
        List[Dict[str, Any]]: List of budget statuses per category:
            [
                {
                    "category": str,
                    "budget_limit": float,
                    "limit": float,
                    "actual_spent": float,
                    "spent": float,
                    "remaining": float,
                    "utilization_pct": float,
                    "pct_used": float,
                    "status": str # "over_budget" | "warning" | "on_track"
                },
                ...
            ]
    """
    budget_map = _normalize_budgets(budgets)
    if not budget_map:
        return []

    if df is None or df.empty:
        results = []
        for cat, limit in budget_map.items():
            results.append({
                "category": cat,
                "budget_limit": round(limit, 2),
                "limit": round(limit, 2),
                "actual_spent": 0.0,
                "spent": 0.0,
                "remaining": round(limit, 2),
                "utilization_pct": 0.0,
                "pct_used": 0.0,
                "status": "on_track",
            })
        return results

    work_df = df.copy()
    if not pd.api.types.is_datetime64_any_dtype(work_df["date"]):
        work_df["date"] = pd.to_datetime(work_df["date"])

    # Filter for target month debits excluding transfers
    m_mask = work_df["date"].dt.strftime("%Y-%m") == month
    expense_mask = (work_df["type"].str.lower() == "debit") & (~work_df["category"].str.lower().isin(["income", "savings"]))
    month_df = work_df[m_mask & expense_mask]

    actual_spent_map = month_df.groupby("category")["amount"].sum().to_dict()

    results: List[Dict[str, Any]] = []
    for cat, limit in budget_map.items():
        # Match case-insensitively
        spent = 0.0
        for actual_cat, actual_amt in actual_spent_map.items():
            if actual_cat.lower() == cat.lower():
                spent += float(actual_amt)

        limit_val = float(limit)
        remaining = round(limit_val - spent, 2)
        pct_used = round((spent / limit_val * 100), 2) if limit_val > 0 else 0.0

        if spent > limit_val:
            status = "over_budget"
        elif pct_used >= 80.0:
            status = "warning"
        else:
            status = "on_track"

        results.append({
            "category": cat,
            "budget_limit": round(limit_val, 2),
            "limit": round(limit_val, 2),
            "actual_spent": round(spent, 2),
            "spent": round(spent, 2),
            "remaining": remaining,
            "utilization_pct": pct_used,
            "pct_used": pct_used,
            "status": status,
        })

    results.sort(key=lambda x: x["utilization_pct"], reverse=True)
    return results


def get_committed_budget(
    df: pd.DataFrame,
    budgets: Union[List[Dict[str, Any]], Dict[str, float]],
    month: str,
) -> Dict[str, Any]:
    """Calculate total committed budget for the month (spent so far + upcoming recurring obligations in the month).

    Args:
        df (pd.DataFrame): Standard transactions DataFrame.
        budgets (Union[List[Dict[str, Any]], Dict[str, float]]): Budget limits by category.
        month (str): Target month in 'YYYY-MM' format.

    Returns:
        Dict[str, Any]: Committed budget summary:
            {
                "month": str,
                "total_budget": float,
                "actual_spent_so_far": float,
                "upcoming_committed_recurring": float,
                "total_committed": float,
                "uncommitted_remaining": float,
                "committed_pct": float,
                "category_breakdown": List[Dict[str, Any]]
            }
    """
    budget_map = _normalize_budgets(budgets)
    total_budget = sum(budget_map.values()) if budget_map else 0.0

    if df is None or df.empty:
        return {
            "month": month,
            "total_budget": round(total_budget, 2),
            "actual_spent_so_far": 0.0,
            "upcoming_committed_recurring": 0.0,
            "total_committed": 0.0,
            "uncommitted_remaining": round(total_budget, 2),
            "committed_pct": 0.0,
            "category_breakdown": [],
        }

    work_df = df.copy()
    if not pd.api.types.is_datetime64_any_dtype(work_df["date"]):
        work_df["date"] = pd.to_datetime(work_df["date"])

    # 1. Spent so far in target month
    m_mask = work_df["date"].dt.strftime("%Y-%m") == month
    expense_mask = (work_df["type"].str.lower() == "debit") & (~work_df["category"].str.lower().isin(["income", "savings"]))
    month_df = work_df[m_mask & expense_mask]

    actual_spent_so_far = float(month_df["amount"].sum()) if not month_df.empty else 0.0

    # 2. Upcoming recurring obligations for the rest of the target month
    subs = list_subscriptions(df)
    target_dt = pd.to_datetime(f"{month}-01")
    # End of target month
    next_month_dt = (target_dt + pd.DateOffset(months=1))
    month_end_dt = next_month_dt - timedelta(days=1)

    # Reference date: latest transaction date within the target month (or month start)
    if not month_df.empty:
        ref_dt = month_df["date"].max()
    else:
        ref_dt = target_dt

    upcoming_recurring_total = 0.0
    upcoming_per_cat: Dict[str, float] = {}

    for sub in subs:
        due_dt = pd.to_datetime(sub["next_due_date"])
        # If due date is before ref_dt, roll forward
        while due_dt <= ref_dt and due_dt < month_end_dt:
            due_dt += timedelta(days=sub["interval_days"])

        # Check if due between ref_dt and end of the target month
        if ref_dt < due_dt <= month_end_dt:
            amt = float(sub["estimated_amount"])
            cat = str(sub.get("category", "Other"))
            upcoming_recurring_total += amt
            upcoming_per_cat[cat] = upcoming_per_cat.get(cat, 0.0) + amt

    total_committed = actual_spent_so_far + upcoming_recurring_total
    uncommitted_remaining = max(0.0, total_budget - total_committed)
    committed_pct = round((total_committed / total_budget * 100), 2) if total_budget > 0 else 0.0

    # Per category committed breakdown
    cat_spent_map = month_df.groupby("category")["amount"].sum().to_dict() if not month_df.empty else {}
    all_cats = set(budget_map.keys()) | set(cat_spent_map.keys()) | set(upcoming_per_cat.keys())

    cat_breakdowns = []
    for cat in sorted(all_cats):
        b_lim = budget_map.get(cat, 0.0)
        c_spent = float(cat_spent_map.get(cat, 0.0))
        c_up = float(upcoming_per_cat.get(cat, 0.0))
        c_comm = c_spent + c_up
        c_rem = max(0.0, b_lim - c_comm) if b_lim > 0 else 0.0
        c_pct = round((c_comm / b_lim * 100), 2) if b_lim > 0 else 0.0

        cat_breakdowns.append({
            "category": cat,
            "budget_limit": round(b_lim, 2),
            "spent_so_far": round(c_spent, 2),
            "upcoming_recurring": round(c_up, 2),
            "committed_total": round(c_comm, 2),
            "uncommitted_remaining": round(c_rem, 2),
            "committed_pct": c_pct,
        })

    return {
        "month": month,
        "total_budget": round(total_budget, 2),
        "actual_spent_so_far": round(actual_spent_so_far, 2),
        "upcoming_committed_recurring": round(upcoming_recurring_total, 2),
        "total_committed": round(total_committed, 2),
        "uncommitted_remaining": round(uncommitted_remaining, 2),
        "committed_pct": committed_pct,
        "category_breakdown": cat_breakdowns,
    }
