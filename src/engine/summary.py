"""FinPilot Monthly Summary Engine Module.

Computes deterministic monthly summaries, income, expenses, net savings,
savings rate, and category breakdowns.
All math is strictly executed in Python/pandas.
"""

from typing import Any, Dict, List
import pandas as pd


def get_monthly_summary(df: pd.DataFrame, month: str) -> Dict[str, Any]:
    """Calculate monthly income, expenses, net savings, and category breakdowns.

    Args:
        df (pd.DataFrame): Standard transactions DataFrame.
        month (str): Target month in 'YYYY-MM' format (e.g. '2026-03').

    Returns:
        Dict[str, Any]: Exact shape:
            {
                "month": str,
                "total_income": float,
                "total_expenses": float,
                "net_savings": float,
                "savings_rate_pct": float,
                "transaction_count": int,
                "top_categories": List[Dict[str, Any]]
            }
    """
    if df is None or df.empty:
        return {
            "month": month,
            "total_income": 0.0,
            "total_expenses": 0.0,
            "net_savings": 0.0,
            "savings_rate_pct": 0.0,
            "transaction_count": 0,
            "top_categories": [],
        }

    work_df = df.copy()
    if not pd.api.types.is_datetime64_any_dtype(work_df["date"]):
        work_df["date"] = pd.to_datetime(work_df["date"])

    # Filter for the target month
    m_mask = work_df["date"].dt.strftime("%Y-%m") == month
    month_df = work_df[m_mask]

    if month_df.empty:
        return {
            "month": month,
            "total_income": 0.0,
            "total_expenses": 0.0,
            "net_savings": 0.0,
            "savings_rate_pct": 0.0,
            "transaction_count": 0,
            "top_categories": [],
        }

    # Income: credits or categorized as Income
    income_mask = (month_df["type"].str.lower() == "credit") | (month_df["category"].str.lower() == "income")
    total_income = float(month_df[income_mask]["amount"].sum())

    # Expenses: debits excluding Income and Savings transfers
    expense_mask = (month_df["type"].str.lower() == "debit") & (~month_df["category"].str.lower().isin(["income", "savings"]))
    expense_df = month_df[expense_mask]
    total_expenses = float(expense_df["amount"].sum())

    net_savings = total_income - total_expenses
    savings_rate_pct = round((net_savings / total_income * 100), 2) if total_income > 0 else 0.0

    # Top categories breakdown
    top_categories = get_top_categories(df, month, n=10)

    return {
        "month": month,
        "total_income": round(total_income, 2),
        "total_expenses": round(total_expenses, 2),
        "net_savings": round(net_savings, 2),
        "savings_rate_pct": savings_rate_pct,
        "savings_rate": savings_rate_pct,
        "transaction_count": len(month_df),
        "top_categories": top_categories,
    }


def get_top_categories(df: pd.DataFrame, month: str, n: int = 5) -> List[Dict[str, Any]]:
    """Retrieve top N spending categories for a given month sorted by total amount descending.

    Args:
        df (pd.DataFrame): Standard transactions DataFrame.
        month (str): Target month in 'YYYY-MM' format.
        n (int, optional): Number of top categories to return. Defaults to 5.

    Returns:
        List[Dict[str, Any]]: List of category breakdowns:
            [
                {
                    "category": str,
                    "total_amount": float,
                    "percentage_of_total": float,
                    "percentage": float,
                    "transaction_count": int
                },
                ...
            ]
    """
    if df is None or df.empty:
        return []

    work_df = df.copy()
    if not pd.api.types.is_datetime64_any_dtype(work_df["date"]):
        work_df["date"] = pd.to_datetime(work_df["date"])

    # Filter for the target month and debits (excluding transfers)
    m_mask = work_df["date"].dt.strftime("%Y-%m") == month
    expense_mask = (work_df["type"].str.lower() == "debit") & (~work_df["category"].str.lower().isin(["income", "savings"]))
    month_expenses = work_df[m_mask & expense_mask]

    if month_expenses.empty:
        return []

    total_expense = float(month_expenses["amount"].sum())

    cat_groups = month_expenses.groupby("category").agg(
        total_amount=("amount", "sum"),
        transaction_count=("amount", "count"),
    ).reset_index()

    cat_groups = cat_groups.sort_values(by="total_amount", ascending=False)

    results: List[Dict[str, Any]] = []
    for _, row in cat_groups.head(n).iterrows():
        amt = float(row["total_amount"])
        pct = round((amt / total_expense * 100), 2) if total_expense > 0 else 0.0
        results.append({
            "category": str(row["category"]),
            "total_amount": round(amt, 2),
            "percentage_of_total": pct,
            "percentage": pct,
            "transaction_count": int(row["transaction_count"]),
        })

    return results
