"""FinPilot Natural-Language Financial Q&A Chat Page."""

import streamlit as st
from src.auth import require_login

st.set_page_config(
    page_title="AI Financial Assistant - FinPilot",
    page_icon="💬",
    layout="wide",
)

require_login()

st.title("💬 Natural-Language Financial Assistant")
st.subheader("Ask questions about your spending, subscriptions, obligations, & budgets")

st.info("🚧 **Coming Soon (Phase 3):** Tool-calling AI agent (F11a - F11d) that transparently invokes deterministic engine tools to answer questions about top categories, subscriptions, monthly comparisons, and committed budgets.")
