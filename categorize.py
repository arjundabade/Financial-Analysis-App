"""Assigns a spending category to each transaction using simple merchant-name rules."""

import pandas as pd

MERCHANT_RULES = {
    "STARBUCKS": "Food",
    "MCDONALDS": "Food",
    "CHIPOTLE": "Food",
    "AMAZON": "Shopping",
    "TARGET": "Shopping",
    "SHELL": "Gas",
    "CHEVRON": "Gas",
    "NETFLIX": "Entertainment",
    "SPOTIFY": "Entertainment",
}

DEFAULT_CATEGORY = "Other"
INCOME_CATEGORY = "Income"


def _resolve_category(row):
    existing = row.get("category")
    if pd.notna(existing) and str(existing).strip():
        return existing
    if row["amount"] > 0:
        return INCOME_CATEGORY
    merchant = str(row["merchant"]).upper()
    for keyword, category in MERCHANT_RULES.items():
        if keyword in merchant:
            return category
    return DEFAULT_CATEGORY


def categorize_transactions(df: pd.DataFrame) -> pd.DataFrame:
    """Return a copy of df with a fully-populated 'category' column.

    Positive amounts become "Income". Negative amounts get matched against
    MERCHANT_RULES by keyword, falling back to "Other" if nothing matches.
    Any category value already present in the data is left untouched.
    """
    df = df.copy()
    if "category" not in df.columns:
        df["category"] = None
    df["category"] = df.apply(_resolve_category, axis=1)
    return df
