"""FinPilot Deterministic Engine Contract & Stub Module.

This module exposes the public API signatures and data contracts for all
deterministic financial computation engines. All functions return dummy/example-shaped
data so dependent modules (agents, tools, UI) can be developed in parallel.

Rule: All numbers must come from deterministic engine functions.
The LLM never performs arithmetic.
"""

from typing import Any, Dict, List, Optional, Union
import pandas as pd


def get_monthly_summary(df: pd.DataFrame, month: str) -> Dict[str, Any]:
    """Calculate monthly income, expenses, net savings, and savings rate.

    Args:
        df (pd.DataFrame): Standard transactions DataFrame.
        month (str): Target month in 'YYYY-MM' format (e.g. '2026-03').

    Returns:
        Dict[str, Any]: Exact shape:
            {
                "month": str,                 # e.g. "2026-03"
                "total_income": float,        # e.g. 50000.00
                "total_expenses": float,      # e.g. 32450.00
                "net_savings": float,         # e.g. 17550.00 (income - expenses)
                "savings_rate_pct": float,    # e.g. 35.1 (net_savings / total_income * 100)
                "transaction_count": int      # e.g. 42
            }
    """
    return {
        "month": month,
        "total_income": 50000.00,
        "total_expenses": 32450.00,
        "net_savings": 17550.00,
        "savings_rate_pct": 35.1,
        "transaction_count": 42,
    }


def get_top_categories(df: pd.DataFrame, month: str, n: int = 5) -> List[Dict[str, Any]]:
    """Retrieve top N spending categories for a given month sorted by total amount descending.

    Args:
        df (pd.DataFrame): Standard transactions DataFrame.
        month (str): Target month in 'YYYY-MM' format.
        n (int, optional): Number of top categories to return. Defaults to 5.

    Returns:
        List[Dict[str, Any]]: List of category breakdowns. Exact shape per item:
            [
                {
                    "category": str,           # e.g. "Rent"
                    "total_amount": float,     # e.g. 15000.00
                    "percentage_of_total": float, # e.g. 46.22 (% of total monthly expenses)
                    "transaction_count": int   # e.g. 1
                },
                ...
            ]
    """
    dummy_top = [
        {"category": "Rent", "total_amount": 15000.00, "percentage_of_total": 46.22, "transaction_count": 1},
        {"category": "Groceries", "total_amount": 6500.00, "percentage_of_total": 20.03, "transaction_count": 8},
        {"category": "Dining", "total_amount": 4200.00, "percentage_of_total": 12.94, "transaction_count": 6},
        {"category": "Utilities", "total_amount": 2500.00, "percentage_of_total": 7.70, "transaction_count": 3},
        {"category": "Subscriptions", "total_amount": 1499.00, "percentage_of_total": 4.62, "transaction_count": 4},
    ]
    return dummy_top[:n]


def list_subscriptions(df: pd.DataFrame) -> List[Dict[str, Any]]:
    """Identify recurring payments and subscriptions from historical transactions.

    Args:
        df (pd.DataFrame): Standard transactions DataFrame.

    Returns:
        List[Dict[str, Any]]: List of recurring subscriptions. Exact shape per item:
            [
                {
                    "merchant": str,            # e.g. "Netflix"
                    "category": str,            # e.g. "Subscriptions"
                    "estimated_amount": float,  # e.g. 499.00
                    "cadence": str,             # e.g. "monthly", "weekly", "yearly"
                    "interval_days": int,       # e.g. 30
                    "last_payment_date": str,   # e.g. "2026-03-05"
                    "next_due_date": str,       # e.g. "2026-04-04"
                    "occurrence_count": int     # e.g. 4
                },
                ...
            ]
    """
    return [
        {
            "merchant": "Netflix",
            "category": "Subscriptions",
            "estimated_amount": 499.00,
            "cadence": "monthly",
            "interval_days": 30,
            "last_payment_date": "2026-03-05",
            "next_due_date": "2026-04-04",
            "occurrence_count": 4,
        },
        {
            "merchant": "Spotify",
            "category": "Subscriptions",
            "estimated_amount": 119.00,
            "cadence": "monthly",
            "interval_days": 30,
            "last_payment_date": "2026-03-12",
            "next_due_date": "2026-04-11",
            "occurrence_count": 5,
        },
        {
            "merchant": "Broadband Internet",
            "category": "Utilities",
            "estimated_amount": 899.00,
            "cadence": "monthly",
            "interval_days": 30,
            "last_payment_date": "2026-03-01",
            "next_due_date": "2026-03-31",
            "occurrence_count": 6,
        },
    ]


def get_upcoming_obligations(df: pd.DataFrame, days: int = 30) -> List[Dict[str, Any]]:
    """Project recurring financial obligations due in the next N days.

    Args:
        df (pd.DataFrame): Standard transactions DataFrame.
        days (int, optional): Lookahead window in days. Defaults to 30.

    Returns:
        List[Dict[str, Any]]: List of projected upcoming obligations. Exact shape per item:
            [
                {
                    "merchant": str,            # e.g. "Broadband Internet"
                    "category": str,            # e.g. "Utilities"
                    "estimated_amount": float,  # e.g. 899.00
                    "due_date": str,            # e.g. "2026-03-31"
                    "days_remaining": int       # e.g. 11
                },
                ...
            ]
    """
    return [
        {
            "merchant": "Broadband Internet",
            "category": "Utilities",
            "estimated_amount": 899.00,
            "due_date": "2026-03-31",
            "days_remaining": 11,
        },
        {
            "merchant": "Netflix",
            "category": "Subscriptions",
            "estimated_amount": 499.00,
            "due_date": "2026-04-04",
            "days_remaining": 15,
        },
        {
            "merchant": "Spotify",
            "category": "Subscriptions",
            "estimated_amount": 119.00,
            "due_date": "2026-04-11",
            "days_remaining": 22,
        },
    ]


