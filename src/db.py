"""FinPilot Database Module.

Provides SQLite helpers for persistent storage of transactions, budgets,
goals, and the merchant categorization cache.
"""

import os
import sqlite3
from pathlib import Path
from typing import Any, Dict, List, Optional
import pandas as pd
from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DB_PATH = str(PROJECT_ROOT / "finpilot.db")


def get_db_path(db_path: Optional[str] = None) -> str:
    """Return the database file path from parameter, st.secrets, or environment variable."""
    if db_path:
        return db_path

    env_path = os.getenv("DB_PATH")
    if env_path:
        return env_path

    try:
        import streamlit as st
        if hasattr(st, "secrets") and "DB_PATH" in st.secrets:
            return st.secrets["DB_PATH"]
    except Exception:
        pass

    return DEFAULT_DB_PATH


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
                deadline TEXT,
                type TEXT DEFAULT 'purchase'
            );
            """
        )

        # Safely ensure 'type' column exists if goals table was created earlier without it
        cursor.execute("PRAGMA table_info(goals)")
        cols = [col["name"] for col in cursor.fetchall()]
        if "type" not in cols:
            cursor.execute("ALTER TABLE goals ADD COLUMN type TEXT DEFAULT 'purchase'")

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

    Deduplicates against existing transactions to prevent double-counting on re-upload.

    Args:
        df (pd.DataFrame): DataFrame matching standard schema.
        db_path (Optional[str]): Database file path.
        if_exists (str): 'append' or 'replace'.

    Returns:
        int: Number of records saved / added.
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
    if if_exists == "append":
        try:
            existing_df = pd.read_sql_query("SELECT date, description, merchant, amount, type, category FROM transactions", conn)
        except Exception:
            existing_df = pd.DataFrame()

        if not existing_df.empty:
            combined = pd.concat([existing_df, df_to_save], ignore_index=True)
            deduped = combined.drop_duplicates(subset=["date", "description", "merchant", "amount", "type"]).reset_index(drop=True)
            new_added = len(deduped) - len(existing_df)
            deduped.to_sql("transactions", conn, if_exists="replace", index=False)
            conn.close()
            return new_added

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
        base_dir = Path(__file__).resolve().parent.parent
        csv_path = str(base_dir / "data" / "sample_transactions.csv")

    df = load_file(csv_path)
    saved_count = save_transactions(df, db_path=db_path, if_exists="replace")
    return saved_count


# ----------------------------------------------------------------------
# Budget CRUD Helpers
# ----------------------------------------------------------------------

def save_budget(category: str, monthly_limit: float, db_path: Optional[str] = None) -> None:
    """Insert or update monthly spending budget limit for a category."""
    init_db(db_path)
    conn = get_connection(db_path)
    with conn:
        cursor = conn.cursor()
        cursor.execute(
            """
            INSERT INTO budgets (category, monthly_limit)
            VALUES (?, ?)
            ON CONFLICT(category) DO UPDATE SET
                monthly_limit=excluded.monthly_limit
            """,
            (category.strip(), float(monthly_limit)),
        )
    conn.close()


def load_budgets(db_path: Optional[str] = None) -> Dict[str, float]:
    """Load all category budgets as a dictionary mapping {category: monthly_limit}."""
    init_db(db_path)
    conn = get_connection(db_path)
    cursor = conn.cursor()
    cursor.execute("SELECT category, monthly_limit FROM budgets ORDER BY category ASC")
    rows = cursor.fetchall()
    conn.close()
    return {row["category"]: float(row["monthly_limit"]) for row in rows}


# ----------------------------------------------------------------------
# Goal CRUD Helpers
# ----------------------------------------------------------------------

def save_goal(
    name: str,
    target_amount: float,
    current_amount: float = 0.0,
    deadline: Optional[str] = None,
    goal_type: str = "purchase",
    goal_id: Optional[int] = None,
    current_saved: Optional[float] = None,
    db_path: Optional[str] = None,
) -> int:
    """Insert or update a financial goal in SQLite and return the goal ID."""
    if current_saved is not None:
        current_amount = current_saved
    init_db(db_path)
    conn = get_connection(db_path)
    with conn:
        cursor = conn.cursor()
        if goal_id:
            cursor.execute(
                """
                UPDATE goals
                SET name = ?, target_amount = ?, current_amount = ?, deadline = ?, type = ?
                WHERE id = ?
                """,
                (name.strip(), float(target_amount), float(current_amount), deadline, goal_type, goal_id),
            )
            saved_id = goal_id
        else:
            cursor.execute(
                """
                INSERT INTO goals (name, target_amount, current_amount, deadline, type)
                VALUES (?, ?, ?, ?, ?)
                """,
                (name.strip(), float(target_amount), float(current_amount), deadline, goal_type),
            )
            saved_id = cursor.lastrowid
    conn.close()
    return saved_id


def load_goals(db_path: Optional[str] = None) -> List[Dict[str, Any]]:
    """Load all financial goals from SQLite."""
    init_db(db_path)
    conn = get_connection(db_path)
    cursor = conn.cursor()
    cursor.execute("SELECT id, name, target_amount, current_amount, deadline, type FROM goals ORDER BY id ASC")
    rows = cursor.fetchall()
    conn.close()

    goals = []
    for row in rows:
        goals.append({
            "id": row["id"],
            "name": row["name"],
            "target_amount": float(row["target_amount"]),
            "current_amount": float(row["current_amount"]),
            "current_saved": float(row["current_amount"]),
            "deadline": row["deadline"],
            "type": row["type"] or "purchase",
        })
    return goals


def delete_goal(goal_id: int, db_path: Optional[str] = None) -> bool:
    """Delete a financial goal by ID."""
    init_db(db_path)
    conn = get_connection(db_path)
    with conn:
        cursor = conn.cursor()
        cursor.execute("DELETE FROM goals WHERE id = ?", (goal_id,))
        deleted = cursor.rowcount > 0
    conn.close()
    return deleted
