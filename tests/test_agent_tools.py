"""Tests for Agent Loop and Tool Registry (src/agent.py, src/tools.py)."""

from unittest.mock import patch
from pathlib import Path
import pandas as pd
import pytest

from src.agent import run_agent
from src.ingest import load_file
from src.llm import LLMResponse, ToolCall
from src.tools import TOOLS_DEFINITIONS, execute_tool, search_transactions


@pytest.fixture
def sample_df():
    sample_csv = Path(__file__).resolve().parent.parent / "data" / "sample_transactions.csv"
    assert sample_csv.exists()
    return load_file(sample_csv)


def test_tools_definitions():
    """Verify all required tools are defined in the catalog."""
    tool_names = [t["name"] for t in TOOLS_DEFINITIONS]
    assert "get_monthly_summary" in tool_names
    assert "get_top_categories" in tool_names
    assert "list_subscriptions" in tool_names
    assert "get_upcoming_obligations" in tool_names
    assert "compare_months" in tool_names
    assert "check_budget" in tool_names
    assert "get_committed_budget" in tool_names
    assert "detect_anomalies" in tool_names
    assert "search_transactions" in tool_names


def test_execute_tool_deterministic(sample_df):
    """Verify direct tool executions return valid shapes."""
    # Monthly summary
    summary = execute_tool("get_monthly_summary", {"month": "2026-03"}, df=sample_df)
    assert summary["month"] == "2026-03"
    assert summary["total_income"] > 0
    assert summary["total_expenses"] > 0

    # Top categories
    top_cats = execute_tool("get_top_categories", {"month": "2026-03", "n": 3}, df=sample_df)
    assert len(top_cats) == 3

    # Subscriptions
    subs = execute_tool("list_subscriptions", {}, df=sample_df)
    assert len(subs) > 0

    # Search transactions
    results = execute_tool("search_transactions", {"query": "STARBUCKS"}, df=sample_df)
    assert len(results) >= 2


def test_run_agent_with_mocked_llm(sample_df):
    """Verify agent loop executes requested tools and records tool trace."""
    # First call asks for list_subscriptions tool, second call returns text
    mock_responses = [
        LLMResponse(
            text=None,
            tool_calls=[ToolCall(name="list_subscriptions", arguments={})],
        ),
        LLMResponse(
            text="You have several active subscriptions including Netflix (₹499/mo) and Spotify (₹119/mo).",
            tool_calls=[],
        ),
    ]

    with patch("src.agent.ask_with_tools", side_effect=mock_responses):
        res = run_agent("Which subscriptions am I paying for?", df=sample_df)

        assert "Netflix" in res["answer"]
        assert len(res["tool_trace"]) == 1
        assert res["tool_trace"][0]["tool"] == "list_subscriptions"
        assert "items returned" in res["tool_trace"][0]["result_summary"]
