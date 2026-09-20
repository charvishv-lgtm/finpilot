"""Tests for Data Ingestion and Normalization (src/ingest.py).

Verifies support for:
- Signed-amount CSV format
- Separate Debit / Credit column CSV format
- Bank statement column synonyms (Txn Date, Narration, Withdrawal, Deposit, etc.)
- Various date formats (DD/MM/YYYY, YYYY-MM-DD, DD-Mon-YYYY)
- Currency symbols (₹, $, commas, INR)
- Clean merchant extraction
- Duplicate row deduplication
- Error handling for invalid/missing columns
- Loading sample dataset into database
"""

import io
from pathlib import Path
import pytest
import pandas as pd

from src.ingest import clean_currency_str, extract_clean_merchant, load_file
from src.schema import REQUIRED_COLUMNS, validate_schema
from src.db import init_db, load_sample_data, load_transactions


def test_clean_currency_str():
    """Verify currency cleaning handles various formats."""
    assert clean_currency_str("₹ 1,500.50") == 1500.50
    assert clean_currency_str("INR 25,000") == 25000.0
    assert clean_currency_str("$49.99") == 49.99
    assert clean_currency_str(" -1,200.00 ") == -1200.0
    assert clean_currency_str("(500.00)") == -500.0
    assert clean_currency_str("") == 0.0
    assert clean_currency_str(None) == 0.0
    assert clean_currency_str(1250) == 1250.0


def test_extract_clean_merchant():
    """Verify merchant extraction removes UPI IDs, codes, and prefixes."""
    assert extract_clean_merchant("UPI/Netflix/123456789/netflix@upi") == "NETFLIX"
    assert extract_clean_merchant("POS 458921 SWIGGY BANGALORE IN") == "SWIGGY"
    assert extract_clean_merchant("NEFT-CR-AXISB000123-TECH CORP SALARY") == "TECH CORP SALARY"
    assert extract_clean_merchant("UPI-ZEPTO-zepto@okaxis-9876543210") == "ZEPTO"
    assert extract_clean_merchant("BILLDESK*AIRTEL BROADBAND 98765") == "AIRTEL BROADBAND"
    assert extract_clean_merchant("CULT FIT MONTHLY PASS") == "CULT FIT MONTHLY PASS"


def test_load_file_signed_amount():
    """Verify loading statement with a single signed amount column."""
    csv_data = io.StringIO(
        """Date,Description,Amount
2026-03-01,ACH CRED TECH CORP SALARY,85000.00
2026-03-05,UPI/RENT TO LANDLORD,-22000.00
2026-03-12,SWIGGY BANGALORE,-450.00
"""
    )
    df = load_file(csv_data)
    assert len(df) == 3
    assert list(df.columns) == REQUIRED_COLUMNS
    assert df.iloc[0]["type"] == "credit"
    assert df.iloc[0]["amount"] == 85000.00
    assert df.iloc[1]["type"] == "debit"
    assert df.iloc[1]["amount"] == 22000.00
    assert df.iloc[2]["type"] == "debit"
    assert df.iloc[2]["amount"] == 450.00

    is_valid, errors = validate_schema(df)
    assert is_valid, f"Schema validation failed: {errors}"


def test_load_file_debit_credit_columns():
    """Verify loading statement with separate Debit and Credit columns."""
    csv_data = io.StringIO(
        """Txn Date,Narration,Withdrawal,Deposit,Balance
01/03/2026,MONTHLY SALARY CREDIT,,85000.00,105000.00
05/03/2026,NETFLIX INDIA SUBSCRIPTION,499.00,,104501.00
10/03/2026,BESCOM ELECTRICITY BILL,2150.00,,102351.00
"""
    )
    df = load_file(csv_data)
    assert len(df) == 3
    assert list(df.columns) == REQUIRED_COLUMNS

    salary_row = df[df["merchant"].str.contains("SALARY")].iloc[0]
    assert salary_row["type"] == "credit"
    assert salary_row["amount"] == 85000.00

    netflix_row = df[df["merchant"].str.contains("NETFLIX")].iloc[0]
    assert netflix_row["type"] == "debit"
    assert netflix_row["amount"] == 499.00


def test_load_file_currency_symbols_and_commas():
    """Verify numbers with ₹, $, INR, and commas are cleaned properly."""
    csv_data = io.StringIO(
        """Date,Particulars,Debit Amount,Credit Amount
15-Jan-2026,APPLE STORE CROMA,"₹ 64,900.00",
01-Jan-2026,TECH SALARY,,"INR 85,000.00"
"""
    )
    df = load_file(csv_data)
    assert len(df) == 2
    assert df.iloc[0]["amount"] == 85000.00  # Sorted by date (Jan 01 first)
    assert df.iloc[1]["amount"] == 64900.00  # Jan 15 second


def test_load_file_multiple_date_formats():
    """Verify parsing varied date formats (DD/MM/YYYY, YYYY-MM-DD, DD-Mon-YYYY)."""
    csv_data = io.StringIO(
        """Date,Description,Amount,Type
15/01/2026,BLINKIT GROCERY,450.00,Debit
2026-02-14,STARBUCKS COFFEE,850.00,Debit
05-Mar-2026,AIRTEL BROADBAND,899.00,Debit
"""
    )
    df = load_file(csv_data)
    assert len(df) == 3
    assert pd.api.types.is_datetime64_any_dtype(df["date"])
    assert df["date"].dt.month.tolist() == [1, 2, 3]


def test_load_file_deduplication():
    """Verify exact duplicate rows are automatically dropped."""
    csv_data = io.StringIO(
        """Date,Description,Amount,Type
2026-03-01,STARBUCKS COFFEE,350.00,Debit
2026-03-01,STARBUCKS COFFEE,350.00,Debit
2026-03-02,UBER RIDE,250.00,Debit
"""
    )
    df = load_file(csv_data)
    assert len(df) == 2


def test_load_file_missing_columns_raises_error():
    """Verify helpful ValueError is raised when essential columns are missing."""
    csv_data = io.StringIO(
        """RandomCol1,RandomCol2
Val1,Val2
"""
    )
    with pytest.raises(ValueError) as exc_info:
        load_file(csv_data)
    assert "Could not map required bank statement columns" in str(exc_info.value)


def test_load_file_empty_file_raises_error():
    """Verify empty input raises ValueError."""
    csv_data = io.StringIO("")
    with pytest.raises(ValueError) as exc_info:
        load_file(csv_data)
    assert "empty" in str(exc_info.value).lower()


def test_sample_transactions_file_and_db_load(tmp_path):
    """Verify data/sample_transactions.csv exists, is valid schema, and loads into SQLite db."""
    sample_csv = Path(__file__).resolve().parent.parent / "data" / "sample_transactions.csv"
    assert sample_csv.exists(), "data/sample_transactions.csv does not exist."

    df = load_file(sample_csv)
    assert len(df) > 100
    is_valid, errors = validate_schema(df)
    assert is_valid, f"Sample data failed schema validation: {errors}"

    # Test loading into a temporary test database
    test_db = str(tmp_path / "test_finpilot.db")
    count = load_sample_data(csv_path=str(sample_csv), db_path=test_db)
    assert count == len(df)

    loaded_df = load_transactions(db_path=test_db)
    assert len(loaded_df) == len(df)
    assert list(loaded_df.columns) == REQUIRED_COLUMNS
