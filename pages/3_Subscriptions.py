"""FinPilot Recurring Expenses & Subscriptions Page (Feature F5).

Tracks active recurring payments, subscriptions, periodic cadence,
price increase alerts, and forecasted upcoming cash obligations over the next 30 days.
"""

from typing import Any, Dict, List
import pandas as pd
import plotly.express as px
import streamlit as st

from src.auth import require_login
from src.engine.recurring import get_upcoming_obligations, list_subscriptions
from src.ui_helpers import (
    apply_chart_theme,
    empty_state,
    format_inr,
    get_transactions,
)

# 1. Login Protection
require_login()

st.set_page_config(page_title="FinPilot - Subscriptions & Recurring Bills", page_icon="🔁", layout="wide")

df = get_transactions()
if df.empty:
    empty_state()
    st.stop()

st.title("🔁 Subscriptions & Recurring Obligations")
st.markdown(
    "Automatically detected recurring services, periodic bills, price increase alerts, "
    "and forecasted upcoming cash outflows."
)

st.divider()


def normalize_to_monthly(amount: float, cadence: str) -> float:
    """Convert amount to monthly equivalent based on frequency."""
    cad = str(cadence).lower()
    if cad == "weekly":
        return amount * (52.0 / 12.0)
    elif cad == "bi-weekly":
        return amount * (26.0 / 12.0)
    elif cad == "yearly":
        return amount / 12.0
    return amount  # monthly or default


# 2. Extract Subscriptions & Obligations (guarding for list or dict returns)
raw_subs = list_subscriptions(df)
subs: List[Dict[str, Any]] = raw_subs if isinstance(raw_subs, list) else []

raw_upcoming = get_upcoming_obligations(df, days=30)
if isinstance(raw_upcoming, list):
    upcoming_list = raw_upcoming
elif isinstance(raw_upcoming, dict):
    upcoming_list = raw_upcoming.get("upcoming_obligations", [])
else:
    upcoming_list = []

# Separate pure subscriptions from other recurring bills
pure_subs = [s for s in subs if str(s.get("category", "")).lower() == "subscriptions"]
other_recurring = [s for s in subs if str(s.get("category", "")).lower() != "subscriptions"]

# Compute KPI Metrics
pure_subs_monthly = sum(
    normalize_to_monthly(float(s.get("amount", s.get("estimated_amount", 0.0))), str(s.get("cadence", "monthly")))
    for s in pure_subs
)

all_recurring_monthly = sum(
    normalize_to_monthly(float(s.get("amount", s.get("estimated_amount", 0.0))), str(s.get("cadence", "monthly")))
    for s in subs
)

price_increased_subs = [
    s for s in subs
    if float(s.get("price_change_pct", 0.0)) >= 10.0 or s.get("price_changed") is True
]

upcoming_total = sum(float(item.get("estimated_amount", item.get("amount", 0.0))) for item in upcoming_list)

# 3. KPI Cards
kpi1, kpi2, kpi3, kpi4, kpi5 = st.columns(5)

with kpi1:
    st.metric(
        "Monthly Subscriptions",
        format_inr(pure_subs_monthly),
        help="Normalized monthly cost of pure subscription services (Netflix, Spotify, etc.).",
    )

with kpi2:
    st.metric(
        "Total All Recurring",
        format_inr(all_recurring_monthly),
        help="Normalized monthly cost of all recurring obligations (Rent, Utilities, Health, Subscriptions).",
    )

with kpi3:
    st.metric(
        "Active Recurring",
        len(subs),
        help="Total repeating merchants detected with regular intervals.",
    )

with kpi4:
    delta_text = f"{len(price_increased_subs)} flagged" if price_increased_subs else "None"
    st.metric(
        "Price Hikes (≥10%)",
        len(price_increased_subs),
        delta=delta_text if price_increased_subs else None,
        delta_color="inverse" if price_increased_subs else "off",
        help="Subscriptions with a price increase of 10% or more.",
    )

with kpi5:
    st.metric(
        "Upcoming (30 Days)",
        format_inr(upcoming_total),
        help="Total cash required for upcoming recurring bills in the next 30 days.",
    )

st.divider()

