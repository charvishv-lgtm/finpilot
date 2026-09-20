"""FinPilot Categorization Module.

Hybrid categorization pipeline:
1. User overrides and SQLite cache (`merchant_category_cache`)
2. Deterministic keyword and merchant rules dictionary
3. Batched LLM fallback for unknown merchants with strict JSON output
4. Persistence of new merchant categories into SQLite cache
"""

import json
import logging
import sqlite3
from typing import Any, Dict, List, Optional
import pandas as pd

from src.db import get_connection, init_db
from src.schema import CATEGORIES

logger = logging.getLogger(__name__)

# Deterministic keyword-to-category mapping
KEYWORD_RULES: Dict[str, str] = {
    # Income
    "SALARY": "Income",
    "TECH CORP": "Income",
    "PAYROLL": "Income",
    "DIVIDEND": "Income",
    "INTEREST CREDITED": "Income",
    # Rent
    "RENT": "Rent",
    "LANDLORD": "Rent",
    "HOUSE RENT": "Rent",
    # Utilities
    "BESCOM": "Utilities",
    "ELECTRICITY": "Utilities",
    "AIRTEL BROADBAND": "Utilities",
    "AIRTEL": "Utilities",
    "JIO MOBILE": "Utilities",
    "JIO": "Utilities",
    "TATA POWER": "Utilities",
    "WATER BILL": "Utilities",
    "GAS BILL": "Utilities",
    # Subscriptions
    "NETFLIX": "Subscriptions",
    "SPOTIFY": "Subscriptions",
    "YOUTUBE PREMIUM": "Subscriptions",
    "GOOGLE ONE": "Subscriptions",
    "ICLOUD": "Subscriptions",
    "HOTSTAR": "Subscriptions",
    "DISNEY": "Subscriptions",
    "PRIME VIDEO": "Subscriptions",
    "AMAZON PRIME": "Subscriptions",
    "APPLE.COM/BILL": "Subscriptions",
    # Health & Fitness
    "CULT FIT": "Health",
    "CULTFIT": "Health",
    "GYM": "Health",
    "APOLLO PHARMACY": "Health",
    "APOLLO": "Health",
    "1MG": "Health",
    "MEDPLUS": "Health",
    "HOSPITAL": "Health",
    "CLINIC": "Health",
    "FITNESS": "Health",
    # Groceries
    "COUNTRY DELIGHT": "Groceries",
    "BLINKIT": "Groceries",
    "ZEPTO": "Groceries",
    "SWIGGY INSTAMART": "Groceries",
    "INSTAMART": "Groceries",
    "BIGBASKET": "Groceries",
    "DMART": "Groceries",
    "NATURES BASKET": "Groceries",
    "SUPERMARKET": "Groceries",
    "GROCERY": "Groceries",
    "SPENCERS": "Groceries",
    "MILK": "Groceries",
    # Dining
    "SWIGGY": "Dining",
    "ZOMATO": "Dining",
    "STARBUCKS": "Dining",
    "THIRD WAVE COFFEE": "Dining",
    "TOIT BREWPUB": "Dining",
    "TOIT": "Dining",
    "CHAI POINT": "Dining",
    "THE OBEROI": "Dining",
    "FARZI CAFE": "Dining",
    "CAFE": "Dining",
    "RESTAURANT": "Dining",
    "MCDONALDS": "Dining",
    "DOMINOS": "Dining",
    "BURGER KING": "Dining",
    "PIZZA": "Dining",
    # Transport
    "UBER": "Transport",
    "OLA": "Transport",
    "HP PETROL": "Transport",
    "NAMMA METRO": "Transport",
    "METRO": "Transport",
    "PETROL": "Transport",
    "FUEL": "Transport",
    "SHELL": "Transport",
    "INDIAN OIL": "Transport",
    "BPCL": "Transport",
    "RAPIDO": "Transport",
    # Shopping
    "AMAZON": "Shopping",
    "FLIPKART": "Shopping",
    "MYNTRA": "Shopping",
    "UNIQLO": "Shopping",
    "APPLE STORE CROMA": "Shopping",
    "APPLE STORE": "Shopping",
    "CROMA": "Shopping",
    "IKEA FURNISHINGS": "Shopping",
    "IKEA": "Shopping",
    "ZARA": "Shopping",
    "H&M": "Shopping",
    "RELIANCE DIGITAL": "Shopping",
    # Entertainment
    "BOOKMYSHOW": "Entertainment",
    "PVR CINEMAS": "Entertainment",
    "PVR": "Entertainment",
    "INOX": "Entertainment",
    "CINEMA": "Entertainment",
    "MOVIES": "Entertainment",
    # Education
    "COURSERA": "Education",
    "UDEMY": "Education",
    "KINDLE": "Education",
    # Travel
    "MAKEMYTRIP": "Travel",
    "IRCTC": "Travel",
    "INDIGO": "Travel",
    "AIR INDIA": "Travel",
    "AGODA": "Travel",
    # Savings & Investments
    "ZERODHA": "Savings",
    "GROWW": "Savings",
    "MUTUAL FUND": "Savings",
    "SIP": "Savings",
}


