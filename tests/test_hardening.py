"""FinPilot Phase 5 Hardening & Resilience Test Suite.

Validates application behavior under extreme edge cases, empty data, single-month datasets,
non-UTF-8 encodings, database deduplication on re-uploads, LLM error fallbacks, and agent guardrails.
"""

import io
import json
import pytest
import pandas as pd
import numpy as np
from unittest.mock import patch, MagicMock

from src.ingest import load_file
from src.categorize import categorize
from src.db import init_db, save_transactions, load_transactions, get_connection
from src.engine.summary import get_monthly_summary, get_top_categories
from src.engine.recurring import list_subscriptions, get_upcoming_obligations
from src.engine.anomalies import detect_anomalies
from src.engine.budgets import check_budget, get_committed_budget
from src.engine.goals import goal_progress
from src.engine.compare import compare_months
from src.tools import execute_tool, TOOLS_DEFINITIONS
from src.insights import build_facts, generate_insights
from src.report import generate_monthly_report, render_markdown
from src.agent import run_agent, FINPILOT_SYSTEM_PROMPT
from src.llm import LLMError, LLMResponse, ToolCall


@pytest.fixture
def empty_df():
    return pd.DataFrame(columns=["date", "description", "merchant", "amount", "type", "category"])


@pytest.fixture
def single_month_df():
    return pd.DataFrame([
        {"date": "2026-03-01", "description": "Salary March", "merchant": "Tech Corp", "amount": 85000.0, "type": "credit", "category": "Income"},
        {"date": "2026-03-05", "description": "Rent March", "merchant": "Landlord", "amount": 25000.0, "type": "debit", "category": "Rent"},
        {"date": "2026-03-10", "description": "Blinkit grocery", "merchant": "Blinkit", "amount": 1850.0, "type": "debit", "category": "Groceries"},
        {"date": "2026-03-15", "description": "Netflix monthly", "merchant": "Netflix", "amount": 649.0, "type": "debit", "category": "Subscriptions"},
    ])


# ==============================================================================
# GROUP A: Data & Engine Empty & Edge-Case Resilience
# ==============================================================================

def test_empty_df_across_all_engine_functions(empty_df):
    """Verify that all engine functions return valid, typed, empty structures instead of raising exceptions."""
    # 1. Summary
    summary = get_monthly_summary(empty_df, "2026-03")
    assert isinstance(summary, dict)
    assert summary["total_income"] == 0.0
    assert summary["total_expenses"] == 0.0
    assert summary["net_savings"] == 0.0
    assert summary["top_categories"] == []

    # 2. Top Categories
    top_cats = get_top_categories(empty_df, "2026-03")
    assert isinstance(top_cats, list)
    assert len(top_cats) == 0

    # 3. Subscriptions
    subs = list_subscriptions(empty_df)
    assert isinstance(subs, list)
    assert len(subs) == 0

    # 4. Upcoming obligations
    upcoming = get_upcoming_obligations(empty_df, days=30)
    assert isinstance(upcoming, list)
    assert len(upcoming) == 0

    # 5. Anomalies
    anomalies = detect_anomalies(empty_df, "2026-03")
    assert isinstance(anomalies, list)
    assert len(anomalies) == 0

    # 6. Budgets check
    b_check = check_budget(empty_df, {"Dining": 5000.0}, "2026-03")
    assert isinstance(b_check, list)
    assert len(b_check) == 1
    assert b_check[0]["actual_spent"] == 0.0

    # 7. Committed budget
    comm = get_committed_budget(empty_df, {"Dining": 5000.0}, "2026-03")
    assert isinstance(comm, dict)
    assert comm["actual_spent_so_far"] == 0.0
    assert comm["total_committed"] == 0.0

    # 8. Goals progress
    goal = {"name": "MacBook", "target_amount": 150000.0, "current_saved": 30000.0, "deadline": "2026-12-31"}
    prog = goal_progress(empty_df, goal)
    assert isinstance(prog, dict)
    assert prog["target_amount"] == 150000.0
    assert prog["remaining_amount"] == 120000.0

    # 9. Compare months
    comp = compare_months(empty_df, "2026-02", "2026-03")
    assert isinstance(comp, dict)
    assert comp["total_expense_a"] == 0.0
    assert comp["total_expense_b"] == 0.0


