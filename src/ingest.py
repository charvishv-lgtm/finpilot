"""FinPilot Data Ingestion and Normalization Module.

Parses CSV and Excel bank/expense statements, normalizes them to the standard schema,
extracts cleaned merchant names, cleans amounts, handles varying date formats,
and deduplicates rows.
"""

import io
import re
import logging
from pathlib import Path
from typing import Any, List, Optional, Union
import pandas as pd
from pandas.errors import EmptyDataError

from src.schema import REQUIRED_COLUMNS, validate_schema

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Synonyms for column detection (lowercase)
DATE_SYNONYMS = [
    "date",
    "txn date",
    "transaction date",
    "trans date",
    "value date",
    "posting date",
    "txndate",
    "trans_date",
    "txn_date",
    "booking date",
]

DESC_SYNONYMS = [
    "description",
    "narration",
    "details",
    "particulars",
    "transaction remarks",
    "remarks",
    "memo",
    "transaction details",
    "desc",
    "transaction description",
    "payee",
]

DEBIT_SYNONYMS = [
    "debit",
    "withdrawal",
    "withdrawals",
    "dr",
    "debit amount",
    "withdrawal amount",
    "debit (inr)",
    "debit amount (inr)",
    "spent",
    "paid out",
]

CREDIT_SYNONYMS = [
    "credit",
    "deposit",
    "deposits",
    "cr",
    "credit amount",
    "deposit amount",
    "credit (inr)",
    "credit amount (inr)",
    "received",
    "paid in",
]

AMOUNT_SYNONYMS = [
    "amount",
    "txn amount",
    "transaction amount",
    "net amount",
    "amount (inr)",
    "amount (rs)",
    "total",
]

TYPE_SYNONYMS = [
    "type",
    "txn type",
    "transaction type",
    "dr/cr",
    "cr/dr",
    "dr_cr",
    "cr_dr",
    "trans_type",
]

CATEGORY_SYNONYMS = [
    "category",
    "expense category",
    "tag",
    "category name",
]

MERCHANT_SYNONYMS = [
    "merchant",
    "merchant name",
    "vendor",
    "store",
    "shop",
]


def clean_currency_str(val: Any) -> float:
    """Convert currency string (with ₹, $, commas, spaces) or number to a clean float."""
    if pd.isna(val) or val is None or val == "":
        return 0.0
    if isinstance(val, (int, float)):
        return float(val)
    val_str = str(val).strip()
    if not val_str:
        return 0.0
    # Remove currency symbols, commas, and currency codes
    cleaned = re.sub(r"[₹$€£\s,]|(INR|Rs\.?|USD|EUR)", "", val_str, flags=re.IGNORECASE)
    # Check for trailing or leading minus / parenthesis
    if cleaned.startswith("(") and cleaned.endswith(")"):
        cleaned = "-" + cleaned[1:-1]
    try:
        return float(cleaned)
    except ValueError:
        return 0.0


