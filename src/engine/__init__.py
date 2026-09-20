"""FinPilot Deterministic Engine Package.

Exports the core calculation engines and stub contracts.
All numbers come from deterministic Python engine functions.
The LLM never performs arithmetic.
"""

from typing import Any, Dict, List, Optional, Union
import pandas as pd

# Import real engine implementations for Phase 2
from src.engine.anomalies import detect_anomalies
from src.engine.recurring import get_upcoming_obligations, list_subscriptions
from src.engine.summary import get_monthly_summary, get_top_categories

# ----------------------------------------------------------------------
# Stub Contracts (Phases 3-5 implementations)
# ----------------------------------------------------------------------

def compare_months(df: pd.DataFrame, month_a: str, month_b: str) -> Dict[str, Any]:
    """Compare expenses and category spending between two months.

    Args:
        df (pd.DataFrame): Standard transactions DataFrame.
        month_a (str): Base month in 'YYYY-MM' format.
        month_b (str): Comparison month in 'YYYY-MM' format.

    Returns:
        Dict[str, Any]: Comparison metrics.
    """
    return {
        "month_a": month_a,
        "month_b": month_b,
        "total_expense_a": 28000.00,
        "total_expense_b": 32450.00,
        "expense_change_amount": 4450.00,
        "expense_change_pct": 15.89,
        "category_breakdown": [
            {"category": "Dining", "amount_a": 2500.00, "amount_b": 4200.00, "diff_amount": 1700.00, "diff_pct": 68.0},
            {"category": "Groceries", "amount_a": 6000.00, "amount_b": 6500.00, "diff_amount": 500.00, "diff_pct": 8.33},
            {"category": "Rent", "amount_a": 15000.00, "amount_b": 15000.00, "diff_amount": 0.00, "diff_pct": 0.0},
            {"category": "Transport", "amount_a": 3000.00, "amount_b": 2251.00, "diff_amount": -749.00, "diff_pct": -24.97},
        ],
    }


def check_budget(df: pd.DataFrame, budgets: Union[List[Dict[str, Any]], Dict[str, float]], month: str) -> List[Dict[str, Any]]:
    """Compare actual category spending against user-defined budget limits for a given month.

    Args:
        df (pd.DataFrame): Standard transactions DataFrame.
        budgets (Union[List[Dict[str, Any]], Dict[str, float]]): Budget limits by category.
        month (str): Target month in 'YYYY-MM' format.

    Returns:
        List[Dict[str, Any]]: Budget utilization per category.
    """
    return [
        {
            "category": "Dining",
            "budget_limit": 3500.00,
            "actual_spent": 4200.00,
            "remaining": -700.00,
            "utilization_pct": 120.0,
            "status": "over_budget",
        },
        {
            "category": "Groceries",
            "budget_limit": 8000.00,
            "actual_spent": 6500.00,
            "remaining": 1500.00,
            "utilization_pct": 81.25,
            "status": "on_track",
        },
        {
            "category": "Transport",
            "budget_limit": 3000.00,
            "actual_spent": 2251.00,
            "remaining": 749.00,
            "utilization_pct": 75.03,
            "status": "on_track",
        },
    ]


def get_committed_budget(df: pd.DataFrame, budgets: Union[List[Dict[str, Any]], Dict[str, float]], month: str) -> Dict[str, Any]:
    """Calculate total committed budget (actual spending so far + upcoming recurring obligations in the month).

    Args:
        df (pd.DataFrame): Standard transactions DataFrame.
        budgets (Union[List[Dict[str, Any]], Dict[str, float]]): Budget limits by category.
        month (str): Target month in 'YYYY-MM' format.

    Returns:
        Dict[str, Any]: Committed budget summary.
    """
    return {
        "month": month,
        "total_budget": 35000.00,
        "actual_spent_so_far": 26000.00,
        "upcoming_committed_recurring": 3500.00,
        "total_committed": 29500.00,
        "uncommitted_remaining": 5500.00,
        "committed_pct": 84.29,
    }


def goal_progress(df: pd.DataFrame, goal: Dict[str, Any]) -> Dict[str, Any]:
    """Analyze progress toward a financial goal and project completion or required adjustments.

    Args:
        df (pd.DataFrame): Standard transactions DataFrame.
        goal (Dict[str, Any]): Goal specification.

    Returns:
        Dict[str, Any]: Goal status and projections.
    """
    target = float(goal.get("target_amount", 100000.0))
    current = float(goal.get("current_amount", 40000.0))
    remaining = max(0.0, target - current)
    return {
        "goal_name": goal.get("name", "Emergency Fund"),
        "target_amount": target,
        "current_amount": current,
        "remaining_amount": remaining,
        "progress_pct": round((current / target * 100) if target > 0 else 100.0, 2),
        "deadline": goal.get("deadline", "2026-12-31"),
        "months_remaining": 9,
        "required_monthly_savings": 6666.67,
        "avg_actual_monthly_savings": 5000.00,
        "status": "behind",
        "projected_shortfall": 15000.00,
        "suggested_actions": [
            "Reduce Dining by INR 1,666/month to meet target deadline without deficit."
        ],
    }


__all__ = [
    "get_monthly_summary",
    "get_top_categories",
    "list_subscriptions",
    "get_upcoming_obligations",
    "detect_anomalies",
    "compare_months",
    "check_budget",
    "get_committed_budget",
    "goal_progress",
]