def test_unknown_month_strings(single_month_df):
    """Ensure querying a non-existent month (e.g. 2099-01) returns empty-but-valid structures."""
    summary = get_monthly_summary(single_month_df, "2099-01")
    assert summary["total_income"] == 0.0
    assert summary["total_expenses"] == 0.0
    assert summary["transaction_count"] == 0
    assert summary["top_categories"] == []

    top_cats = get_top_categories(single_month_df, "2099-01")
    assert top_cats == []

    anomalies = detect_anomalies(single_month_df, "2099-01")
    assert anomalies == []

    comp = compare_months(single_month_df, "2099-01", "2099-02")
    assert comp["total_expense_a"] == 0.0
    assert comp["total_expense_b"] == 0.0
    assert comp["category_breakdown"] == []


def test_single_month_dataset_handling(single_month_df):
    """Test engine behavior when dataset has only a single month of transactions."""
    summary = get_monthly_summary(single_month_df, "2026-03")
    assert summary["total_income"] == 85000.0
    assert summary["total_expenses"] == 27499.0
    assert summary["net_savings"] == 57501.0

    facts = build_facts(single_month_df, month="2026-03")
    assert facts["monthly_summary"]["total_income"] == 85000.0
    assert isinstance(facts["top_categories"], list)


def test_non_utf8_csv_ingestion():
    """Verify that CSV files encoded in Latin-1 / CP1252 / ISO-8859-1 load seamlessly without throwing errors."""
    csv_latin1 = (
        "Date,Description,Amount,Type\n"
        "2026-03-01,Café de Paris,450.00,debit\n"
        "2026-03-02,Señor Burrito,620.00,debit\n"
        "2026-03-03,Über Transport,320.00,debit\n"
    ).encode("latin-1")

    df = load_file(io.BytesIO(csv_latin1))
    assert len(df) == 3
    assert "merchant" in df.columns
    assert df["amount"].sum() == 1390.0


def test_reupload_deduplication(tmp_path):
    """Verify that uploading the exact same file twice does not create duplicate entries in SQLite."""
    test_db = str(tmp_path / "test_finpilot.db")
    init_db(db_path=test_db)

    sample_df = pd.DataFrame([
        {"date": "2026-03-01", "description": "Salary", "merchant": "Company", "amount": 80000.0, "type": "credit", "category": "Income"},
        {"date": "2026-03-02", "description": "Starbucks Coffee", "merchant": "Starbucks", "amount": 350.0, "type": "debit", "category": "Dining"},
    ])

    # Upload 1
    inserted1 = save_transactions(sample_df, db_path=test_db, if_exists="append")
    assert inserted1 == 2
    loaded1 = load_transactions(db_path=test_db)
    assert len(loaded1) == 2

    # Upload 2 (identical file)
    inserted2 = save_transactions(sample_df, db_path=test_db, if_exists="append")
    assert inserted2 == 0  # 0 new rows inserted
    loaded2 = load_transactions(db_path=test_db)
    assert len(loaded2) == 2  # No duplicates created


def test_large_dataset_performance():
    """Verify engine and categorization resilience on 10,000+ transaction rows."""
    n_rows = 10000
    dates = pd.date_range("2025-01-01", periods=n_rows, freq="30min").strftime("%Y-%m-%d")
    merchants = np.random.choice(["Swiggy", "Uber", "Blinkit", "Netflix", "Amazon", "Starbucks"], size=n_rows)
    amounts = np.random.uniform(50.0, 3000.0, size=n_rows).round(2)
    types = ["debit"] * n_rows

    large_raw = pd.DataFrame({
        "date": dates,
        "description": [f"Payment to {m}" for m in merchants],
        "merchant": merchants,
        "amount": amounts,
        "type": types,
        "category": ["Other"] * n_rows,
    })

    # Categorization performance
    categorized = categorize(large_raw)
    assert len(categorized) == n_rows
    assert (categorized["category"] != "Other").any()

    # Summary performance
    summary = get_monthly_summary(categorized, "2025-01")
    assert summary["transaction_count"] > 0


# ==============================================================================
# GROUP B: LLM Failure Fallbacks & Resilience
# ==============================================================================

def test_insights_fallback_on_llm_failure(single_month_df):
    """Verify that insights generator automatically uses deterministic rules if LLM raises LLMError or network error."""
    facts = build_facts(single_month_df, month="2026-03")

    with patch("src.insights.ask", side_effect=LLMError("API Connection Timeout")):
        insights = generate_insights(facts)
        assert isinstance(insights, list)
        assert len(insights) >= 2
        for item in insights:
            assert "title" in item
            assert "detail" in item
            assert item.get("severity") in ["info", "warning", "alert", "success"]


