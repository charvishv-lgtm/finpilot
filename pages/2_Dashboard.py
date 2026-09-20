"""FinPilot Main Dashboard Page (Features F3, F4, F6, F10).

Provides financial overview KPIs, category donut charts, income vs expenses trends,
anomaly detection alerts, and cached AI insights.
"""

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from src.auth import require_login
from src.db import load_budgets, load_goals
from src.engine.anomalies import detect_anomalies
from src.engine.summary import get_monthly_summary, get_top_categories
from src.insights import build_facts, generate_insights
from src.ui_helpers import (
    apply_chart_theme,
    empty_state,
    format_inr,
    get_months,
    get_transactions,
    month_selector,
)

# 1. Login Protection
require_login()

st.set_page_config(page_title="FinPilot - Financial Dashboard", page_icon="📊", layout="wide")

df = get_transactions()
if df.empty:
    empty_state()
    st.stop()

# 2. Month Selector
selected_month = month_selector(df)

st.title(f"📊 Financial Dashboard — {selected_month}")
st.markdown("Real-time deterministic summary of your cash flow, top spending drivers, anomalies, and analytical insights.")

# 3. Monthly Summary KPIs
summary = get_monthly_summary(df, month=selected_month)
income = summary.get("total_income", 0.0)
expenses = summary.get("total_expenses", 0.0)
net_savings = summary.get("net_savings", 0.0)
savings_rate = summary.get("savings_rate_pct", summary.get("savings_rate", 0.0))

kpi1, kpi2, kpi3, kpi4 = st.columns(4)

with kpi1:
    st.metric(
        label="💰 Total Income",
        value=format_inr(income),
        help="All salary, dividends, transfers, and incoming deposits.",
    )

with kpi2:
    st.metric(
        label="💸 Total Expenses",
        value=format_inr(expenses),
        help="All debit transactions excluding internal transfers.",
    )

with kpi3:
    delta_color = "normal" if net_savings >= 0 else "inverse"
    st.metric(
        label="📈 Net Savings",
        value=format_inr(net_savings),
        delta=f"{format_inr(net_savings)} net cashflow",
        delta_color=delta_color,
    )

with kpi4:
    st.metric(
        label="🎯 Savings Rate",
        value=f"{savings_rate:.1f}%",
        help="Percentage of total monthly income retained as net savings.",
    )

st.divider()

# 4. Visualizations: Category Donut & Multi-Month Trend
chart_col1, chart_col2 = st.columns([1, 1], gap="medium")

with chart_col1:
    st.subheader("🍩 Spending by Category")
    top_cats = get_top_categories(df, month=selected_month, n=10)
    if top_cats:
        cat_df = pd.DataFrame(top_cats)
        fig_donut = px.pie(
            cat_df,
            names="category",
            values="total_amount",
            hole=0.45,
            color_discrete_sequence=px.colors.qualitative.Prism,
        )
        fig_donut.update_traces(
            textposition="inside",
            textinfo="percent+label",
            hovertemplate="<b>%{label}</b><br>Amount: INR %{value:,.2f}<br>Share: %{percent}<extra></extra>",
        )
        apply_chart_theme(fig_donut)
        fig_donut.update_layout(showlegend=False, height=350)
        st.plotly_chart(fig_donut, use_container_width=True)
    else:
        st.info("No expense transactions recorded for this month.")

