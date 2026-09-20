"""FinPilot Financial Dashboard Page."""

import streamlit as st
from src.auth import require_login

st.set_page_config(
    page_title="Dashboard - FinPilot",
    page_icon="📊",
    layout="wide",
)

require_login()

st.title("📊 Financial Dashboard")
st.subheader("Monthly Income, Expenses, Categories, & Spending Trends")

st.info("🚧 **Coming Soon (Phase 4):** Interactive Plotly visualizations for monthly summaries, category breakdowns, and spending trends computed deterministically by the FinPilot engine.")
