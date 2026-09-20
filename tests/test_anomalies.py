"""Tests for Anomaly Detection (src/engine/anomalies.py)."""

from pathlib import Path
import pytest
from src.engine.anomalies import detect_anomalies
from src.ingest import load_file


@pytest.fixture
def sample_df():
    sample_csv = Path(__file__).resolve().parent.parent / "data" / "sample_transactions.csv"
    assert sample_csv.exists()
    return load_file(sample_csv)


def test_detect_spike_anomaly(sample_df):
    """Verify Apple Store laptop purchase is flagged as a spike in Jan 2026."""
    anomalies_jan = detect_anomalies(sample_df, "2026-01")
    assert len(anomalies_jan) > 0

    spike = next((a for a in anomalies_jan if "APPLE STORE" in a["merchant"].upper() or a["amount"] > 50000.0), None)
    assert spike is not None
    assert spike["anomaly_type"] in ["spike", "new_merchant"]
    assert spike["severity"] == "high"


def test_detect_duplicate_anomaly(sample_df):
    """Verify Starbucks duplicate charge is flagged in Feb 2026."""
    anomalies_feb = detect_anomalies(sample_df, "2026-02")
    duplicates = [a for a in anomalies_feb if a["anomaly_type"] == "duplicate" and "STARBUCKS" in a["merchant"].upper()]
    assert len(duplicates) >= 1
    assert duplicates[0]["amount"] == 850.00


def test_detect_march_anomalies(sample_df):
    """Verify dining surge and large first-time merchant (IKEA) in March 2026."""
    anomalies_mar = detect_anomalies(sample_df, "2026-03")
    assert len(anomalies_mar) >= 2

    # Check for IKEA
    ikea = next((a for a in anomalies_mar if "IKEA" in a["merchant"].upper()), None)
    assert ikea is not None
    assert ikea["amount"] == 22500.00

    # Check for Dining surge or Oberoi banquet spike
    dining_flag = next((a for a in anomalies_mar if a["category"] == "Dining"), None)
    assert dining_flag is not None