with chart_col2:
    st.subheader("📊 Income vs. Expenses Trend")
    all_months = sorted(get_months(df))
    trend_records = []
    for m in all_months:
        m_sum = get_monthly_summary(df, month=m)
        trend_records.append({
            "Month": m,
            "Income": m_sum.get("total_income", 0.0),
            "Expenses": m_sum.get("total_expenses", 0.0),
            "Savings": m_sum.get("net_savings", 0.0),
        })

    trend_df = pd.DataFrame(trend_records)
    if not trend_df.empty:
        fig_trend = go.Figure()
        fig_trend.add_trace(go.Bar(
            x=trend_df["Month"],
            y=trend_df["Income"],
            name="Income",
            marker_color="#10B981",
        ))
        fig_trend.add_trace(go.Bar(
            x=trend_df["Month"],
            y=trend_df["Expenses"],
            name="Expenses",
            marker_color="#EF4444",
        ))
        fig_trend.add_trace(go.Scatter(
            x=trend_df["Month"],
            y=trend_df["Savings"],
            name="Net Savings",
            mode="lines+markers",
            line=dict(color="#3B82F6", width=3),
            marker=dict(size=8),
        ))
        apply_chart_theme(fig_trend)
        fig_trend.update_layout(
            barmode="group",
            height=350,
            legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
            yaxis=dict(title="Amount (INR)"),
        )
        st.plotly_chart(fig_trend, use_container_width=True)

st.divider()

# 5. Top Categories Table
st.subheader("🏆 Top Spending Drivers")
if top_cats:
    top_table_df = pd.DataFrame(top_cats)
    top_table_df["total_amount"] = top_table_df["total_amount"].apply(lambda x: format_inr(x))
    pct_col = "percentage" if "percentage" in top_table_df.columns else "percentage_of_total"
    top_table_df["percentage"] = top_table_df[pct_col].apply(lambda x: f"{x:.1f}%")
    top_table_df = top_table_df.rename(columns={
        "category": "Category",
        "total_amount": "Total Spend",
        "percentage": "Share of Total Spend",
        "transaction_count": "Transactions",
    })
    st.dataframe(
        top_table_df[["Category", "Total Spend", "Share of Total Spend", "Transactions"]],
        use_container_width=True,
    )

st.divider()

# 6. Unusual Spending & Anomalies (Feature F6)
st.subheader("🚨 Unusual Spending & Anomalies")
anomalies = detect_anomalies(df, month=selected_month)
if anomalies:
    st.caption(f"Identified {len(anomalies)} transactions deviating significantly from your baseline habits.")
    cols = st.columns(min(len(anomalies), 3))
    for idx, anom in enumerate(anomalies):
        col = cols[idx % 3]
        sev = anom.get("severity", "medium").lower()
        badge_color = "red" if sev == "high" else "orange"
        with col:
            st.container(border=True).markdown(
                f"**:{badge_color}[{sev.upper()} SEVERITY]**<br>"
                f"**{anom.get('merchant', 'Unknown')}** • {format_inr(anom.get('amount', 0.0))}<br>"
                f"<small>Date: {anom.get('date')} | Category: {anom.get('category')}</small><br>"
                f"💡 *{anom.get('anomaly_reason', 'Spike')}*",
                unsafe_allow_html=True,
            )
else:
    st.success("✅ No unusual spending spikes or duplicate charges detected for this month.")

st.divider()

# 7. AI Insights (Feature F10)
st.subheader("💡 Analytical AI Insights")
st.markdown("Ground-truth data insights generated from deterministic metrics with strict factual grounding.")

cache_key = f"insights_{selected_month}"
if cache_key not in st.session_state:
    st.session_state[cache_key] = None

col_btn, col_status = st.columns([1, 4])
with col_btn:
    generate_btn = st.button("✨ Generate / Refresh Insights", type="primary")

if generate_btn or st.session_state[cache_key] is None:
    with st.spinner("Analyzing cashflow, budget variances, and subscription patterns..."):
        budgets = load_budgets()
        goals = load_goals()
        facts = build_facts(df, budgets=budgets, goals=goals, month=selected_month)
        insights = generate_insights(facts)
        st.session_state[cache_key] = insights

current_insights = st.session_state[cache_key]
if current_insights:
    for item in current_insights:
        sev = item.get("severity", "info").lower()
        if sev == "alert":
            st.error(f"**{item.get('title')}**\n\n{item.get('detail')}")
        elif sev == "warning":
            st.warning(f"**{item.get('title')}**\n\n{item.get('detail')}")
        elif sev == "success":
            st.success(f"**{item.get('title')}**\n\n{item.get('detail')}")
        else:
            st.info(f"**{item.get('title')}**\n\n{item.get('detail')}")
