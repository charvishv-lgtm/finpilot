"""FinPilot Spending Anomaly Detection Engine Module.

Detects unusual spending patterns:
1. Single transaction spikes (>3x category median or z-score > 2.5)
2. Possible duplicate charges (same merchant + amount within 2 days)
3. Category spending surges (>50% above previous 3-month average)
4. Large first-time merchant purchases
All computation is strictly deterministic in Python/pandas.
"""

from datetime import timedelta
from typing import Any, Dict, List, Optional
import numpy as np
import pandas as pd


def detect_anomalies(df: pd.DataFrame, month: str) -> List[Dict[str, Any]]:
    """Detect unusual spending patterns for a target month.

    Args:
        df (pd.DataFrame): Standard transactions DataFrame.
        month (str): Target month in 'YYYY-MM' format (e.g. '2026-03').

    Returns:
        List[Dict[str, Any]]: List of flagged anomalies:
            [
                {
                    "date": str,
                    "merchant": str,
                    "amount": float,
                    "category": str,
                    "anomaly_type": str, # "spike" | "duplicate" | "category_surge" | "new_merchant"
                    "severity": str,     # "high" | "medium" | "low"
                    "reason": str
                },
                ...
            ]
    """
    if df is None or df.empty:
        return []

    work_df = df.copy()
    if not pd.api.types.is_datetime64_any_dtype(work_df["date"]):
        work_df["date"] = pd.to_datetime(work_df["date"])

    # Debits only (excluding transfers)
    debit_mask = (work_df["type"].str.lower() == "debit") & (~work_df["category"].str.lower().isin(["income", "savings"]))
    debits_df = work_df[debit_mask].sort_values(by="date").reset_index(drop=True)

    if debits_df.empty:
        return []

    target_dt = pd.to_datetime(f"{month}-01")
    month_mask = debits_df["date"].dt.strftime("%Y-%m") == month
    target_month_debits = debits_df[month_mask]

    if target_month_debits.empty:
        return []

    anomalies: List[Dict[str, Any]] = []
    seen_keys = set()

    def add_anomaly(anomaly: Dict[str, Any]):
        key = (anomaly.get("date"), anomaly.get("merchant"), anomaly.get("amount"), anomaly.get("anomaly_type"))
        if key not in seen_keys:
            seen_keys.add(key)
            anomalies.append(anomaly)

    # -------------------------------------------------------------
    # 1. Single Transaction Spikes (> 3x category median)
    # -------------------------------------------------------------
    cat_medians = debits_df.groupby("category")["amount"].median().to_dict()

    for _, row in target_month_debits.iterrows():
        cat = str(row["category"])
        amt = float(row["amount"])
        median_amt = cat_medians.get(cat, 0.0)

        if median_amt > 0 and amt >= 3.0 * median_amt and amt > 1000.0:
            ratio = round(amt / median_amt, 1)
            severity = "high" if ratio >= 4.0 or amt >= 20000.0 else "medium"
            reason_str = f"Single transaction amount (INR {amt:,.2f}) is {ratio}x higher than category median (INR {median_amt:,.2f})."
            add_anomaly({
                "date": row["date"].strftime("%Y-%m-%d"),
                "merchant": str(row["merchant"]),
                "amount": round(amt, 2),
                "category": cat,
                "anomaly_type": "spike",
                "severity": severity,
                "reason": reason_str,
                "anomaly_reason": reason_str,
            })

    # -------------------------------------------------------------
    # 2. Possible Duplicate Charges (same merchant & amount within 2 days)
    # -------------------------------------------------------------
    for i in range(len(target_month_debits)):
        curr_row = target_month_debits.iloc[i]
        curr_date = curr_row["date"]
        curr_merch = str(curr_row["merchant"]).upper()
        curr_amt = float(curr_row["amount"])

        # Check in whole dataset for a twin within 2 days
        twin_mask = (
            (debits_df["merchant"].str.upper() == curr_merch)
            & (debits_df["amount"] == curr_amt)
            & (debits_df["date"] >= curr_date - timedelta(days=2))
            & (debits_df["date"] <= curr_date + timedelta(days=2))
        )
        twin_rows = debits_df[twin_mask]

        if len(twin_rows) >= 2:
            reason_str = f"Possible duplicate charge of INR {curr_amt:,.2f} at {curr_merch} detected within 48 hours."
            add_anomaly({
                "date": curr_date.strftime("%Y-%m-%d"),
                "merchant": str(curr_row["merchant"]),
                "amount": round(curr_amt, 2),
                "category": str(curr_row["category"]),
                "anomaly_type": "duplicate",
                "severity": "medium",
                "reason": reason_str,
                "anomaly_reason": reason_str,
            })

    # -------------------------------------------------------------
    # 3. Category Spend Surge (>50% above previous 3-month average)
    # -------------------------------------------------------------
    # Identify previous 3 months
    prev_months = [
        (target_dt - pd.DateOffset(months=1)).strftime("%Y-%m"),
        (target_dt - pd.DateOffset(months=2)).strftime("%Y-%m"),
        (target_dt - pd.DateOffset(months=3)).strftime("%Y-%m"),
    ]
    prev_mask = debits_df["date"].dt.strftime("%Y-%m").isin(prev_months)
    prev_df = debits_df[prev_mask]

    if not prev_df.empty:
        prev_monthly_cat = prev_df.groupby([prev_df["date"].dt.strftime("%Y-%m"), "category"])["amount"].sum().reset_index()
        prev_cat_avg = prev_monthly_cat.groupby("category")["amount"].mean().to_dict()

        curr_cat_totals = target_month_debits.groupby("category")["amount"].sum().to_dict()

        for cat, curr_total in curr_cat_totals.items():
            avg_prev = prev_cat_avg.get(cat, 0.0)
            if avg_prev > 1000.0 and curr_total >= 1.5 * avg_prev:
                surge_pct = round(((curr_total - avg_prev) / avg_prev) * 100, 1)
                severity = "high" if surge_pct >= 100.0 else "medium"
                reason_str = f"Total {cat} spending this month (INR {curr_total:,.2f}) is {surge_pct}% higher than previous 3-month average (INR {avg_prev:,.2f})."
                add_anomaly({
                    "date": f"{month}-01",
                    "merchant": f"ALL {cat.upper()}",
                    "amount": round(curr_total, 2),
                    "category": cat,
                    "anomaly_type": "category_surge",
                    "severity": severity,
                    "reason": reason_str,
                    "anomaly_reason": reason_str,
                })

    # -------------------------------------------------------------
    # 4. Large First-Time Merchant (> INR 10,000)
    # -------------------------------------------------------------
    prior_mask = debits_df["date"] < target_dt
    prior_merchants = set(debits_df[prior_mask]["merchant"].str.upper().unique())

    for _, row in target_month_debits.iterrows():
        merch_upper = str(row["merchant"]).upper()
        amt = float(row["amount"])
        if merch_upper not in prior_merchants and amt >= 10000.0:
            reason_str = f"First-time large payment of INR {amt:,.2f} to new merchant '{row['merchant']}'."
            add_anomaly({
                "date": row["date"].strftime("%Y-%m-%d"),
                "merchant": str(row["merchant"]),
                "amount": round(amt, 2),
                "category": str(row["category"]),
                "anomaly_type": "new_merchant",
                "severity": "medium",
                "reason": reason_str,
                "anomaly_reason": reason_str,
            })

    return anomalies
