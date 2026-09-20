"""FinPilot Monthly Financial Summary & Executive Report Page."""

import streamlit as st
from src.auth import require_login

st.set_page_config(
    page_title="Monthly Report - FinPilot",
    page_icon="📋",
    layout="wide",
)

require_login()

st.title("📋 Monthly Financial Report")
st.subheader("Comprehensive overview, key observations, and actionable next steps")

st.info("🚧 **Coming Soon (Phase 5):** Automated monthly report generation (F12) combining deterministic facts and personalized AI commentary with downloadable Markdown & PDF exports.")
