"""FinPilot Database Module.

Provides SQLite helpers for persistent storage of transactions, budgets,
goals, and the merchant categorization cache.
"""

import os
import sqlite3
from pathlib import Path
from typing import Optional
import pandas as pd
from dotenv import load_dotenv

load_dotenv()

DEFAULT_DB_PATH = os.getenv("DB_PATH", "finpilot.db")


def get_db_path(db_path: Optional[str] = None) -> str:
    """Return the database file path from parameter or environment variable."""
    return db_path or os.getenv("DB_PATH", DEFAULT_DB_PATH)


def get_connection(db_path: Optional[str] = None) -> sqlite3.Connection:
    """Get a SQLite database connection with row factory enabled."""
    path = get_db_path(db_path)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    return conn


def init_db(db_path: Optional[str] = None) -> None:
    """Initialize database tables for transactions, budgets, goals, and category cache."""
    conn = get_connection(db_path)
    with conn:
        cursor = conn.cursor()

        # 1. Transactions table
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS transactions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                date TEXT NOT NULL,
                description TEXT NOT NULL,
                merchant TEXT NOT NULL,
                amount REAL NOT NULL,
                type TEXT NOT NULL,
                category TEXT NOT NULL
            );
            """
        )

        # 2. Budgets table
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS budgets (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                category TEXT NOT NULL UNIQUE,
                monthly_limit REAL NOT NULL
            );
            """
        )

        # 3. Goals table
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS goals (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                target_amount REAL NOT NULL,
                current_amount REAL NOT NULL DEFAULT 0.0,
                deadline TEXT
            );
            """
        )

        # 4. Merchant category cache table
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS merchant_category_cache (
                merchant TEXT PRIMARY KEY,
                category TEXT NOT NULL,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
            """
        )
    conn.close()


def save_transactions(df: pd.DataFrame, db_path: Optional[str] = None, if_exists: str = "append") -> int:
    """Save a transactions DataFrame to the SQLite database.

    Args:
        df (pd.DataFrame): DataFrame matching standard schema.
        db_path (Optional[str]): Database file path.
        if_exists (str): 'append' or 'replace'.

    Returns:
        int: Number of records saved.
    """
    if df.empty:
        return 0

    init_db(db_path)
    df_to_save = df.copy()

    # Format date as ISO string
    if pd.api.types.is_datetime64_any_dtype(df_to_save["date"]):
        df_to_save["date"] = df_to_save["date"].dt.strftime("%Y-%m-%d")
    else:
        df_to_save["date"] = df_to_save["date"].astype(str)

    columns = ["date", "description", "merchant", "amount", "type", "category"]
    df_to_save = df_to_save[columns]

    conn = get_connection(db_path)
    df_to_save.to_sql("transactions", conn, if_exists=if_exists, index=False)
    conn.close()
    return len(df_to_save)


def load_transactions(db_path: Optional[str] = None) -> pd.DataFrame:
    """Load all transactions from SQLite database into a pandas DataFrame.

    Returns:
        pd.DataFrame: Transactions with 'date' parsed to datetime.
    """
    init_db(db_path)
    conn = get_connection(db_path)
    query = "SELECT date, description, merchant, amount, type, category FROM transactions ORDER BY date ASC"
    df = pd.read_sql_query(query, conn)
    conn.close()

    if not df.empty:
        df["date"] = pd.to_datetime(df["date"])
        df["amount"] = df["amount"].astype(float)

    return df


def load_sample_data(csv_path: Optional[str] = None, db_path: Optional[str] = None) -> int:
    """Load sample transactions from CSV into the SQLite database.

    Args:
        csv_path (Optional[str]): Path to sample_transactions.csv.
        db_path (Optional[str]): Database file path.

    Returns:
        int: Number of transactions loaded.
    """
    from src.ingest import load_file

    if csv_path is None:
        # Default to data/sample_transactions.csv relative to project root
        base_dir = Path(__file__).resolve().parent.parent
        csv_path = str(base_dir / "data" / "sample_transactions.csv")

    df = load_file(csv_path)
    # Replace existing transactions when loading sample data
    saved_count = save_transactions(df, db_path=db_path, if_exists="replace")
    return saved_count
