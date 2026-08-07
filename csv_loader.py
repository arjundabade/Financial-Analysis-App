"""Reads a bank CSV and turns it into a clean, validated transactions table."""

import re

import pandas as pd

# Different banks name their columns differently. We accept any of these
# spellings and map them to our own standard names (date, merchant, amount, category).
COLUMN_ALIASES = {
    "date": ["date", "transaction date", "posting date"],
    "merchant": ["merchant", "description", "name", "payee"],
    "amount": ["amount", "transaction amount"],
    "category": ["category", "type"],
}

# Bank statements prefix merchant names with the payment processor
# (Toast, Square, PayPal, etc). These aren't useful to a user, so we strip them.
_PREFIX_PATTERN = re.compile(r"^(TST\*|SQ\s*\*|PAYPAL\s*\*|PY\s*\*|IN\s*\*|WWW\.)\s*", re.IGNORECASE)
_DOMAIN_SUFFIX_PATTERN = re.compile(r"\.(COM|NET|ORG|IO|CO|US|BIZ)\b.*$", re.IGNORECASE)
_TRAILING_CODE_PATTERN = re.compile(r"[\s#*-]*\d{3,}\s*$")
_WHITESPACE_PATTERN = re.compile(r"\s+")


class CSVValidationError(Exception):
    """Raised when the uploaded file isn't a usable transactions CSV."""


def _find_column(df_columns, aliases):
    """Return the first column name in df_columns that matches one of the aliases."""
    for col in df_columns:
        if col.strip().lower() in aliases:
            return col
    return None


def clean_merchant_name(raw: str) -> str:
    """Turn a messy bank statement merchant string into a readable name.

    Examples:
        "TST*MYLAPORE - W"  -> "Mylapore"
        "kakobuy.com"       -> "Kakobuy"
        "SQ *BLUE BOTTLE"   -> "Blue Bottle"
    """
    name = str(raw).strip()
    name = _PREFIX_PATTERN.sub("", name)
    name = name.split(" - ")[0]  # drop trailing " - location/store" suffixes
    name = _DOMAIN_SUFFIX_PATTERN.sub("", name)
    name = _TRAILING_CODE_PATTERN.sub("", name)
    name = name.replace("*", " ")
    name = _WHITESPACE_PATTERN.sub(" ", name).strip()
    return name.title() if name else str(raw).strip()


def load_transactions(uploaded_file) -> pd.DataFrame:
    """Read an uploaded CSV file and return a DataFrame with columns:
    date, merchant, amount, category.

    Raises CSVValidationError with a user-friendly message if the file
    can't be read or is missing required columns.
    """
    try:
        df = pd.read_csv(uploaded_file)
    except Exception:
        raise CSVValidationError("That file couldn't be read as a CSV. Please check the format.")

    if df.empty:
        raise CSVValidationError("This CSV file is empty.")

    # Find each required column by checking its aliases.
    column_map = {}
    missing = []
    for standard_name, aliases in COLUMN_ALIASES.items():
        found = _find_column(df.columns, aliases)
        if found:
            column_map[found] = standard_name
        elif standard_name != "category":  # category is optional
            missing.append(standard_name)

    if missing:
        raise CSVValidationError(
            f"This CSV is missing required column(s): {', '.join(missing)}. "
            f"Expected something like Date, Merchant, and Amount."
        )

    df = df.rename(columns=column_map)

    # Keep only the columns we care about, in a consistent order.
    keep_cols = ["date", "merchant", "amount"]
    if "category" in df.columns:
        keep_cols.append("category")
    df = df[keep_cols].copy()

    df["merchant"] = df["merchant"].apply(clean_merchant_name)

    # Convert types, turning anything unparseable into a missing value (NaT / NaN).
    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    df["amount"] = pd.to_numeric(df["amount"], errors="coerce")

    # Drop rows where the essentials didn't parse — they're not usable transactions.
    df = df.dropna(subset=["date", "amount"])
    if df.empty:
        raise CSVValidationError("None of the rows had a valid date and amount.")

    return df.reset_index(drop=True)
