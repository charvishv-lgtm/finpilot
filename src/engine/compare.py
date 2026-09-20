"""FinPilot Month Comparison Engine Module.

Compares expenses, category spending shifts, and merchant additions/drops
between any two months deterministically.
"""

from typing import Any, Dict, List, Optional
import pandas as pd


def compare_months(df: pd.DataFrame, month_a: str, month_b: str) -> Dict[str, Any]:
    """Compare spending, categories, and merchants between two months.

    Args:
        df (pd.DataFrame): Standard transactions DataFrame.
        month_a (str): Base month in 'YYYY-MM' format (e.g. '2026-02').
        month_b (str): Comparison month in 'YYYY-MM' format (e.g. '2026-03').

    Returns:
        Dict[str, Any]: Detailed comparison metrics:
            {
                "month_a": str,
                "month_b": str,
                "total_expense_a": float,
                "total_expense_b": float,
                "expense_change_amount": float,
                "expense_change_pct": float,
                "category_breakdown": List[Dict[str, Any]],
                "increased_categories": List[Dict[str, Any]],
                "decreased_categories": List[Dict[str, Any]],
                "new_merchants": List[str],
                "dropped_merchants": List[str]
            }
    """
    if df is None or df.empty:
        return {
            "month_a": month_a,
            "month_b": month_b,
            "total_expense_a": 0.0,
            "total_expense_b": 0.0,
            "expense_change_amount": 0.0,
            "expense_change_pct": 0.0,
            "category_breakdown": [],
            "increased_categories": [],
            "decreased_categories": [],
            "new_merchants": [],
            "dropped_merchants": [],
        }

    work_df = df.copy()
    if not pd.api.types.is_datetime64_any_dtype(work_df["date"]):
        work_df["date"] = pd.to_datetime(work_df["date"])

    # Debits only (excluding internal transfers)
    expense_mask = (work_df["type"].str.lower() == "debit") & (~work_df["category"].str.lower().isin(["income", "savings"]))
    debits_df = work_df[expense_mask].copy()

    df_a = debits_df[debits_df["date"].dt.strftime("%Y-%m") == month_a]
    df_b = debits_df[debits_df["date"].dt.strftime("%Y-%m") == month_b]

    total_a = float(df_a["amount"].sum()) if not df_a.empty else 0.0
    total_b = float(df_b["amount"].sum()) if not df_b.empty else 0.0

    change_amount = round(total_b - total_a, 2)
    change_pct = round(((total_b - total_a) / total_a * 100), 2) if total_a > 0 else 0.0

    # Per-category aggregation
    cat_a = df_a.groupby("category")["amount"].sum().to_dict() if not df_a.empty else {}
    cat_b = df_b.groupby("category")["amount"].sum().to_dict() if not df_b.empty else {}

    all_categories = sorted(list(set(cat_a.keys()) | set(cat_b.keys())))

    category_breakdown: List[Dict[str, Any]] = []
    for cat in all_categories:
        amt_a = float(cat_a.get(cat, 0.0))
        amt_b = float(cat_b.get(cat, 0.0))
        diff_amt = round(amt_b - amt_a, 2)
        diff_pct = round(((amt_b - amt_a) / amt_a * 100), 2) if amt_a > 0 else (100.0 if amt_b > 0 else 0.0)

        category_breakdown.append({
            "category": cat,
            "amount_a": round(amt_a, 2),
            "amount_b": round(amt_b, 2),
            "diff_amount": diff_amt,
            "change_abs": diff_amt,
            "diff_pct": diff_pct,
            "change_pct": diff_pct,
        })

    # Sort by largest increase first
    category_breakdown.sort(key=lambda x: x["diff_amount"], reverse=True)

    increased_categories = [c for c in category_breakdown if c["diff_amount"] > 0]
    decreased_categories = [c for c in category_breakdown if c["diff_amount"] < 0]
    decreased_categories.sort(key=lambda x: x["diff_amount"])  # Largest drop first

    # Merchants changes
    merchants_a = set(df_a["merchant"].str.upper().unique()) if not df_a.empty else set()
    merchants_b = set(df_b["merchant"].str.upper().unique()) if not df_b.empty else set()

    new_merchants = sorted(list(merchants_b - merchants_a))
    dropped_merchants = sorted(list(merchants_a - merchants_b))

    return {
        "month_a": month_a,
        "month_b": month_b,
        "total_expense_a": round(total_a, 2),
        "total_expense_b": round(total_b, 2),
        "expense_change_amount": change_amount,
        "expense_change_pct": change_pct,
        "category_breakdown": category_breakdown,
        "increased_categories": increased_categories,
        "decreased_categories": decreased_categories,
        "new_merchants": new_merchants,
        "dropped_merchants": dropped_merchants,
    }
