"""Generates plain-language captions for charts, plus the Insights Engine:
a rule-based (no AI) "brain" that reads transaction data and produces a
ranked list of interesting, personalized observations for the dashboard.
"""


def _pct_change(current, previous):
    """% difference of current vs. previous. Returns 0 if previous is 0 (avoids divide-by-zero)."""
    if not previous:
        return 0
    return (current - previous) / previous * 100


def pie_caption(stats) -> str:
    totals = stats["category_totals"]
    if totals.empty:
        return "No spending recorded yet."
    top_category = totals.index[0]
    top_pct = stats["category_percentages"].iloc[0]
    return f"{top_category} is your biggest category, making up {top_pct:.0f}% of your spending."


def bar_caption(stats) -> str:
    totals = stats["category_totals"]
    if totals.empty:
        return "No spending recorded yet."
    if len(totals) == 1:
        return f"All of your spending so far is in {totals.index[0]}."
    top_category, second_category = totals.index[0], totals.index[1]
    return (
        f"{top_category} (${totals.iloc[0]:,.2f}) is ahead of your next-highest category, "
        f"{second_category} (${totals.iloc[1]:,.2f})."
    )


def line_caption(stats) -> str:
    monthly = stats["monthly_spending"]
    if len(monthly) < 2:
        return "Upload additional months to view spending trends."
    last, previous = monthly.iloc[-1], monthly.iloc[-2]
    change_pct = _pct_change(last, previous)
    direction = "up" if change_pct >= 0 else "down"
    return f"Spending in {monthly.index[-1]} was {abs(change_pct):.0f}% {direction} from {monthly.index[-2]}."


# ---------------------------------------------------------------------------
# Insights Engine
#
# Each "_xxx_insight" function below looks at one angle of the user's data
# and returns either an insight card (a dict) or None if it can't be computed
# (e.g. not enough data). generate_insights() collects all of them, drops the
# Nones, and sorts what's left by priority (1 = most important, shown first).
# ---------------------------------------------------------------------------


def _savings_rate_insight(stats):
    income = stats["total_income"]
    if income <= 0:
        return None
    rate = stats["net_savings"] / income * 100
    return {
        "title": "Savings Rate",
        "icon": "💰",
        "description": f"You saved {rate:.0f}% of your income this period.",
        "priority": 1,
    }


def _largest_category_insight(stats):
    totals = stats["category_totals"]
    if totals.empty:
        return None
    category = totals.index[0]
    pct = stats["category_percentages"].iloc[0]
    return {
        "title": "Largest Spending Category",
        "icon": "🍔",
        "description": f"{category} accounts for {pct:.0f}% of your spending.",
        "priority": 2,
    }


def _total_savings_insight(stats):
    if stats["total_income"] <= 0:
        return None
    return {
        "title": "Total Savings",
        "icon": "🏦",
        "description": f"You kept ${stats['net_savings']:,.2f} after expenses this period.",
        "priority": 3,
    }


def _largest_purchase_insight(stats):
    purchase = stats["largest_purchase"]
    if purchase is None:
        return None
    return {
        "title": "Largest Purchase",
        "icon": "🛍️",
        "description": f"Your biggest single purchase was ${purchase['spend']:,.2f} at {purchase['merchant']}.",
        "priority": 4,
    }


def _frequent_merchant_insight(stats):
    merchant = stats["most_visited_merchant"]
    if merchant is None:
        return None
    expense_df = stats["expense_df"]
    visits = int((expense_df["merchant"] == merchant).sum())
    return {
        "title": "Most Frequent Merchant",
        "icon": "☕",
        "description": f"You visited {merchant} {visits} times this period.",
        "priority": 5,
    }


def _weekend_vs_weekday_insight(stats):
    expense_df = stats["expense_df"]
    if expense_df.empty:
        return None
    is_weekend = expense_df["date"].dt.dayofweek >= 5
    weekend_total = expense_df.loc[is_weekend, "spend"].sum()
    weekday_total = expense_df.loc[~is_weekend, "spend"].sum()
    if weekend_total == 0 and weekday_total == 0:
        return None
    if weekend_total > weekday_total:
        return {
            "title": "Weekend Spending",
            "icon": "🎉",
            "description": f"You spend more on weekends (${weekend_total:,.2f}) than weekdays (${weekday_total:,.2f}).",
            "priority": 6,
        }
    return {
        "title": "Weekday Spending",
        "icon": "📅",
        "description": f"You spend more on weekdays (${weekday_total:,.2f}) than weekends (${weekend_total:,.2f}).",
        "priority": 6,
    }


def _highest_spending_day_insight(stats):
    expense_df = stats["expense_df"]
    if expense_df.empty:
        return None
    daily = expense_df.groupby(expense_df["date"].dt.date)["spend"].sum()
    top_day = daily.idxmax()
    return {
        "title": "Highest Spending Day",
        "icon": "📈",
        "description": f"Your highest spending day was {top_day.strftime('%B %d, %Y')}, when you spent ${daily.max():,.2f}.",
        "priority": 7,
    }


