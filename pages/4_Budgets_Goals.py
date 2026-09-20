"""FinPilot Budgets & Goals Management Page (Features F7, F8, F9).

Provides category budget tracking with committed expense forecasting,
and financial goals planning with deterministic shortfall cutback suggestions.
"""

from datetime import date
import pandas as pd
import streamlit as st

from src.auth import require_login
from src.db import (
    delete_goal,
    load_budgets,
    load_goals,
    save_budget,
    save_goal,
)
from src.engine.budgets import check_budget, get_committed_budget
from src.engine.goals import goal_progress
from src.schema import CATEGORIES
from src.ui_helpers import (
    clear_data_cache,
    empty_state,
    format_inr,
    get_transactions,
    month_selector,
)

# 1. Login Protection
require_login()

st.set_page_config(page_title="FinPilot - Budgets & Goals", page_icon="🎯", layout="wide")

df = get_transactions()
if df.empty:
    empty_state()
    st.stop()

selected_month = month_selector(df)

st.title("🎯 Budgets & Financial Goals")
st.markdown("Set category spending thresholds, monitor committed outflows, and track progress toward your financial targets.")

tab_budgets, tab_goals = st.tabs(["📊 Category Budgets & Committed Spend", "🏆 Savings & Target Goals"])

# ----------------------------------------------------------------------
# TAB 1: Budgets & Committed Expenses (Features F7, F8)
# ----------------------------------------------------------------------
with tab_budgets:
    st.subheader(f"📌 Budget Tracking for {selected_month}")
    
    current_budgets = load_budgets()
    
    # 1. Committed Budget Summary Card
    committed_info = get_committed_budget(df, current_budgets, month=selected_month)
    
    b_col1, b_col2, b_col3, b_col4 = st.columns(4)
    with b_col1:
        st.metric("Total Budget Limit", format_inr(committed_info.get("total_budget", 0.0)))
    with b_col2:
        st.metric("Actual Spent So Far", format_inr(committed_info.get("actual_spent_so_far", 0.0)))
    with b_col3:
        st.metric("Upcoming Recurring This Month", format_inr(committed_info.get("upcoming_committed_recurring", 0.0)))
    with b_col4:
        comm_pct = committed_info.get("committed_pct", 0.0)
        delta_color = "normal" if comm_pct <= 100 else "inverse"
        st.metric(
            "Total Committed",
            format_inr(committed_info.get("total_committed", 0.0)),
            delta=f"{comm_pct:.1f}% of budget",
            delta_color=delta_color,
        )

    st.markdown("---")

    # 2. Category Progress Bars & Status
    st.markdown("#### 🏷️ Category Budget Status")
    budget_checks = check_budget(df, current_budgets, month=selected_month)

    if budget_checks:
        for item in budget_checks:
            cat = item.get("category")
            limit = item.get("limit", 0.0)
            spent = item.get("spent", 0.0)
            remaining = item.get("remaining", 0.0)
            pct = item.get("pct_used", item.get("utilization_pct", 0.0))
            status = item.get("status")

            col_info, col_bar = st.columns([1, 2])
            with col_info:
                st.markdown(f"**{cat}**")
                st.caption(f"Spent: {format_inr(spent)} / Limit: {format_inr(limit)}")
            
            with col_bar:
                # Clamp progress bar between 0.0 and 1.0 for Streamlit
                clamped_progress = min(max(pct / 100.0, 0.0), 1.0)
                if status == "over_budget":
                    st.progress(clamped_progress, text=f":red[{pct:.1f}% - OVER BUDGET by {format_inr(abs(remaining))}]")
                elif status == "warning":
                    st.progress(clamped_progress, text=f":orange[{pct:.1f}% - NEAR LIMIT ({format_inr(remaining)} left)]")
                else:
                    st.progress(clamped_progress, text=f":green[{pct:.1f}% - ON TRACK ({format_inr(remaining)} left)]")
    else:
        st.info("No category budgets set yet. Configure them below.")

    st.markdown("---")

    # 3. Edit / Set Budgets
    with st.expander("⚙️ Configure Category Budgets", expanded=False):
        st.markdown("Set or adjust monthly budget limits for each spending category:")
        
        # Budget setting form
        expense_cats = [c for c in CATEGORIES if c not in ["Income", "Savings"]]
        with st.form("budget_form"):
            form_cols = st.columns(2)
            new_budget_values = {}
            for idx, cat in enumerate(expense_cats):
                col = form_cols[idx % 2]
                default_val = float(current_budgets.get(cat, 0.0))
                with col:
                    new_budget_values[cat] = st.number_input(
                        f"{cat} Monthly Limit (INR)",
                        min_value=0.0,
                        step=500.0,
                        value=default_val,
                        key=f"budget_input_{cat}",
                    )
            
            save_budgets_submitted = st.form_submit_button("💾 Save All Budget Limits", type="primary")
            if save_budgets_submitted:
                for cat, lim in new_budget_values.items():
                    if lim > 0:
                        save_budget(cat, lim)
                clear_data_cache()
                st.success("Budgets successfully updated!")
                st.rerun()

