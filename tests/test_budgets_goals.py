"""Tests for Budgets, Month Comparison, and Goals Engines (src/engine/)."""

from pathlib import Path
import pytest
import pandas as pd

from src.engine.budgets import check_budget, get_committed_budget
from src.engine.compare import compare_months
from src.engine.goals import goal_progress
from src.ingest import load_file


@pytest.fixture
def sample_df():
    sample_csv = Path(__file__).resolve().parent.parent / "data" / "sample_transactions.csv"
    assert sample_csv.exists()
    return load_file(sample_csv)


def test_check_budget(sample_df):
    """Verify check_budget accurately computes spent, remaining, and status."""
    budgets = {
        "Dining": 12000.00,
        "Groceries": 20000.00,
        "Transport": 10000.00,
    }
    # In March 2026, Dining spending was over ₹19,000 due to Oberoi Banquet
    results = check_budget(sample_df, budgets, "2026-03")
    assert len(results) == 3

    b_map = {r["category"]: r for r in results}

    dining = b_map["Dining"]
    assert dining["budget_limit"] == 12000.00
    assert dining["actual_spent"] > 12000.00
    assert dining["status"] == "over_budget"
    assert dining["remaining"] < 0

    groceries = b_map["Groceries"]
    assert groceries["status"] in ["warning", "on_track"]
    assert groceries["remaining"] > 0

    transport = b_map["Transport"]
    assert transport["status"] in ["warning", "on_track"]
    assert transport["remaining"] > 0


def test_get_committed_budget(sample_df):
    """Verify get_committed_budget calculates spent so far + upcoming obligations."""
    budgets = {
        "Rent": 22000.00,
        "Utilities": 5000.00,
        "Dining": 15000.00,
        "Groceries": 20000.00,
    }
    committed = get_committed_budget(sample_df, budgets, "2026-03")
    assert committed["month"] == "2026-03"
    assert committed["total_budget"] == 62000.00
    assert committed["actual_spent_so_far"] > 0
    assert committed["total_committed"] >= committed["actual_spent_so_far"]
    assert "category_breakdown" in committed


def test_compare_months(sample_df):
    """Verify compare_months identifies spending increase, increased categories, and new merchants."""
    res = compare_months(sample_df, "2026-02", "2026-03")
    assert res["month_a"] == "2026-02"
    assert res["month_b"] == "2026-03"
    assert res["total_expense_a"] > 0
    assert res["total_expense_b"] > 0

    # March spending increased vs February
    assert res["expense_change_amount"] > 0
    assert len(res["increased_categories"]) > 0

    # March introduced new merchants like IKEA FURNISHINGS
    assert any("IKEA" in m for m in res["new_merchants"])


def test_goal_progress(sample_df):
    """Verify goal_progress calculates timeline, shortfall, and deterministic discretionary cutbacks."""
    # 1. Purchase Goal
    purchase_goal = {
        "name": "New Laptop",
        "target_amount": 80000.00,
        "current_saved": 30000.00,
        "deadline": "2026-06-30",
        "type": "purchase",
    }
    prog = goal_progress(sample_df, purchase_goal, reference_date="2026-03-31")
    assert prog["goal_name"] == "New Laptop"
    assert prog["target_amount"] == 80000.00
    assert prog["remaining_amount"] == 50000.00
    assert prog["progress_pct"] == 37.5
    assert prog["months_left"] == 3
    assert prog["required_monthly_savings"] > 0
    assert len(prog["suggestions"]) > 0

    # 2. Emergency Fund Goal
    emergency_goal = {
        "name": "Emergency Fund (6 Months)",
        "target_amount": 0.0,  # auto-computed from 6 months of expenses
        "months_of_expenses": 6,
        "current_saved": 50000.00,
        "deadline": "2026-12-31",
        "type": "emergency_fund",
    }
    em_prog = goal_progress(sample_df, emergency_goal, reference_date="2026-03-31")
    assert em_prog["target_amount"] > 100000.00
    assert em_prog["remaining_amount"] > 0
    assert len(em_prog["suggestions"]) > 0