def extract_clean_merchant(description: str) -> str:
    """Extract a clean, standardized merchant name from a raw transaction description.

    Removes UPI IDs, reference codes, payment gateway prefixes, bank prefixes,
    digits, and excess punctuation.
    """
    if not description or pd.isna(description):
        return "UNKNOWN"

    desc = str(description).strip().upper()

    # 1. Remove common banking / payment gateway prefixes
    prefix_pattern = r"^(UPI[-/]|IMPS[-/]|NEFT[-/]|RTGS[-/]|POS\s+|ACH\s+|ACH\s+CRED\s+|NACH/|INB/|E-COMM/|DEBIT CARD[- ]|BILLDESK\*|RAZORPAY\*|PAYTM\*|CC[- ]|ATM[- ]WDL[- ]|PURCHASE[- ])"
    desc = re.sub(prefix_pattern, "", desc, flags=re.IGNORECASE).strip()

    # 2. Remove UPI VPA handles (@okaxis, @upi, etc.)
    desc = re.sub(r"@[A-Za-z0-9_.]+", "", desc)

    # 3. Split on common separators (/ - _) to extract merchant segment
    parts = re.split(r"[/_-]", desc)
    if len(parts) > 1:
        # Filter out purely numeric, short tokens, or bank noise words
        meaningful = [
            p.strip()
            for p in parts
            if len(p.strip()) > 2
            and not p.strip().isdigit()
            and not any(p.strip().upper().startswith(pfx) for pfx in ["AXISB", "HDFC", "SBIN", "ICIC", "UTIB"])
            and p.strip().upper() not in {"CR", "DR", "REF", "TXN", "TRANS", "PAY", "INB", "NEFT", "IMPS", "UPI", "ACH", "CRED", "DEBIT"}
        ]
        if meaningful:
            desc = meaningful[0] if not meaningful[0].isdigit() else meaningful[-1]

    # 4. Remove alphanumeric reference codes that mix digits and letters (e.g. AXISB000123, TXN987213, POS482910)
    desc = re.sub(r"\b(?=[A-Z0-9]*\d)(?=[A-Z0-9]*[A-Z])[A-Z0-9]{6,}\b", "", desc)
    # Remove pure digit strings with 4 or more digits
    desc = re.sub(r"\b\d{4,}\b", "", desc)

    # 5. Remove city, country (IN), and legal entity tokens only as standalone words
    desc = re.sub(r"\b(PVT|LTD|PRIVATE|LIMITED|INDIA|ONLINE|BANGALORE|MUMBAI|DELHI|HYDERABAD|IN)\b", "", desc, flags=re.IGNORECASE)

    # 6. Remove non-alphanumeric punctuation except space and ampersand
    desc = re.sub(r"[^A-Za-z0-9\s&]", " ", desc)

    # 7. Collapse spaces
    clean_name = re.sub(r"\s+", " ", desc).strip()

    return clean_name if len(clean_name) >= 2 else "OTHER"


def _find_column(df_columns: List[str], synonyms: List[str]) -> Optional[str]:
    """Find matching column name from a list of synonyms."""
    col_map = {col.strip().lower(): col for col in df_columns}
    # 1. Exact match (case-insensitive)
    for syn in synonyms:
        if syn.lower() in col_map:
            return col_map[syn.lower()]

    # 2. Word boundary match
    for syn in synonyms:
        pattern = r"\b" + re.escape(syn.lower()) + r"\b"
        for low_col, orig_col in col_map.items():
            if re.search(pattern, low_col) and "balance" not in low_col:
                return orig_col

    return None


def parse_date_series(series: pd.Series) -> pd.Series:
    """Parse date series supporting multiple common formats (YYYY-MM-DD, DD/MM/YYYY, DD-Mon-YYYY)."""
    # 1. First check if all values match standard ISO format YYYY-MM-DD
    try:
        parsed = pd.to_datetime(series, format="%Y-%m-%d", errors="coerce")
        if parsed.notna().sum() == len(series):
            return parsed
    except Exception:
        pass

    # 2. Check explicit non-ambiguous formats
    for fmt in ("%d/%m/%Y", "%d-%m-%Y", "%d-%b-%Y", "%d-%B-%Y", "%m/%d/%Y", "%Y/%m/%d"):
        try:
            parsed = pd.to_datetime(series, format=fmt, errors="coerce")
            if parsed.notna().sum() == len(series):
                return parsed
        except Exception:
            continue

    # 3. Try generic mixed date parsing
    try:
        parsed = pd.to_datetime(series, format="mixed", errors="coerce")
        if parsed.notna().sum() == len(series):
            return parsed
    except Exception:
        pass

    # 4. Row by row fallback
    parsed_list = []
    for val in series:
        if pd.isna(val):
            parsed_list.append(pd.NaT)
            continue
        val_str = str(val).strip()
        dt_parsed = pd.NaT
        for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%d-%b-%Y", "%d-%B-%Y", "%m/%d/%Y", "%Y/%m/%d"):
            try:
                dt_parsed = pd.to_datetime(val_str, format=fmt)
                break
            except Exception:
                continue
        if pd.isna(dt_parsed):
            try:
                dt_parsed = pd.to_datetime(val_str, dayfirst=True)
            except Exception:
                dt_parsed = pd.NaT
        parsed_list.append(dt_parsed)
    return pd.Series(parsed_list, index=series.index)