# ----------------------------------------------------------------------
# TAB 2: Financial Goals (Feature F9)
# ----------------------------------------------------------------------
with tab_goals:
    st.subheader("🏆 Savings & Goal Projections")
    st.markdown("Track your progress toward target purchases or emergency fund reserves.")

    goals = load_goals()

    if goals:
        for g in goals:
            g_id = g.get("id")
            g_name = g.get("name")
            prog = goal_progress(df, g)

            with st.container(border=True):
                top_col, del_col = st.columns([5, 1])
                with top_col:
                    st.markdown(f"### {g_name} ({str(g.get('type', 'Purchase')).replace('_', ' ').title()})")
                with del_col:
                    if st.button("🗑️ Delete", key=f"del_goal_{g_id}"):
                        delete_goal(g_id)
                        clear_data_cache()
                        st.success(f"Goal '{g_name}' deleted.")
                        st.rerun()

                # Metrics
                m1, m2, m3, m4 = st.columns(4)
                with m1:
                    st.metric("Target Amount", format_inr(prog.get("target_amount", 0.0)))
                with m2:
                    st.metric("Current Saved", format_inr(prog.get("current_saved", 0.0)))
                with m3:
                    st.metric("Deadline", prog.get("deadline", "None"))
                with m4:
                    st.metric("Months Remaining", prog.get("months_remaining", prog.get("months_left", 0)))

                # Progress Bar
                progress_pct = float(prog.get("progress_pct", 0.0))
                st.progress(min(max(progress_pct / 100.0, 0.0), 1.0), text=f"Progress: {progress_pct:.1f}%")

                # Track Status
                is_on_track = prog.get("on_track", False)
                req_save = prog.get("required_monthly_savings", 0.0)
                avg_save = prog.get("avg_actual_monthly_savings", 0.0)
                gap = prog.get("gap_per_month", 0.0)

                if is_on_track:
                    st.success(f"✅ **On Track!** Your 3-month average net savings ({format_inr(avg_save)}/mo) exceeds required savings ({format_inr(req_save)}/mo).")
                else:
                    st.warning(
                        f"⚠️ **Behind Schedule**: Required monthly savings is **{format_inr(req_save)}/mo**, "
                        f"but your recent average net savings is **{format_inr(avg_save)}/mo** (Shortfall: **{format_inr(gap)}/mo**)."
                    )

                # Deterministic Suggestions
                suggestions = prog.get("suggestions", [])
                if suggestions:
                    st.markdown("##### 💡 Deterministic Cutback Suggestions to Close the Gap:")
                    for sug in suggestions:
                        st.markdown(f"- {sug}")

    else:
        st.info("No active savings goals found. Create your first goal below!")

    st.markdown("---")

    # Add Goal Form
    with st.expander("➕ Add New Financial Goal", expanded=(len(goals) == 0)):
        with st.form("add_goal_form"):
            col_g1, col_g2 = st.columns(2)
            with col_g1:
                g_name = st.text_input("Goal Name (e.g. MacBook Pro, Emergency Reserve)", value="MacBook Pro")
                g_type = st.selectbox("Goal Type", options=["purchase", "emergency_fund"], format_func=lambda x: "Purchase Goal" if x == "purchase" else "Emergency Fund (N months of expenses)")
                g_target = st.number_input("Target Amount (INR)", min_value=1000.0, step=5000.0, value=150000.0)
            
            with col_g2:
                g_current = st.number_input("Current Saved So Far (INR)", min_value=0.0, step=1000.0, value=30000.0)
                g_deadline = st.date_input("Target Deadline", value=date(2026, 12, 31))
            
            add_submitted = st.form_submit_button("🎯 Create Goal", type="primary")
            if add_submitted:
                if g_name.strip():
                    save_goal(
                        name=g_name.strip(),
                        target_amount=g_target,
                        current_saved=g_current,
                        deadline=g_deadline.strftime("%Y-%m-%d"),
                        goal_type=g_type,
                    )
                    clear_data_cache()
                    st.success(f"Goal '{g_name}' successfully added!")
                    st.rerun()
                else:
                    st.error("Please enter a valid goal name.")
