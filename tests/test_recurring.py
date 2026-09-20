"""Tests for Recurring Subscriptions & Upcoming Obligations (src/engine/recurring.py)."""

from pathlib import Path
import pandas as pd
import pytest

from src.engine.recurring import get_upcoming_obligations, list_subscriptions
from src.ingest import load_file


@pytest.fixture
def sample_df():
    sample_csv = Path(__file__).resolve().parent.parent / "data" / "sample_transactions.csv"
    assert sample_csv.exists()
    return load_file(sample_csv)


def test_list_subscriptions_detection(sample_df):
    """Verify known subscriptions are detected with correct cadence and amounts."""
    subs = list_subscriptions(sample_df)
    assert len(subs) >= 6

    merchants = {s["merchant"]: s for s in subs}

    # Verify Netflix
    assert "NETFLIX" in merchants
    assert merchants["NETFLIX"]["cadence"] == "monthly"
    assert merchants["NETFLIX"]["estimated_amount"] == 499.00
    assert merchants["NETFLIX"]["occurrence_count"] == 4

    # Verify Spotify
    assert "SPOTIFY" in merchants
    assert merchants["SPOTIFY"]["cadence"] == "monthly"
    assert merchants["SPOTIFY"]["estimated_amount"] == 119.00

    # Verify Weekly Recurring (Country Delight)
    assert "COUNTRY DELIGHT" in merchants
    assert merchants["COUNTRY DELIGHT"]["cadence"] == "weekly"
    assert merchants["COUNTRY DELIGHT"]["interval_days"] == 7

    # Verify Subscription with price increase (YouTube Premium: 149 to 299)
    assert "YOUTUBE PREMIUM" in merchants
    yt = merchants["YOUTUBE PREMIUM"]
    assert yt["estimated_amount"] == 299.00
    assert yt["price_change_pct"] > 50.0  # (299-149)/149 = +100.67%


def test_get_upcoming_obligations(sample_df):
    """Verify upcoming obligations within lookahead window are projected."""
    # Reference date at end of sample data (2026-03-31)
    upcoming = get_upcoming_obligations(sample_df, days=30, reference_date="2026-03-31")
    assert len(upcoming) > 0

    for item in upcoming:
        assert "merchant" in item
        assert "estimated_amount" in item
        assert "due_date" in item
        assert 0 <= item["days_remaining"] <= 30