def get_cached_categories(db_path: Optional[str] = None) -> Dict[str, str]:
    """Load all cached merchant classifications from SQLite."""
    init_db(db_path)
    conn = get_connection(db_path)
    cache = {}
    try:
        cursor = conn.cursor()
        cursor.execute("SELECT merchant, category FROM merchant_category_cache")
        for row in cursor.fetchall():
            cache[row["merchant"].upper().strip()] = row["category"]
    except Exception as e:
        logger.warning("Failed to load category cache: %s", str(e))
    finally:
        conn.close()
    return cache


def save_cached_categories(mapping: Dict[str, str], db_path: Optional[str] = None) -> None:
    """Save newly classified merchants into SQLite cache."""
    if not mapping:
        return
    init_db(db_path)
    conn = get_connection(db_path)
    try:
        with conn:
            cursor = conn.cursor()
            for merchant, category in mapping.items():
                cursor.execute(
                    """
                    INSERT INTO merchant_category_cache (merchant, category, updated_at)
                    VALUES (?, ?, CURRENT_TIMESTAMP)
                    ON CONFLICT(merchant) DO UPDATE SET
                        category=excluded.category,
                        updated_at=CURRENT_TIMESTAMP
                    """,
                    (merchant.upper().strip(), category),
                )
    except Exception as e:
        logger.warning("Failed to save category cache: %s", str(e))
    finally:
        conn.close()


def override_category(merchant: str, category: str, db_path: Optional[str] = None) -> None:
    """Persist a user override for a merchant and update historical transactions.

    Args:
        merchant (str): Merchant name to override.
        category (str): Valid category from schema.CATEGORIES.
        db_path (Optional[str]): SQLite database file path.
    """
    clean_merchant = merchant.upper().strip()
    if category not in CATEGORIES:
        category = "Other"

    # 1. Update SQLite cache
    save_cached_categories({clean_merchant: category}, db_path=db_path)

    # 2. Update existing transactions with this merchant
    init_db(db_path)
    conn = get_connection(db_path)
    try:
        with conn:
            cursor = conn.cursor()
            cursor.execute(
                "UPDATE transactions SET category = ? WHERE UPPER(merchant) = ?",
                (category, clean_merchant),
            )
    except Exception as e:
        logger.warning("Failed to update transactions table for override: %s", str(e))
    finally:
        conn.close()


def match_keyword_rule(merchant_or_desc: str) -> Optional[str]:
    """Match a merchant name or description against deterministic keyword rules."""
    text = str(merchant_or_desc).upper().strip()
    # 1. Exact match in keyword rules
    if text in KEYWORD_RULES:
        return KEYWORD_RULES[text]

    # 2. Substring matching (longest keyword first)
    for kw in sorted(KEYWORD_RULES.keys(), key=len, reverse=True):
        if kw in text:
            return KEYWORD_RULES[kw]

    return None


