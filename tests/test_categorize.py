"""Tests for Categorization Module (src/categorize.py)."""

from pathlib import Path
import pandas as pd
import pytest

from src.categorize import (
    categorize,
    get_cached_categories,
    match_keyword_rule,
    override_category,
    save_cached_categories,
)
from src.ingest import load_file
from src.schema import CATEGORIES


def test_keyword_rules_coverage():
    """Verify standard sample merchants are covered by keyword rules."""
    assert match_keyword_rule("NETFLIX") == "Subscriptions"
    assert match_keyword_rule("SPOTIFY") == "Subscriptions"
    assert match_keyword_rule("SWIGGY") == "Dining"
    assert match_keyword_rule("ZOMATO") == "Dining"
    assert match_keyword_rule("BIGBASKET") == "Groceries"
    assert match_keyword_rule("DMART") == "Groceries"
    assert match_keyword_rule("UBER") == "Transport"
    assert match_keyword_rule("OLA") == "Transport"
    assert match_keyword_rule("TECH CORP") == "Income"
    assert match_keyword_rule("BESCOM") == "Utilities"
    assert match_keyword_rule("AIRTEL BROADBAND") == "Utilities"


def test_sample_transactions_categorization():
    """Verify that all transactions in sample_transactions.csv are mapped to valid categories."""
    sample_csv = Path(__file__).resolve().parent.parent / "data" / "sample_transactions.csv"
    assert sample_csv.exists()
    df = load_file(sample_csv)

    # Re-run categorization
    categorized_df = categorize(df)
    assert not categorized_df.empty
    assert (categorized_df["category"].isin(CATEGORIES)).all()

    # Ensure no unexpected "Other" for primary merchants
    tech_sal = categorized_df[categorized_df["merchant"].str.contains("TECH CORP")]
    assert (tech_sal["category"] == "Income").all()

    netflix = categorized_df[categorized_df["merchant"].str.contains("NETFLIX")]
    assert (netflix["category"] == "Subscriptions").all()


def test_sqlite_cache_and_override(tmp_path):
    """Verify cache saving, reading, and user override persistence."""
    test_db = str(tmp_path / "test_cat.db")

    # Save to cache
    save_cached_categories({"UNKNOWN_VENDOR": "Entertainment"}, db_path=test_db)
    cache = get_cached_categories(db_path=test_db)
    assert cache.get("UNKNOWN_VENDOR") == "Entertainment"

    # User override
    override_category("UNKNOWN_VENDOR", "Dining", db_path=test_db)
    cache2 = get_cached_categories(db_path=test_db)
    assert cache2.get("UNKNOWN_VENDOR") == "Dining"