def _highest_spending_week_insight(stats):
    expense_df = stats["expense_df"]
    if expense_df.empty:
        return None
    weekly = expense_df.groupby(expense_df["date"].dt.to_period("W"))["spend"].sum()
    top_week = weekly.idxmax()
    start, end = top_week.start_time.strftime("%b %d"), top_week.end_time.strftime("%b %d")
    return {
        "title": "Highest Spending Week",
        "icon": "🗓️",
        "description": f"Your biggest spending week was {start}–{end}, at ${weekly.max():,.2f}.",
        "priority": 8,
    }


def _detect_recurring_merchants(expense_df):
    """Find merchants charged at least twice for a near-identical amount each
    time — a simple stand-in for 'this looks like a subscription' without
    needing real billing-cycle data.
    """
    recurring = []
    for merchant, spends in expense_df.groupby("merchant")["spend"]:
        if len(spends) >= 2 and spends.std() < 1.0:
            recurring.append((merchant, spends.mean(), len(spends)))
    return recurring


def _subscriptions_insight(stats):
    expense_df = stats["expense_df"]
    if expense_df.empty:
        return None
    recurring = _detect_recurring_merchants(expense_df)
    if not recurring:
        return None
    return {
        "title": "Subscriptions Detected",
        "icon": "🔁",
        "description": (
            f"We spotted {len(recurring)} merchant(s) charging you the same amount repeatedly "
            "— possible subscriptions."
        ),
        "priority": 9,
    }


def _largest_recurring_merchant_insight(stats):
    expense_df = stats["expense_df"]
    if expense_df.empty:
        return None
    recurring = _detect_recurring_merchants(expense_df)
    if not recurring:
        return None
    merchant, avg_amount, count = max(recurring, key=lambda r: r[1] * r[2])
    return {
        "title": "Largest Recurring Charge",
        "icon": "🔂",
        "description": f"{merchant} has charged you about ${avg_amount:,.2f} each time, {count} times so far.",
        "priority": 10,
    }


def _spending_trend_insight(stats):
    monthly = stats["monthly_spending"]
    if len(monthly) < 2:
        return None
    last, previous = monthly.iloc[-1], monthly.iloc[-2]
    change_pct = _pct_change(last, previous)
    direction = "up" if change_pct >= 0 else "down"
    return {
        "title": "Spending Trend",
        "icon": "📊" if change_pct >= 0 else "📉",
        "description": f"Your spending is trending {direction} {abs(change_pct):.0f}% month over month.",
        "priority": 11,
    }


def _highest_monthly_spending_insight(stats):
    monthly = stats["monthly_spending"]
    if monthly.empty:
        return None
    top_month = monthly.idxmax()
    return {
        "title": "Highest Spending Month",
        "icon": "🏔️",
        "description": f"{top_month} was your highest spending month at ${monthly.max():,.2f}.",
        "priority": 12,
    }


def _average_purchase_insight(stats):
    if stats["average_purchase"] <= 0:
        return None
    return {
        "title": "Average Purchase",
        "icon": "🧾",
        "description": f"Your average purchase is ${stats['average_purchase']:,.2f}.",
        "priority": 13,
    }


def _num_transactions_insight(stats):
    count = stats["num_transactions"]
    if count == 0:
        return None
    return {
        "title": "Transaction Count",
        "icon": "🎯",
        "description": f"You made {count} transactions this period.",
        "priority": 14,
    }


def _num_categories_insight(stats):
    totals = stats["category_totals"]
    if totals.empty:
        return None
    return {
        "title": "Categories Used",
        "icon": "🗂️",
        "description": f"Your spending was spread across {len(totals)} categories.",
        "priority": 15,
    }


def generate_insights(df) -> list:
    """The Insights Engine: turns a categorized transactions DataFrame into a
    ranked list of insight cards, using only plain arithmetic (no AI).

    Each item is a dict: {"title", "icon", "description", "priority"}.
    Lower priority number = more important = shown first.
    Reuses analysis.compute_stats() rather than recalculating totals itself.
    Any insight that can't be computed (missing/insufficient data) is silently
    skipped — this function never raises for "boring" data, only returns fewer cards.
    """
    from analysis import compute_stats

    if df is None or df.empty:
        return []

    stats = compute_stats(df)

    candidate_generators = [
        _savings_rate_insight,
        _largest_category_insight,
        _total_savings_insight,
        _largest_purchase_insight,
        _frequent_merchant_insight,
        _weekend_vs_weekday_insight,
        _highest_spending_day_insight,
        _highest_spending_week_insight,
        _subscriptions_insight,
        _largest_recurring_merchant_insight,
        _spending_trend_insight,
        _highest_monthly_spending_insight,
        _average_purchase_insight,
        _num_transactions_insight,
        _num_categories_insight,
    ]

    insights = [generate(stats) for generate in candidate_generators]
    insights = [insight for insight in insights if insight is not None]
    insights.sort(key=lambda insight: insight["priority"])
    return insights
