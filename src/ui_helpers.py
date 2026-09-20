"""FinPilot UI Helpers Module.

Shared utility functions, caching, formatting, navigation components,
and Plotly theming for all Streamlit pages.
"""

from typing import List, Optional
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from src.db import (
    load_transactions,
    load_sample_data,
    load_budgets,
    save_budget,
    load_goals,
    save_goal,
)


@st.cache_data(show_spinner=False)
def get_transactions() -> pd.DataFrame:
    """Load transactions from SQLite with Streamlit caching.

    Returns:
        pd.DataFrame: Transactions DataFrame or empty DataFrame if none exist.
    """
    df = load_transactions()
    if df is None or df.empty:
        return pd.DataFrame(columns=["date", "description", "merchant", "amount", "type", "category"])
    if not pd.api.types.is_datetime64_any_dtype(df["date"]):
        df["date"] = pd.to_datetime(df["date"], errors="coerce")
    return df


def clear_data_cache():
    """Clear cached transactions and session states after mutations."""
    get_transactions.clear()
    if "insights_cache" in st.session_state:
        del st.session_state["insights_cache"]
    if "report_cache" in st.session_state:
        del st.session_state["report_cache"]


def ensure_sample_data_on_first_login():
    """Seed sample transactions, budgets, and goals if database is empty."""
    df = load_transactions()
    if df.empty:
        load_sample_data()
        clear_data_cache()

    budgets = load_budgets()
    if not budgets:
        default_budgets = {
            "Dining": 6000.0,
            "Groceries": 10000.0,
            "Transport": 4000.0,
            "Shopping": 5000.0,
        }
        for cat, limit in default_budgets.items():
            save_budget(cat, limit)

    goals = load_goals()
    if not goals:
        save_goal(
            name="Emergency Fund",
            target_amount=150000.0,
            current_saved=40000.0,
            deadline="2026-12-31",
            goal_type="emergency_fund",
        )
        save_goal(
            name="MacBook Pro",
            target_amount=150000.0,
            current_saved=30000.0,
            deadline="2026-12-31",
            goal_type="purchase",
        )


def format_inr(value: Optional[float]) -> str:
    """Format numeric values in Indian Rupees (INR) with thousands separators.

    Args:
        value (Optional[float]): Numeric amount.

    Returns:
        str: Formatted currency string, e.g., '₹1,23,456.78'.
    """
    if value is None:
        return "₹0.00"
    try:
        val = float(value)
        is_neg = val < 0
        val = abs(val)
        formatted = f"{val:,.2f}"
        return f"-₹{formatted}" if is_neg else f"₹{formatted}"
    except Exception:
        return f"₹{value}"


def get_months(df: pd.DataFrame) -> List[str]:
    """Extract sorted list of unique 'YYYY-MM' strings with latest month first.

    Args:
        df (pd.DataFrame): Transactions DataFrame.

    Returns:
        List[str]: List of months in descending order.
    """
    if df is None or df.empty or "date" not in df.columns:
        return ["2026-03"]
    
    dates = pd.to_datetime(df["date"], errors="coerce").dropna()
    if dates.empty:
        return ["2026-03"]
    
    months = sorted(dates.dt.strftime("%Y-%m").unique().tolist(), reverse=True)
    return months if months else ["2026-03"]


def month_selector(df: pd.DataFrame, key: str = "selected_month") -> str:
    """Render a sidebar selectbox to choose the active financial month.

    Args:
        df (pd.DataFrame): Transactions DataFrame.
        key (str): Streamlit widget key.

    Returns:
        str: Selected month in 'YYYY-MM' format.
    """
    months = get_months(df)
    st.sidebar.markdown("### 📅 Time Period")
    selected = st.sidebar.selectbox(
        "Select Active Month",
        options=months,
        index=0,
        key=key,
        help="Filter dashboard metrics and comparisons by month.",
    )
    return selected


def empty_state():
    """Render a friendly empty-state container prompting the user to upload data."""
    st.warning("⚠️ No transaction data found in your local database.")
    st.info(
        "FinPilot needs transaction history to compute insights, analyze subscriptions, "
        "track budgets, and project goals."
    )
    col1, col2 = st.columns([1, 2])
    with col1:
        if st.button("📥 Go to Upload Page", type="primary", use_container_width=True):
            st.switch_page("pages/1_Upload.py")
    with col2:
        if st.button("🚀 Load Pre-built Sample Dataset", use_container_width=True):
            ensure_sample_data_on_first_login()
            st.success("Sample dataset successfully loaded! Reloading...")
            st.rerun()


def apply_chart_theme(fig: go.Figure) -> go.Figure:
    """Apply consistent styling, margins, and typography to Plotly figures."""
    fig.update_layout(
        font=dict(family="Inter, system-ui, sans-serif", size=12),
        margin=dict(l=20, r=20, t=40, b=20),
        hoverlabel=dict(bgcolor="#1E293B", font_size=12, font_family="Inter"),
        plot_bgcolor="rgba(0,0,0,0)",
        paper_bgcolor="rgba(0,0,0,0)",
    )
    return fig