def test_monthly_report_fallback_on_llm_failure(single_month_df):
    """Verify that monthly report generator seamlessly falls back to deterministic facts and structure on LLM failure."""
    with patch("src.report.ask", side_effect=LLMError("Rate limit exceeded")):
        report = generate_monthly_report(single_month_df, month="2026-03")
        assert isinstance(report, dict)
        assert "overview" in report
        assert "key_observations" in report
        assert "action_items" in report
        assert len(report["key_observations"]) > 0

        # Verify markdown export renders cleanly
        md = render_markdown(report)
        assert "# 📊 Monthly Financial Report" in md
        assert "Executive Overview" in md


def test_agent_error_boundary():
    """Verify agent loop returns a friendly, helpful error message rather than a stack trace on LLM failure."""
    with patch("src.agent.ask_with_tools", side_effect=LLMError("Invalid API Key")):
        res = run_agent("What were my expenses in March 2026?")
        assert isinstance(res, dict)
        assert "answer" in res
        assert "issue connecting to the AI service" in res["answer"]
        assert "tool_trace" in res


# ==============================================================================
# GROUP C: Agent Guardrails & Tool Calling Integrity
# ==============================================================================

def test_guardrail_refuses_financial_investment_advice():
    """Verify that system prompt explicitly instructs refusal of investment/tax/credit advice."""
    prompt = FINPILOT_SYSTEM_PROMPT.lower()
    assert "no financial or investment advice" in prompt or "no financial advice" in prompt
    assert "investment" in prompt
    assert "tax" in prompt


def test_agent_tool_iteration_limit(single_month_df):
    """Verify agent halts after max_iterations if the LLM enters an infinite tool call loop."""
    # Mock LLM constantly returning tool calls
    mock_loop_response = LLMResponse(
        tool_calls=[ToolCall(name="get_monthly_summary", arguments={"month": "2026-03"})]
    )
    with patch("src.agent.ask_with_tools", return_value=mock_loop_response):
        with patch("src.llm.ask", return_value="Summary finalized after max iterations."):
            res = run_agent(
                question="Loop test",
                df=single_month_df,
                max_iterations=3,
                timeout_seconds=5.0,
            )
            assert len(res["tool_trace"]) == 3
            assert "answer" in res


def test_all_tools_definitions_match_registered_functions():
    """Verify every declared tool in TOOLS_DEFINITIONS has a working entry in execute_tool."""
    for tool_def in TOOLS_DEFINITIONS:
        name = tool_def["name"]
        # Verify it executes without raising KeyError or NotImplementedError
        empty_df = pd.DataFrame(columns=["date", "description", "merchant", "amount", "type", "category"])
        args = {}
        if "month" in tool_def.get("parameters", {}).get("properties", {}):
            args["month"] = "2026-03"
        if "month_a" in tool_def.get("parameters", {}).get("properties", {}):
            args["month_a"] = "2026-02"
            args["month_b"] = "2026-03"

        res = execute_tool(name, args, df=empty_df)
        assert res is not None


# ==============================================================================
# GROUP D: Streamlit Cloud Secrets & Auth Simulation
# ==============================================================================

def test_auth_with_only_streamlit_secrets():
    """Verify that login credentials work when loaded solely from st.secrets with env vars unset."""
    import streamlit as st
    from src.auth import get_demo_credentials, login

    mock_secrets = {
        "DEMO_USERNAME": "cloud_evaluator",
        "DEMO_PASSWORD": "evaluator_secret_pass",
    }
    with patch.dict("os.environ", {}, clear=True):
        with patch.object(st, "secrets", mock_secrets):
            user, pwd = get_demo_credentials()
            assert user == "cloud_evaluator"
            assert pwd == "evaluator_secret_pass"

            # Validate successful login
            assert login("cloud_evaluator", "evaluator_secret_pass") is True
            # Validate wrong password fails gracefully
            assert login("cloud_evaluator", "wrong_pass") is False


def test_llm_config_with_only_streamlit_secrets():
    """Verify that LLM settings work when loaded solely from st.secrets with env vars unset."""
    import streamlit as st
    from src.llm import get_llm_config

    mock_secrets = {
        "LLM_PROVIDER": "google-genai",
        "LLM_API_KEY": "dummy_secret_key_123",
        "LLM_MODEL": "gemini-2.5-flash",
    }
    with patch.dict("os.environ", {}, clear=True):
        with patch.object(st, "secrets", mock_secrets):
            cfg = get_llm_config()
            assert cfg["provider"] == "google-genai"
            assert cfg["api_key"] == "dummy_secret_key_123"
            assert cfg["model"] == "gemini-2.5-flash"

