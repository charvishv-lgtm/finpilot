"""FinPilot Data Ingestion & Categorization Page (Feature F1, N3).

Allows uploading multiple CSV/Excel bank statements, loading sample datasets,
previewing and verifying parsed transactions, and overriding merchant categories.
"""

import io
import pandas as pd
import streamlit as st

from src.auth import require_login
from src.categorize import categorize, override_category
from src.db import load_transactions, save_transactions, load_sample_data
from src.ingest import load_file
from src.schema import CATEGORIES
from src.ui_helpers import clear_data_cache, format_inr, get_transactions

# 1. Login Protection
require_login()

st.set_page_config(page_title="FinPilot - Upload Data", page_icon="📥", layout="wide")

st.title("📥 Ingest & Manage Transaction Data")
st.markdown(
    "Upload your bank statements (CSV or Excel) or load our curated demo dataset "
    "to power deterministic cash flow tracking, budget monitoring, and AI insights."
)

st.divider()

col_left, col_right = st.columns([2, 1], gap="large")

with col_left:
    st.subheader("📂 Upload Bank Statements")
    uploaded_files = st.file_uploader(
        "Choose CSV or Excel files",
        type=["csv", "xlsx", "xls"],
        accept_multiple_files=True,
        help="Supports signed amounts (+/-), debit/credit columns, and various date/currency formats.",
    )

    if uploaded_files:
        all_parsed: list[pd.DataFrame] = []
        errors: list[str] = []

        for uploaded_file in uploaded_files:
            try:
                # Read into bytes buffer so openpyxl/pandas can parse
                file_bytes = io.BytesIO(uploaded_file.getvalue())
                # Pass file_bytes and filename
                df_parsed = load_file(file_bytes)
                all_parsed.append(df_parsed)
            except Exception as e:
                errors.append(f"**{uploaded_file.name}**: {str(e)}")

        if errors:
            for err in errors:
                st.error(f"Failed to parse file: {err}")

        if all_parsed:
            combined_df = pd.concat(all_parsed, ignore_index=True)
            initial_count = len(combined_df)
            combined_df = combined_df.drop_duplicates(subset=["date", "merchant", "amount", "type"])
            deduped_count = len(combined_df)
            duplicates_removed = initial_count - deduped_count

            # Parsing metrics
            m_col1, m_col2, m_col3, m_col4 = st.columns(4)
            with m_col1:
                st.metric("Total Rows Parsed", f"{deduped_count:,}")
            with m_col2:
                dates = pd.to_datetime(combined_df["date"]).dropna()
                date_range_str = f"{dates.min().strftime('%d %b %Y')} - {dates.max().strftime('%d %b %Y')}" if not dates.empty else "N/A"
                st.metric("Date Range", date_range_str)
            with m_col3:
                st.metric("Duplicates Dropped", f"{duplicates_removed:,}")
            with m_col4:
                debit_sum = combined_df[combined_df["type"] == "debit"]["amount"].sum()
                st.metric("Total Debits", format_inr(debit_sum))

            st.markdown("#### 🔍 Parsed Data Preview")
            st.dataframe(combined_df.head(25), use_container_width=True)

            if st.button("💾 Save to My Data & Run Categorization", type="primary", use_container_width=True):
                with st.spinner("Categorizing transactions and saving to database..."):
                    categorized_df = categorize(combined_df)
                    saved_count = save_transactions(categorized_df, if_exists="append")
                    clear_data_cache()
                    st.success(f"Successfully categorized and saved {saved_count} transactions!")
                    st.balloons()
                    st.rerun()

with col_right:
    st.subheader("⚡ Quick Start")
    st.info("Don't have a statement ready? Load our pre-built synthetic dataset containing 200+ realistic transactions spanning Dec 2025 to Mar 2026.")
    
    if st.button("🚀 Load Pre-built Sample Dataset", use_container_width=True):
        with st.spinner("Seeding sample transactions, budgets, and goals..."):
            from src.ui_helpers import ensure_sample_data_on_first_login
            ensure_sample_data_on_first_login()
            clear_data_cache()
            st.success("Sample dataset successfully loaded into your database!")
            st.rerun()

    st.markdown("---")
    st.subheader("🏷️ Fix / Override Category")
    current_df = get_transactions()
    if not current_df.empty:
        merchants = sorted(current_df["merchant"].dropna().unique().tolist())
        selected_merchant = st.selectbox("Select Merchant", options=merchants)
        current_cat = current_df[current_df["merchant"] == selected_merchant]["category"].iloc[0] if selected_merchant else "Other"
        
        cat_index = CATEGORIES.index(current_cat) if current_cat in CATEGORIES else 0
        new_category = st.selectbox("New Category", options=CATEGORIES, index=cat_index)

        if st.button("Apply Category Override", use_container_width=True):
            with st.spinner("Updating rules and existing transactions..."):
                override_category(selected_merchant, new_category)
                clear_data_cache()
                st.success(f"Updated all '{selected_merchant}' transactions to '{new_category}'!")
                st.rerun()
    else:
        st.caption("Load data to enable merchant category overrides.")

st.divider()

# Existing Data View
st.subheader("📋 Current Stored Transactions")
existing_df = get_transactions()
if not existing_df.empty:
    st.caption(f"Showing {len(existing_df):,} transactions currently in your database.")
    st.dataframe(existing_df.sort_values(by="date", ascending=False), use_container_width=True)
    
    with st.expander("Danger Zone: Reset Database"):
        st.warning("This will permanently clear all transactions from the local database.")
        if st.button("🗑️ Clear All Transactions", type="secondary"):
            from src.db import init_db, get_connection
            conn = get_connection()
            with conn:
                conn.execute("DELETE FROM transactions")
            conn.close()
            clear_data_cache()
            st.success("Database cleared.")
            st.rerun()
else:
    st.info("Your database is currently empty. Use the upload box or 'Load Sample Data' button above.")