def categorize_with_llm(merchants: List[str]) -> Dict[str, str]:
    """Classify a batch of unknown merchants using the LLM.

    Falls back gracefully to 'Other' on any error.
    """
    if not merchants:
        return {}

    from src.llm import LLMError, ask

    prompt = f"""You are a financial transaction categorization assistant.
Categorize each merchant below into EXACTLY ONE of the following valid categories:
{json.dumps(CATEGORIES)}

Merchants to categorize:
{json.dumps(merchants)}

Return ONLY a valid JSON object where keys are the merchant names exactly as given and values are the chosen category.
Example:
{{"UNKNOWN CAFE": "Dining", "LOCAL SHOP": "Shopping"}}
"""
    system_prompt = "You are a financial categorization system. You only output valid JSON with exact categories from the provided list."

    try:
        response_text = ask(prompt=prompt, system=system_prompt, json_mode=True)
        # Parse JSON
        # Clean potential markdown wrapping
        cleaned = response_text.strip()
        if cleaned.startswith("```json"):
            cleaned = cleaned[7:]
        if cleaned.startswith("```"):
            cleaned = cleaned[3:]
        if cleaned.endswith("```"):
            cleaned = cleaned[:-3]
        parsed = json.loads(cleaned.strip())

        result: Dict[str, str] = {}
        for m in merchants:
            cat = parsed.get(m, "Other")
            result[m] = cat if cat in CATEGORIES else "Other"
        return result
    except Exception as e:
        logger.warning("LLM categorization failed, falling back to 'Other': %s", str(e))
        return {m: "Other" for m in merchants}


def categorize(df: pd.DataFrame, db_path: Optional[str] = None) -> pd.DataFrame:
    """Categorize a DataFrame of transactions using cache, deterministic rules, and LLM fallback.

    Args:
        df (pd.DataFrame): DataFrame matching standard schema.
        db_path (Optional[str]): Optional SQLite DB path for caching.

    Returns:
        pd.DataFrame: DataFrame with the 'category' column updated.
    """
    if df is None or df.empty:
        return df

    categorized_df = df.copy()
    cache = get_cached_categories(db_path)
    new_cache_entries: Dict[str, str] = {}
    unknown_merchants: List[str] = []

    final_categories: List[str] = []

    for _, row in categorized_df.iterrows():
        merchant = str(row.get("merchant", "")).upper().strip()
        desc = str(row.get("description", "")).upper().strip()
        existing_cat = str(row.get("category", "")).strip()

        # If already categorized (and not "Other" / empty), keep or verify
        if existing_cat and existing_cat in CATEGORIES and existing_cat != "Other":
            final_categories.append(existing_cat)
            continue

        # 1. Check SQLite Cache
        if merchant in cache:
            final_categories.append(cache[merchant])
            continue

        # 2. Check Keyword Rules on Merchant and Description
        matched_cat = match_keyword_rule(merchant) or match_keyword_rule(desc)
        if matched_cat:
            final_categories.append(matched_cat)
            new_cache_entries[merchant] = matched_cat
            cache[merchant] = matched_cat
            continue

        # 3. Mark for LLM batching
        if merchant not in unknown_merchants and merchant != "UNKNOWN" and merchant != "OTHER":
            unknown_merchants.append(merchant)
        final_categories.append("PENDING_LLM")

    # If any merchants need LLM categorization
    if unknown_merchants:
        llm_results = categorize_with_llm(unknown_merchants)
        new_cache_entries.update(llm_results)
        cache.update(llm_results)

        # Fill pending categories
        resolved_categories = []
        for i, cat in enumerate(final_categories):
            if cat == "PENDING_LLM":
                merchant = str(categorized_df.iloc[i].get("merchant", "")).upper().strip()
                resolved_categories.append(cache.get(merchant, "Other"))
            else:
                resolved_categories.append(cat)
        final_categories = resolved_categories
    else:
        final_categories = [c if c != "PENDING_LLM" else "Other" for c in final_categories]

    categorized_df["category"] = final_categories

    # Persist new cache entries
    if new_cache_entries:
        save_cached_categories(new_cache_entries, db_path)

    return categorized_df
