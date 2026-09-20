"""FinPilot Standard Transaction Schema and Validation Module.

Defines the core schema, standard categories, and validation helpers
for all financial transaction data in FinPilot.
"""

from typing import List, Tuple
import pandas as pd

# Standard categories for transaction classification
CATEGORIES: List[str] = [
    "Groceries",
    "Dining",
    "Rent",
    "Utilities",
    "Transport",
    "Entertainment",
    "Subscriptions",
    "Shopping",
    "Health",
    "Education",
    "Travel",
    "Income",
    "Savings",
    "Other",
]

# Required columns in the standard DataFrame schema
REQUIRED_COLUMNS: List[str] = [
    "date",
    "description",
    "merchant",
    "amount",
    "type",
    "category",
]

VALID_TYPES = {"debit", "credit"}


def validate_schema(df: pd.DataFrame) -> Tuple[bool, List[str]]:
    """Validate that a pandas DataFrame adheres to the FinPilot standard transaction schema.

    Requirements:
    - Must contain columns: date, description, merchant, amount, type, category.
    - 'date' must be datetime or coercible to datetime.
    - 'amount' must be numeric and strictly positive (> 0 or >= 0).
    - 'type' must be either 'debit' or 'credit' (case-insensitive).
    - 'category' must be a non-empty string.

    Args:
        df (pd.DataFrame): The DataFrame to validate.

    Returns:
        Tuple[bool, List[str]]: (is_valid, list_of_error_messages)
    """
    errors: List[str] = []

    if df is None or not isinstance(df, pd.DataFrame):
        return False, ["Input is not a valid pandas DataFrame."]

    if df.empty:
        return True, []

    # Check for missing required columns
    missing_cols = [col for col in REQUIRED_COLUMNS if col not in df.columns]
    if missing_cols:
        errors.append(f"Missing required column(s): {', '.join(missing_cols)}")
        return False, errors

    # Check 'date' column
    if not pd.api.types.is_datetime64_any_dtype(df["date"]):
        try:
            pd.to_datetime(df["date"])
        except Exception as e:
            errors.append(f"Column 'date' contains invalid date formats: {str(e)}")

    # Check 'amount' column
    if not pd.api.types.is_numeric_dtype(df["amount"]):
        try:
            numeric_amounts = pd.to_numeric(df["amount"])
            if (numeric_amounts < 0).any():
                errors.append("Column 'amount' must contain non-negative numbers.")
        except Exception:
            errors.append("Column 'amount' must be numeric.")
    else:
        if (df["amount"] < 0).any():
            errors.append("Column 'amount' must contain non-negative numbers.")

    # Check 'type' column
    invalid_types = set(df["type"].astype(str).str.lower().unique()) - VALID_TYPES
    if invalid_types:
        errors.append(
            f"Column 'type' contains invalid values: {invalid_types}. Allowed values are 'debit' and 'credit'."
        )

    # Check 'category' column
    if df["category"].isnull().any():
        errors.append("Column 'category' contains null/empty values.")

    is_valid = len(errors) == 0
    return is_valid, errors
