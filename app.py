"""FinPilot Application Entry Point & Overview Dashboard.

Enforces authentication gate and provides system overview, architecture notes,
and an interactive LLM health check.
"""

import os
import streamlit as st
from dotenv import load_dotenv

from src.auth import require_login
from src.db import load_transactions
from src.llm import LLMError, ask, get_llm_config

load_dotenv()

st.set_page_config(
    page_title="FinPilot - Personal Finance Decision Support",
    page_icon="🧭",
    layout="wide",
    initial_sidebar_state="expanded",
)

# 1. Require Login Gate
require_login()

# 2. Main Page Header
st.title("🧭 FinPilot")
st.subheader("AI-Powered Personal Finance Decision Support Agent")

# One-paragraph description of FinPilot
st.markdown(
    """
    **FinPilot** is an intelligent personal finance decision-support agent designed to help you understand where your
    money goes, identify recurring subscriptions and upcoming obligations, detect unusual spending anomalies, and plan
    around financial goals. Built with a strict **deterministic engine + AI reasoning layer** architecture, all calculations
    and totals are computed with 100% mathematical precision by Python/pandas, while the AI agent provides transparent,
    grounded natural-language explanations and action items without giving unauthorized investment advice.
    """
)

# 3. Sidebar Note
st.sidebar.title("🧭 Navigation")
st.sidebar.info(
    """
    **FinPilot Hackathon Build**
    - **Architecture:** Deterministic Python engine + LLM tool calling
    - **Data Security:** Keys & data stay strictly local / in-session
    - **Rule:** Agent explains your data; no financial/investment advice
    """
)

# 4. System Status & Quick Overview
st.markdown("---")
st.subheader("⚡ System & Services Status")

col1, col2, col3 = st.columns(3)

# Data Status
try:
    df_txns = load_transactions()
    txn_count = len(df_txns)
except Exception:
    txn_count = 0

with col1:
    with st.container(border=True):
        st.markdown("##### 💾 Local Database")
        if txn_count > 0:
            st.success(f"**{txn_count}** transactions loaded")
            st.caption(f"Date range: {df_txns['date'].min().strftime('%Y-%m-%d')} to {df_txns['date'].max().strftime('%Y-%m-%d')}")
        else:
            st.warning("No transactions loaded yet")
            st.caption("Sample data can be loaded from DB helper")

# LLM Configuration Status
llm_cfg = get_llm_config()
provider_name = llm_cfg["provider"]
model_name = llm_cfg["model"]
has_key = bool(llm_cfg["api_key"] and llm_cfg["api_key"] != "your_gemini_api_key_here")

with col2:
    with st.container(border=True):
        st.markdown("##### 🤖 LLM Provider")
        st.write(f"**Provider:** `{provider_name}`")
        st.write(f"**Model:** `{model_name}`")
        if has_key:
            st.success("API Key detected")
        else:
            st.warning("API Key not set in `.env`")

# Authentication Status
with col3:
    with st.container(border=True):
        st.markdown("##### 🔐 Session Security")
        curr_user = st.session_state.get("username", "admin")
        st.success(f"Authenticated as `{curr_user}`")
        st.caption("Role: Hackathon Evaluator Demo")

# 5. LLM Health Check
st.markdown("---")
st.subheader("🩺 LLM Health Check")
st.write("Test connectivity to the configured AI model provider using the agnostic wrapper (`src/llm.py`).")

col_btn, col_res = st.columns([1, 3])

with col_btn:
    test_btn = st.button("🚀 Test LLM Connection", use_container_width=True)

if test_btn:
    with st.spinner("Connecting to LLM provider..."):
        try:
            response = ask(prompt="Reply with OK", system="You are an automated health check test.")
            with col_res:
                st.success(f"**Connection Successful!** Response from `{model_name}`: `{response}`")
        except LLMError as e:
            with col_res:
                st.error(f"**LLM Error:** {str(e)}")
        except Exception as e:
            with col_res:
                st.error(f"**Unexpected Error:** {str(e)}")

st.markdown("---")
st.caption("🧭 FinPilot — Hackathon Problem Statement 2 (Personal Finance Decision Support Agent)")
