"""FinPilot Monthly Financial Report Page (Feature F12).

Generates and renders comprehensive executive financial reviews with
grounded key observations, concrete action items, and Markdown export.
"""

import streamlit as st

from src.auth import require_login
from src.db import load_budgets, load_goals
from src.report import generate_monthly_report, render_markdown
from src.ui_helpers import (
    empty_state,
    format_inr,
    get_transactions,
    month_selector,
)

# 1. Login Protection
require_login()

st.set_page_config(page_title="FinPilot - Monthly Report", page_icon="📄", layout="wide")

df = get_transactions()
if df.empty:
    empty_state()
    st.stop()

selected_month = month_selector(df)

st.title(f"📄 Monthly Financial Report — {selected_month}")
st.markdown("Automated, data-grounded monthly review with actionable next steps.")

st.divider()

# Cache report per month
report_cache_key = f"report_{selected_month}"
if report_cache_key not in st.session_state:
    st.session_state[report_cache_key] = None

col_btn, col_down = st.columns([1, 2])

with col_btn:
    generate_btn = st.button("📊 Generate / Refresh Report", type="primary", use_container_width=True)

if generate_btn or st.session_state[report_cache_key] is None:
    with st.spinner("Compiling monthly facts, observations, and concrete action items..."):
        budgets = load_budgets()
        goals = load_goals()
        report_data = generate_monthly_report(df, budgets=budgets, goals=goals, month=selected_month)
        st.session_state[report_cache_key] = report_data

report = st.session_state[report_cache_key]

if report:
    # 2. Markdown Download Button
    md_content = render_markdown(report)
    with col_down:
        st.download_button(
            label="📥 Download Report as Markdown (.md)",
            data=md_content,
            file_name=f"FinPilot_Report_{selected_month}.md",
            mime="text/markdown",
            use_container_width=True,
        )

    st.markdown("---")

    # 3. Render Formatted Report
    st.subheader("📌 Executive Overview")
    st.info(report.get("overview", "No overview available."))

    # Key Metrics Cards
    facts = report.get("facts", {})
    summary = facts.get("monthly_summary", {})
    
    m1, m2, m3, m4 = st.columns(4)
    with m1:
        st.metric("Total Income", format_inr(summary.get("total_income", 0.0)))
    with m2:
        st.metric("Total Expenses", format_inr(summary.get("total_expenses", 0.0)))
    with m3:
        savings = summary.get("net_savings", 0.0)
        st.metric("Net Savings", format_inr(savings), delta=format_inr(savings), delta_color="normal" if savings >= 0 else "inverse")
    with m4:
        st.metric("Savings Rate", f"{summary.get('savings_rate_pct', summary.get('savings_rate', 0.0)):.1f}%")

    st.markdown("---")

    # 4. Key Observations
    st.subheader("🔍 Key Observations")
    key_obs = report.get("key_observations", [])
    if key_obs:
        for obs in key_obs:
            st.markdown(f"- {obs}")
    else:
        st.caption("No specific observations found.")

    st.markdown("---")

    # 5. Concrete Action Items
    st.subheader("🎯 Concrete Action Items")
    action_items = report.get("action_items", [])
    if action_items:
        for idx, item in enumerate(action_items, start=1):
            st.checkbox(f"{item}", key=f"action_{selected_month}_{idx}")
    else:
        st.caption("No action items required for this period.")

    st.markdown("---")

    # 6. Top Spending Categories
    top_cats = facts.get("top_categories", [])
    if top_cats:
        st.subheader("🏷️ Top Spending Categories")
        st.table([
            {
                "Category": c.get("category"),
                "Amount": format_inr(c.get("total_amount", 0.0)),
                "Share of Total": f"{c.get('percentage', c.get('percentage_of_total', 0.0)):.1f}%",
                "Transactions": c.get("transaction_count", 0),
            }
            for c in top_cats
        ])