def load_file(file_or_path: Union[str, Path, io.BytesIO, io.StringIO, Any]) -> pd.DataFrame:
    """Load and normalize transaction data from CSV or Excel file.

    Maps bank column names, cleans currency amounts, standardizes transaction types,
    extracts clean merchant names, parses dates, removes exact duplicates,
    and validates against the standard FinPilot schema.

    Args:
        file_or_path: File path string, pathlib.Path, or file-like object (e.g. UploadedFile).

    Returns:
        pd.DataFrame: Normalized DataFrame matching FinPilot standard schema:
            ['date', 'description', 'merchant', 'amount', 'type', 'category']

    Raises:
        ValueError: If file is unreadable, empty, or missing required columns.
    """
    if file_or_path is None:
        raise ValueError("No file or file path provided.")

    # 1. Read file into raw DataFrame
    def _try_read_csv(target) -> pd.DataFrame:
        encodings = ["utf-8", "utf-8-sig", "latin1", "cp1252", "iso-8859-1"]
        last_err = None
        for enc in encodings:
            try:
                if hasattr(target, "seek"):
                    target.seek(0)
                return pd.read_csv(target, encoding=enc)
            except UnicodeDecodeError as ue:
                last_err = ue
                continue
            except EmptyDataError:
                raise ValueError("The uploaded statement file is empty.")
            except Exception as ex:
                last_err = ex
                continue
        raise ValueError(f"Unable to read statement file: {str(last_err)}")

    try:
        if isinstance(file_or_path, (str, Path)):
            path_str = str(file_or_path).lower()
            if path_str.endswith(".xlsx") or path_str.endswith(".xls"):
                raw_df = pd.read_excel(file_or_path)
            else:
                raw_df = _try_read_csv(file_or_path)
        else:
            # File-like object (BytesIO, UploadedFile, StringIO)
            file_name = getattr(file_or_path, "name", "").lower()
            if file_name.endswith(".xlsx") or file_name.endswith(".xls"):
                raw_df = pd.read_excel(file_or_path)
            else:
                try:
                    raw_df = _try_read_csv(file_or_path)
                except ValueError as ve:
                    if "empty" in str(ve).lower():
                        raise
                    if hasattr(file_or_path, "seek"):
                        file_or_path.seek(0)
                    try:
                        raw_df = pd.read_excel(file_or_path)
                    except Exception:
                        raise ve
    except ValueError:
        raise
    except Exception as e:
        raise ValueError(f"Unable to read statement file: {str(e)}")

    if raw_df is None or raw_df.empty:
        raise ValueError("The uploaded statement file is empty.")

    # Drop completely empty rows and columns
    raw_df = raw_df.dropna(how="all").dropna(axis=1, how="all").reset_index(drop=True)

    if raw_df.empty:
        raise ValueError("The uploaded statement contains no valid data rows.")

    columns = [str(c).strip() for c in raw_df.columns]
    raw_df.columns = columns

    # 2. Identify required columns
    date_col = _find_column(columns, DATE_SYNONYMS)
    desc_col = _find_column(columns, DESC_SYNONYMS)
    debit_col = _find_column(columns, DEBIT_SYNONYMS)
    credit_col = _find_column(columns, CREDIT_SYNONYMS)
    amount_col = _find_column(columns, AMOUNT_SYNONYMS)
    type_col = _find_column(columns, TYPE_SYNONYMS)
    cat_col = _find_column(columns, CATEGORY_SYNONYMS)
    merchant_col = _find_column(columns, MERCHANT_SYNONYMS)

    missing_info = []
    if not date_col:
        missing_info.append("Transaction Date (e.g. 'Date', 'Txn Date')")
    if not desc_col:
        missing_info.append("Description (e.g. 'Description', 'Narration', 'Particulars')")
    if not amount_col and not (debit_col or credit_col):
        missing_info.append("Amount or Debit/Credit columns")

    if missing_info:
        available = ", ".join([f"'{c}'" for c in columns])
        raise ValueError(
            f"Could not map required bank statement columns. Missing: {'; '.join(missing_info)}. "
            f"Found columns in file: [{available}]."
        )

    # 3. Process Date
    dates = parse_date_series(raw_df[date_col]).reset_index(drop=True)

    # 4. Process Description
    descriptions = raw_df[desc_col].fillna("").astype(str).str.strip().reset_index(drop=True)

    # 5. Process Merchant
    if merchant_col:
        merchants = raw_df[merchant_col].fillna("").astype(str).str.strip()
        merchants = merchants.apply(lambda m: extract_clean_merchant(m) if m else "OTHER").reset_index(drop=True)
    else:
        merchants = descriptions.apply(extract_clean_merchant).reset_index(drop=True)

    # 6. Process Category
    if cat_col:
        categories = raw_df[cat_col].fillna("Other").astype(str).str.strip()
        categories = categories.apply(lambda c: c if c else "Other").reset_index(drop=True)
    else:
        categories = pd.Series(["Other"] * len(raw_df))

    # 7. Process Amounts and Types
    final_amounts: List[float] = []
    final_types: List[str] = []
    valid_mask: List[bool] = [bool(pd.notna(d) and d is not pd.NaT) for d in dates]

    if debit_col or credit_col:
        # Separate Debit & Credit columns
        debit_vals = raw_df[debit_col].apply(clean_currency_str) if debit_col else pd.Series(0.0, index=raw_df.index)
        credit_vals = raw_df[credit_col].apply(clean_currency_str) if credit_col else pd.Series(0.0, index=raw_df.index)

        for i in range(len(raw_df)):
            deb = abs(debit_vals.iloc[i])
            crd = abs(credit_vals.iloc[i])
            if deb > 0:
                final_amounts.append(deb)
                final_types.append("debit")
            elif crd > 0:
                final_amounts.append(crd)
                final_types.append("credit")
            else:
                valid_mask[i] = False
                final_amounts.append(0.0)
                final_types.append("debit")

    elif amount_col:
        # Single Amount column
        amt_vals = raw_df[amount_col].apply(clean_currency_str)

        if type_col:
            # Type column indicates debit or credit
            type_raw = raw_df[type_col].fillna("").astype(str).str.lower().str.strip()
            for i in range(len(raw_df)):
                val = amt_vals.iloc[i]
                t_str = type_raw.iloc[i]
                amt = abs(val)
                if amt == 0:
                    valid_mask[i] = False
                if "cr" in t_str or "credit" in t_str or "deposit" in t_str:
                    t = "credit"
                else:
                    t = "debit"
                final_amounts.append(amt)
                final_types.append(t)
        else:
            # Signed amounts: negative -> debit, positive -> credit
            has_negative = (amt_vals < 0).any()
            for i in range(len(raw_df)):
                val = amt_vals.iloc[i]
                amt = abs(val)
                if amt == 0:
                    valid_mask[i] = False
                if has_negative:
                    t = "debit" if val < 0 else "credit"
                else:
                    t = "debit"
                final_amounts.append(amt)
                final_types.append(t)

    # 8. Assemble normalized DataFrame
    normalized_df = pd.DataFrame(
        {
            "date": dates,
            "description": descriptions,
            "merchant": merchants,
            "amount": final_amounts,
            "type": final_types,
            "category": categories,
        }
    )

    # Filter out invalid rows (invalid dates, 0 amounts)
    normalized_df = normalized_df[valid_mask].copy().reset_index(drop=True)

    if normalized_df.empty:
        raise ValueError("No valid transactions found after parsing.")

    # 9. Deduplicate exact matching rows
    initial_count = len(normalized_df)
    normalized_df = normalized_df.drop_duplicates(
        subset=["date", "description", "merchant", "amount", "type"], keep="first"
    ).reset_index(drop=True)
    dropped_count = initial_count - len(normalized_df)
    if dropped_count > 0:
        logger.info("Dropped %d exact duplicate transaction row(s).", dropped_count)

    # 10. Sort by date ascending
    normalized_df = normalized_df.sort_values(by="date", ascending=True).reset_index(drop=True)

    # 11. Validate against schema
    is_valid, errors = validate_schema(normalized_df)
    if not is_valid:
        raise ValueError(f"Normalized data failed schema validation: {'; '.join(errors)}")

    return normalized_df[REQUIRED_COLUMNS]
