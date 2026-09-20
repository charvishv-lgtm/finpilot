"""FinPilot Streamlit Application Entry Point.

Phase 0: Project scaffold and initial entry point.
"""

import streamlit as st

st.set_page_config(
    page_title="FinPilot - Personal Finance Decision Support",
    page_icon="🧭",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.title("🧭 FinPilot")
st.subheader("Your AI-Powered Personal Finance Decision Support Agent")

st.markdown(
    """
    Welcome to **FinPilot**! 

    FinPilot helps you understand your money, anticipate upcoming obligations, track budgets,
    and make informed financial decisions with deterministic precision and transparent AI reasoning.

    ---
    ### 🚀 System Status: Phase 0 Scaffold Initialized
    - **Engine Contract:** Stubbed and typed in `src/engine/`
    - **Data Schema:** Standard transaction model defined in `src/schema.py`
    - **Database:** SQLite persistence configured in `src/db.py`
    - **LLM Integration:** Ready for provider configuration via `.env`

    ---
    *Use the sidebar navigation to explore upcoming features as modules are implemented.*
    """
)

st.info("System scaffold loaded successfully. Ready for Phase 1 (Ingestion & Normalization).")