# 4. Price Increase Alerts Banner
if price_increased_subs:
    st.subheader("⚠️ Price Increase Alerts")
    for p in price_increased_subs:
        old_p = p.get("previous_amount", 0.0)
        new_p = p.get("current_amount", p.get("amount", p.get("estimated_amount", 0.0)))
        pct = p.get("price_change_pct", 0.0)
        st.warning(
            f"**{p.get('merchant')}** ({p.get('category')}): Increased from "
            f"**{format_inr(old_p)}** to **{format_inr(new_p)}** "
            f"(**:red[+{pct:.1f}%]**)"
        )
    st.markdown("---")

# 5. Tables: Subscriptions & Other Recurring Obligations
tab_subs, tab_bills = st.tabs(["🎬 Digital & Streaming Subscriptions", "🏠 Fixed Bills & Other Recurring (Rent, Utilities, Health)"])


def create_display_table(items: List[Dict[str, Any]]) -> pd.DataFrame:
    rows = []
    for s in items:
        amt = float(s.get("amount", s.get("estimated_amount", 0.0)))
        cad = str(s.get("cadence", s.get("frequency", "monthly"))).title()
        m_equiv = normalize_to_monthly(amt, cad)
        pct = float(s.get("price_change_pct", 0.0))
        
        price_badge = f"🔺 +{pct:.1f}%" if pct >= 10.0 else ("🔻 " + f"{pct:.1f}%" if pct <= -10.0 else "Normal")
        
        rows.append({
            "Merchant": str(s.get("merchant", "")),
            "Category": str(s.get("category", "")),
            "Billing Amount": format_inr(amt),
            "Cadence": cad,
            "Monthly Equivalent": format_inr(m_equiv),
            "Next Due Date": str(s.get("next_due_date", "N/A")),
            "Price Trend": price_badge,
            "History (Cycles)": int(s.get("occurrence_count", 0)),
        })
    return pd.DataFrame(rows)


with tab_subs:
    st.subheader("🎬 Active Digital Subscriptions")
    if pure_subs:
        df_pure = create_display_table(pure_subs)
        st.dataframe(df_pure, use_container_width=True)
    else:
        st.info("No software or streaming subscriptions detected.")

with tab_bills:
    st.subheader("🏠 Rent, Utilities & Other Recurring Bills")
    if other_recurring:
        df_other = create_display_table(other_recurring)
        st.dataframe(df_other, use_container_width=True)
    else:
        st.info("No other recurring expenses detected.")

st.divider()

# 6. Upcoming Obligations Forecast (Next 30 Days)
st.subheader("📅 Forecasted Cash Obligations (Next 30 Days)")

if upcoming_list:
    ob_df = pd.DataFrame(upcoming_list)
    # Ensure amount column is named and numeric
    if "amount" not in ob_df.columns and "estimated_amount" in ob_df.columns:
        ob_df["amount"] = ob_df["estimated_amount"]
    ob_df["amount"] = ob_df["amount"].astype(float)
    
    col_chart, col_table = st.columns([1, 1], gap="medium")
    
    with col_chart:
        fig_bar = px.bar(
            ob_df.sort_values(by="due_date"),
            x="due_date",
            y="amount",
            color="category",
            hover_name="merchant",
            title="Projected Outflows Timeline",
            labels={"due_date": "Due Date", "amount": "Amount (INR)", "category": "Category"},
            color_discrete_sequence=px.colors.qualitative.Safe,
        )
        apply_chart_theme(fig_bar)
        fig_bar.update_layout(height=350)
        st.plotly_chart(fig_bar, use_container_width=True)

    with col_table:
        table_ob = ob_df.copy()
        table_ob["Formatted Amount"] = table_ob["amount"].apply(lambda x: format_inr(x))
        table_ob = table_ob.rename(columns={
            "due_date": "Due Date",
            "merchant": "Merchant",
            "Formatted Amount": "Projected Amount",
            "category": "Category",
            "days_remaining": "Days Away",
        })
        cols_to_show = [c for c in ["Due Date", "Merchant", "Projected Amount", "Category", "Days Away"] if c in table_ob.columns]
        st.dataframe(table_ob[cols_to_show], use_container_width=True)
else:
    st.success("✅ No recurring obligations due in the next 30 days.")
