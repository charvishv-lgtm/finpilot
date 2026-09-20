"""Tests for FinPilot Insights and Monthly Report (Features F10 & F12).

Tests build_facts, generate_insights, generate_monthly_report, and render_markdown
under both mocked LLM responses and deterministic fallback modes.
"""

import json
from unittest.mock import patch
import pandas as pd
import pytest

from src.ingest import load_file
from src.insights import build_facts, generate_insights, _generate_fallback_insights
from src.report import generate_monthly_report, render_markdown, _generate_fallback_report
from src.tools import execute_tool, TOOLS_DEFINITIONS


@pytest.fixture
def sample_df():
    return load_file("data/sample_transactions.csv")


@pytest.fixture
def sample_budgets():
    return {
        "Dining": 6000.0,
        "Groceries": 10000.0,
        "Transport": 4000.0,
        "Shopping": 5000.0,
    }


@pytest.fixture
def sample_goals():
    return [
        {
            "id": "g1",
            "name": "MacBook Pro",
            "target_amount": 150000.0,
            "current_saved": 30000.0,
            "deadline": "2026-12-31",
            "type": "purchase",
        }
    ]


def test_build_facts(sample_df, sample_budgets, sample_goals):
    facts = build_facts(sample_df, budgets=sample_budgets, goals=sample_goals, month="2026-03")

    assert facts["month"] == "2026-03"
    assert "monthly_summary" in facts
    assert facts["monthly_summary"]["total_income"] > 0
    assert facts["monthly_summary"]["total_expenses"] > 0
    assert len(facts["top_categories"]) > 0
    assert "month_over_month" in facts
    assert len(facts["subscriptions"]) > 0
    assert "upcoming_obligations" in facts
    assert "anomalies" in facts
    assert "budgets" in facts
    assert len(facts["goals"]) == 1
    assert facts["goals"][0]["goal_name"] == "MacBook Pro"


def test_generate_insights_fallback(sample_df, sample_budgets, sample_goals):
    facts = build_facts(sample_df, budgets=sample_budgets, goals=sample_goals, month="2026-03")
    
    # Test deterministic fallback
    insights = _generate_fallback_insights(facts)
    assert 4 <= len(insights) <= 6
    for item in insights:
        assert "title" in item
        assert "detail" in item
        assert item["severity"] in ["info", "warning", "alert", "success"]
        assert len(item["detail"]) > 5


def test_generate_insights_with_mocked_llm(sample_df, sample_budgets, sample_goals):
    facts = build_facts(sample_df, budgets=sample_budgets, goals=sample_goals, month="2026-03")
    
    mock_json = json.dumps([
        {
            "title": "Shopping Surge in March",
            "detail": "Shopping spending rose by INR 23,630.48 in March compared to February.",
            "severity": "warning"
        },
        {
            "title": "Dining Budget Exceeded",
            "detail": "Dining expenses reached INR 19,817.53, exceeding the INR 6,000.00 limit.",
            "severity": "alert"
        },
        {
            "title": "Amazon Prime Price Hike",
            "detail": "Amazon Prime increased from INR 179 to INR 299 (+67.0%).",
            "severity": "warning"
        },
        {
            "title": "MacBook Goal Behind Schedule",
            "detail": "Required monthly savings of INR 12,000.00 has a current deficit.",
            "severity": "warning"
        }
    ])

    with patch("src.insights.ask", return_value=mock_json):
        insights = generate_insights(facts)
        assert len(insights) == 4
        assert insights[0]["title"] == "Shopping Surge in March"
        assert insights[0]["severity"] == "warning"
        assert "23,630.48" in insights[0]["detail"]


def test_monthly_report_fallback_and_markdown(sample_df, sample_budgets, sample_goals):
    report = generate_monthly_report(sample_df, budgets=sample_budgets, goals=sample_goals, month="2026-03")
    
    assert report["month"] == "2026-03"
    assert "overview" in report
    assert len(report["key_observations"]) >= 2
    assert len(report["action_items"]) >= 1
    assert "facts" in report

    # Render markdown
    md = render_markdown(report)
    assert "# 📊 Monthly Financial Report - 2026-03" in md
    assert "## 📌 Executive Overview" in md
    assert "## 🔍 Key Observations" in md
    assert "## 🎯 Concrete Action Items" in md
    assert "## 🏷️ Top Spending Categories" in md


def test_monthly_report_mocked_llm(sample_df, sample_budgets, sample_goals):
    mock_report = json.dumps({
        "overview": "In March 2026, you recorded total income of INR 85,500.00 and expenses of INR 108,884.79.",
        "key_observations": [
            "Shopping and Dining accounted for over 45% of all expenses.",
            "Detected anomaly at Croma Electronics for INR 45,000.",
            "Amazon Prime increased price by 67%."
        ],
        "action_items": [
            "Review Amazon Prime subscription (INR 299/month).",
            "Reduce Shopping discretionary spend by 20% to regain savings rate."
        ]
    })

    with patch("src.report.ask", return_value=mock_report):
        report = generate_monthly_report(sample_df, budgets=sample_budgets, goals=sample_goals, month="2026-03")
        assert report["month"] == "2026-03"
        assert "expenses of INR 108,884.79" in report["overview"]
        assert len(report["key_observations"]) == 3
        assert len(report["action_items"]) == 2


def test_generate_monthly_report_tool(sample_df):
    # Verify tool in TOOLS_DEFINITIONS
    tool_names = [t["name"] for t in TOOLS_DEFINITIONS]
    assert "generate_monthly_report" in tool_names

    # Test tool execution
    result = execute_tool("generate_monthly_report", {"month": "2026-03"}, df=sample_df)
    assert isinstance(result, dict)
    assert result.get("month") == "2026-03"
    assert "overview" in result
    assert "key_observations" in result
    assert "action_items" in result
