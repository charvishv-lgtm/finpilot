"""FinPilot Recurring & Subscription Engine Module.

Detects recurring payments, subscriptions, price changes, and projects
upcoming financial obligations.
All logic is strictly deterministic in Python/pandas.
"""

from datetime import date, datetime, timedelta
from typing import Any, Dict, List, Optional, Union
import numpy as np
import pandas as pd


def _classify_cadence(median_days: float) -> Optional[tuple[str, int]]:
    """Determine frequency cadence and standardized interval from median day difference.

    Returns:
        (cadence_name, interval_days) or None if not periodic.
    """
    if 5 <= median_days <= 9:
        return "weekly", 7
    if 11 <= median_days <= 17:
        return "bi-weekly", 14
    if 25 <= median_days <= 36:
        return "monthly", 30
    if 350 <= median_days <= 380:
        return "yearly", 365
    return None


def list_subscriptions(df: pd.DataFrame) -> List[Dict[str, Any]]:
    """Identify recurring subscriptions and periodic obligations from transaction history.

    Rules:
    - Group by clean merchant name (debit transactions only).
    - Require 2 or more occurrences.
    - Compute median interval between consecutive dates matching 7, 14, 30, or 365 days.
    - Discretionary variable categories (Groceries, Dining, Shopping, Transport) are ignored
      unless amounts are strictly fixed within +/-10%.
    - Known recurring categories (Subscriptions, Utilities, Rent, Health, Income) are tracked
      including price changes above 10%.

    Args:
        df (pd.DataFrame): Standard transactions DataFrame.

    Returns:
        List[Dict[str, Any]]: List of detected recurring subscriptions and bills.
    """
    if df is None or df.empty:
        return []

    work_df = df.copy()
    if not pd.api.types.is_datetime64_any_dtype(work_df["date"]):
        work_df["date"] = pd.to_datetime(work_df["date"])

    # Filter to debits only
    debit_df = work_df[work_df["type"].str.lower() == "debit"].copy()
    if debit_df.empty:
        return []

    subscriptions: List[Dict[str, Any]] = []

    # Categories that are intrinsically recurring even if price changes occur
    inherent_recurring_categories = {"subscriptions", "utilities", "rent", "health", "income"}

    for merchant, group in debit_df.groupby("merchant"):
        # Require at least 2 occurrences
        if len(group) < 2:
            continue

        sorted_group = group.sort_values(by="date").reset_index(drop=True)
        dates = sorted_group["date"]
        amounts = sorted_group["amount"]

        # Compute interval between consecutive transactions in days
        diffs = dates.diff().dt.total_seconds() / 86400.0
        intervals = diffs.dropna()
        if intervals.empty:
            continue

        median_interval = float(intervals.median())
        cadence_info = _classify_cadence(median_interval)
        if not cadence_info:
            continue

        cadence, interval_days = cadence_info

        # Majority category for this merchant
        cat_mode = sorted_group["category"].mode()
        category = str(cat_mode.iloc[0]) if not cat_mode.empty else "Subscriptions"
        cat_lower = category.lower()

        # Amounts analysis
        latest_amount = float(amounts.iloc[-1])
        first_amount = float(amounts.iloc[0])
        mean_amount = float(amounts.mean())
        std_amount = float(amounts.std()) if len(amounts) > 1 else 0.0

        # Discretionary/variable categories must have fixed/stable amounts (CV <= 0.10)
        if cat_lower not in inherent_recurring_categories:
            cv = (std_amount / mean_amount) if mean_amount > 0 else 0.0
            if cv > 0.10:
                continue

        # Check for price changes
        price_change_pct = round(((latest_amount - first_amount) / first_amount) * 100, 2) if first_amount > 0 else 0.0
        price_changed = abs(price_change_pct) >= 10.0

        last_date = dates.iloc[-1]
        next_due = last_date + timedelta(days=interval_days)

        subscriptions.append({
            "merchant": str(merchant),
            "category": category,
            "amount": round(latest_amount, 2),
            "estimated_amount": round(latest_amount, 2),
            "previous_amount": round(first_amount, 2),
            "current_amount": round(latest_amount, 2),
            "cadence": cadence,
            "frequency": cadence,
            "interval_days": interval_days,
            "last_payment_date": last_date.strftime("%Y-%m-%d"),
            "next_due_date": next_due.strftime("%Y-%m-%d"),
            "occurrence_count": len(sorted_group),
            "price_change_pct": price_change_pct,
            "price_changed": price_changed,
        })

    # Sort by next due date
    subscriptions.sort(key=lambda x: x["next_due_date"])
    return subscriptions


def get_upcoming_obligations(
    df: pd.DataFrame,
    days: int = 30,
    reference_date: Optional[Union[str, date, datetime]] = None,
) -> List[Dict[str, Any]]:
    """Project recurring financial obligations due in the next N days.

    Args:
        df (pd.DataFrame): Standard transactions DataFrame.
        days (int, optional): Lookahead window in days. Defaults to 30.
        reference_date (Optional): Starting date for projection. Defaults to max date in df.

    Returns:
        List[Dict[str, Any]]: List of projected upcoming obligations with days_remaining.
    """
    if df is None or df.empty:
        return []

    work_df = df.copy()
    if not pd.api.types.is_datetime64_any_dtype(work_df["date"]):
        work_df["date"] = pd.to_datetime(work_df["date"])

    if reference_date is None:
        ref_dt = work_df["date"].max()
    elif isinstance(reference_date, str):
        ref_dt = pd.to_datetime(reference_date)
    elif isinstance(reference_date, (date, datetime)):
        ref_dt = pd.to_datetime(reference_date)
    else:
        ref_dt = pd.Timestamp.now()

    subs = list_subscriptions(df)
    upcoming: List[Dict[str, Any]] = []

    cutoff_date = ref_dt + timedelta(days=days)

    for sub in subs:
        next_due_dt = pd.to_datetime(sub["next_due_date"])
        
        # If due date is already passed compared to reference, roll forward by interval
        while next_due_dt < ref_dt:
            next_due_dt += timedelta(days=sub["interval_days"])

        if ref_dt <= next_due_dt <= cutoff_date:
            days_rem = int((next_due_dt - ref_dt).days)
            amt = sub.get("estimated_amount", sub.get("amount", 0.0))
            upcoming.append({
                "merchant": sub["merchant"],
                "category": sub["category"],
                "amount": amt,
                "estimated_amount": amt,
                "cadence": sub.get("cadence", "monthly"),
                "due_date": next_due_dt.strftime("%Y-%m-%d"),
                "days_remaining": days_rem,
            })

    upcoming.sort(key=lambda x: x["days_remaining"])
    return upcoming