def detect_anomalies(df: pd.DataFrame, month: str) -> List[Dict[str, Any]]:
    """Detect unusual spending patterns (spikes, potential duplicates, large new merchants).

    Args:
        df (pd.DataFrame): Standard transactions DataFrame.
        month (str): Target month in 'YYYY-MM' format.

    Returns:
        List[Dict[str, Any]]: List of flagged anomalies. Exact shape per item:
            [
                {
                    "date": str,                # e.g. "2026-03-15"
                    "merchant": str,            # e.g. "Apple Store"
                    "amount": float,            # e.g. 12900.00
                    "category": str,            # e.g. "Shopping"
                    "anomaly_type": str,        # e.g. "spike" | "duplicate" | "category_surge" | "new_merchant"
                    "severity": str,            # "high" | "medium" | "low"
                    "reason": str               # Plain-English explanation
                },
                ...
            ]
    """
    return [
        {
            "date": "2026-03-15",
            "merchant": "Apple Store",
            "amount": 12900.00,
            "category": "Shopping",
            "anomaly_type": "spike",
            "severity": "high",
            "reason": "Single transaction amount (12900.00) is 4.5x higher than the category median (2800.00).",
        },
        {
            "date": "2026-03-18",
            "merchant": "Cafe Mocha",
            "amount": 450.00,
            "category": "Dining",
            "anomaly_type": "duplicate",
            "severity": "medium",
            "reason": "Two identical charges of 450.00 to Cafe Mocha occurred within 24 hours.",
        },
    ]


def compare_months(df: pd.DataFrame, month_a: str, month_b: str) -> Dict[str, Any]:
    """Compare expenses and category spending between two months.

    Args:
        df (pd.DataFrame): Standard transactions DataFrame.
        month_a (str): Base month in 'YYYY-MM' format.
        month_b (str): Comparison month in 'YYYY-MM' format.

    Returns:
        Dict[str, Any]: Comparison metrics. Exact shape:
            {
                "month_a": str,                 # e.g. "2026-02"
                "month_b": str,                 # e.g. "2026-03"
                "total_expense_a": float,       # e.g. 28000.00
                "total_expense_b": float,       # e.g. 32450.00
                "expense_change_amount": float, # e.g. 4450.00 (b - a)
                "expense_change_pct": float,    # e.g. 15.89
                "category_breakdown": [         # Per-category comparison
                    {
                        "category": str,        # e.g. "Dining"
                        "amount_a": float,      # e.g. 2500.00
                        "amount_b": float,      # e.g. 4200.00
                        "diff_amount": float,   # e.g. 1700.00
                        "diff_pct": float       # e.g. 68.0
                    },
                    ...
                ]
            }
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
        List[Dict[str, Any]]: Budget utilization per category. Exact shape per item:
            [
                {
                    "category": str,             # e.g. "Dining"
                    "budget_limit": float,       # e.g. 3500.00
                    "actual_spent": float,       # e.g. 4200.00
                    "remaining": float,          # e.g. -700.00 (budget - actual)
                    "utilization_pct": float,    # e.g. 120.0
                    "status": str                # "over_budget" | "warning" | "on_track"
                },
                ...
            ]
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
        Dict[str, Any]: Committed budget summary. Exact shape:
            {
                "month": str,                          # e.g. "2026-03"
                "total_budget": float,                 # e.g. 35000.00
                "actual_spent_so_far": float,          # e.g. 26000.00
                "upcoming_committed_recurring": float, # e.g. 3500.00
                "total_committed": float,              # e.g. 29500.00 (spent + upcoming)
                "uncommitted_remaining": float,        # e.g. 5500.00 (budget - committed)
                "committed_pct": float                 # e.g. 84.29
            }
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
        goal (Dict[str, Any]): Goal spec containing name, target_amount, current_amount, deadline.
            Example: {"name": "Emergency Fund", "target_amount": 100000.0, "current_amount": 40000.0, "deadline": "2026-12-31"}

    Returns:
        Dict[str, Any]: Goal status and projection. Exact shape:
            {
                "goal_name": str,                      # e.g. "Emergency Fund"
                "target_amount": float,                # e.g. 100000.00
                "current_amount": float,               # e.g. 40000.00
                "remaining_amount": float,             # e.g. 60000.00
                "progress_pct": float,                 # e.g. 40.0
                "deadline": str,                       # e.g. "2026-12-31"
                "months_remaining": int,               # e.g. 9
                "required_monthly_savings": float,     # e.g. 6666.67
                "avg_actual_monthly_savings": float,   # e.g. 5000.00
                "status": str,                         # "on_track" | "behind" | "achieved"
                "projected_shortfall": float,          # e.g. 15000.00 (0.0 if on track)
                "suggested_actions": List[str]         # e.g. ["Reduce Dining by ₹1,666/month to meet target."]
            }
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
            "Reduce Dining by ₹1,666/month to meet target deadline without deficit."
        ],
    }
