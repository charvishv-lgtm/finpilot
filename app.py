"""FinPilot Application Entry Point & Overview Dashboard.

Enforces authentication gate and provides system overview, architecture notes,
and an interactive LLM health check.
"""

import os
import streamlit as st
from dotenv import load_dotenv

from src.auth import require_login
from src.db import load_transactions
from src.engine.summary import get_monthly_summary
from src.llm import LLMError, ask, get_llm_config
from src.ui_helpers import (
    ensure_sample_data_on_first_login,
    format_inr,
    get_months,
    get_transactions,
)

load_dotenv()

st.set_page_config(
    page_title="FinPilot - Personal Finance Decision Support",
    page_icon="🧭",
    layout="wide",
    initial_sidebar_state="expanded",
)

# 1. Require Login Gate
require_login()

# 2. Seed sample data on first login if DB empty
ensure_sample_data_on_first_login()

# 3. Main Page Header
st.title("🧭 FinPilot")
st.subheader("AI-Powered Personal Finance Decision Support Agent")

st.markdown(
    """
    **FinPilot** is an intelligent personal finance decision-support assistant designed to help you understand where your
    money goes, track recurring subscriptions and upcoming obligations, detect unusual spending anomalies, and plan
    around financial goals. Built with a strict **deterministic engine + grounded AI reasoning layer**, all financial
    totals are computed with 100% precision by Python/pandas, while the AI explains your data without giving unauthorized
    financial or investment advice.
    """
)

# 4. Quick How-to-Use 3 Steps
st.divider()
st.subheader("🚀 Getting Started in 3 Simple Steps")

step1, step2, step3 = st.columns(3)

with step1:
    with st.container(border=True):
        st.markdown("#### 1. 📥 Ingest Data")
        st.write("Upload your bank statements (CSV/Excel) or use our pre-built synthetic dataset.")
        if st.button("Go to Upload", key="btn_step1", use_container_width=True):
            st.switch_page("pages/1_Upload.py")

with step2:
    with st.container(border=True):
        st.markdown("#### 2. 📊 Explore Dashboard")
        st.write("Review category breakdowns, month-over-month shifts, anomalies, and active budgets.")
        if st.button("Open Dashboard", key="btn_step2", use_container_width=True):
            st.switch_page("pages/2_Dashboard.py")

with step3:
    with st.container(border=True):
        st.markdown("#### 3. 💬 Ask AI Assistant")
        st.write("Chat with the agent using transparent tool execution or generate an executive report.")
        if st.button("Start Chat", key="btn_step3", use_container_width=True):
            st.switch_page("pages/5_Chat.py")

# 5. Quick Overview Metrics for Latest Month
df = get_transactions()
if not df.empty:
    st.divider()
    latest_m = get_months(df)[0]
    st.subheader(f"📈 Quick Snapshot ({latest_m})")
    
    summary = get_monthly_summary(df, month=latest_m)
    inc = summary.get("total_income", 0.0)
    exp = summary.get("total_expenses", 0.0)
    sav = summary.get("net_savings", 0.0)
    rate = summary.get("savings_rate_pct", summary.get("savings_rate", 0.0))

    q1, q2, q3, q4 = st.columns(4)
    with q1:
        st.metric("Total Income", format_inr(inc))
    with q2:
        st.metric("Total Expenses", format_inr(exp))
    with q3:
        st.metric("Net Savings", format_inr(sav), delta=format_inr(sav), delta_color="normal" if sav >= 0 else "inverse")
    with q4:
        st.metric("Savings Rate", f"{rate:.1f}%")

# 6. Sidebar Info & About Box
st.sidebar.title("🧭 FinPilot Navigation")

st.sidebar.markdown(
    """
    ### ℹ️ About FinPilot
    **FinPilot** is an intelligent personal finance decision-support agent built for the Agentic AI Hackathon.
    
    - 🔍 **Explains Your Data:** Analyzes cashflow, tracks recurring subscriptions, evaluates budgets, and forecasts savings goals.
    - 🛡️ **No Financial Advice:** FinPilot provides data-grounded decision support; it does *not* offer investment, tax, or credit advice.
    - 🧪 **Demo Mode:** This deployment runs on synthetic sample data. *Please do not upload real personal or sensitive bank statements.*
    """
)

st.sidebar.info(
    """
    **Key Architecture:**
    - ⚡ **100% Deterministic Arithmetic**
    - 🔒 **Local SQLite Data Storage**
    - 🔍 **Transparent Tool Tracing**
    - 🌐 **Cloud & Offline Ready**
    """
)

# 7. Collapsible LLM Health Check
st.divider()
with st.expander("🩺 System Diagnostics & LLM Health Check", expanded=False):
    llm_cfg = get_llm_config()
    provider_name = llm_cfg["provider"]
    model_name = llm_cfg["model"]
    has_key = bool(llm_cfg["api_key"] and llm_cfg["api_key"] != "your_gemini_api_key_here")

    c1, c2 = st.columns(2)
    with c1:
        st.write(f"**LLM Provider:** `{provider_name}`")
        st.write(f"**Active Model:** `{model_name}`")
        st.write(f"**API Key Status:** `{'Configured' if has_key else 'Missing / Default'}`")
    
    with c2:
        if st.button("🧪 Ping LLM Provider", use_container_width=True):
            with st.spinner("Connecting to model..."):
                try:
                    response = ask(prompt="Reply with OK", system="You are an automated health check test.")
                    st.success(f"**Connected!** Response: `{response}`")
                except LLMError as e:
                    st.error(f"**LLM Error:** {str(e)}")
                except Exception as e:
                    st.error(f"**Unexpected Error:** {str(e)}")

st.caption("🧭 FinPilot — Personal Finance Decision Support Agent (Hackathon Build)")
