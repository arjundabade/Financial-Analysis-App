"""Computes summary statistics from a categorized transactions table."""

import pandas as pd


def compute_stats(df: pd.DataFrame) -> dict:
    """Return a dict of summary statistics for a categorized transactions DataFrame.

    Expects columns: date, merchant, amount, category.
    Positive amounts are income; negative amounts are expenses.
    """
    income_df = df[df["amount"] > 0]
    expense_df = df[df["amount"] < 0].copy()
    expense_df["spend"] = expense_df["amount"].abs()

    total_income = income_df["amount"].sum()
    total_expenses = expense_df["spend"].sum()

    category_totals = expense_df.groupby("category")["spend"].sum().sort_values(ascending=False)
    category_percentages = (
        (category_totals / total_expenses * 100) if total_expenses > 0 else category_totals
    )

    if expense_df.empty:
        largest_purchase = None
        most_visited_merchant = None
        average_purchase = 0
    else:
        largest_purchase = expense_df.loc[expense_df["spend"].idxmax()]
        most_visited_merchant = expense_df["merchant"].value_counts().idxmax()
        average_purchase = expense_df["spend"].mean()

    monthly_spending = expense_df.groupby(expense_df["date"].dt.to_period("M"))["spend"].sum()
    top_merchants = expense_df.groupby("merchant")["spend"].sum().sort_values(ascending=False).head(5)

    net_savings = total_income - total_expenses
    savings_rate = (net_savings / total_income * 100) if total_income > 0 else 0

    return {
        "total_income": total_income,
        "total_expenses": total_expenses,
        "net_savings": net_savings,
        "savings_rate": savings_rate,
        "category_totals": category_totals,
        "category_percentages": category_percentages,
        "largest_purchase": largest_purchase,
        "most_visited_merchant": most_visited_merchant,
        "average_purchase": average_purchase,
        "num_transactions": len(df),
        "monthly_spending": monthly_spending,
        "top_merchants": top_merchants,
        # Expense rows with the "spend" (positive-value) column already attached,
        # so other modules (like insights.py) don't need to redo this filtering.
        "expense_df": expense_df,
    }
