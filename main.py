"""AI Financial Companion - Streamlit app entry point."""

import pandas as pd
import streamlit as st
from ai_coach import AICoachError, generate_summary
from analysis import compute_stats
from categorize import categorize_transactions
from charts import category_bar_chart, category_pie_chart, monthly_line_chart
from csv_loader import CSVValidationError, load_transactions
from insights import bar_caption, generate_insights, line_caption, pie_caption

DEMO_DATA_PATH = "sample_data/generic_sample.csv"

st.set_page_config(
    page_title="AI Financial Companion",
    page_icon="\U0001F4B0",
    layout="wide",
)


def money(value) -> str:
    return f"${value:,.2f}"


if "use_demo_data" not in st.session_state:
    st.session_state.use_demo_data = False
if "ai_summary" not in st.session_state:
    st.session_state.ai_summary = None

# 1. Header
st.title("AI Financial Companion")
st.caption("What does my money say about me?")

st.space("large")

# 2. Upload
with st.container(border=True):
    st.subheader("Upload your bank statement")
    upload_col, demo_col = st.columns([2, 1], vertical_alignment="bottom")
    with upload_col:
        uploaded_file = st.file_uploader(
            "Upload your bank statement CSV", type="csv", label_visibility="collapsed"
        )
    with demo_col:
        if st.button("Try demo data", width="stretch"):
            st.session_state.use_demo_data = True

    if uploaded_file is not None:
        st.session_state.use_demo_data = False
        data_source = uploaded_file
    elif st.session_state.use_demo_data:
        data_source = DEMO_DATA_PATH
    else:
        data_source = None

    transactions = None
    if data_source is not None:
        try:
            transactions = load_transactions(data_source)
        except CSVValidationError as e:
            st.error(str(e))
        else:
            transactions = categorize_transactions(transactions)
            st.success(f"Loaded {len(transactions)} transactions.")

if transactions is not None:
    stats = compute_stats(transactions)

    st.space("large")

    # 3. Today's Financial Story - the most important part of the app.
    st.header("Today's Financial Story")
    top_insights = generate_insights(transactions)[:5]
    if top_insights:
        with st.container(horizontal=True, gap="medium"):
            for insight in top_insights:
                with st.container(border=True, gap="medium"):
                    st.markdown(f"## {insight['icon']}")
                    st.markdown(f"**{insight['title']}**")
                    st.caption(insight["description"])
    else:
        st.caption("Not enough data yet to tell your financial story.")

    st.space("large")

    # 4. Financial Snapshot - just the four headline numbers.
    st.header("Financial Snapshot")
    with st.container(horizontal=True):
        st.metric("Income", money(stats["total_income"]), border=True)
        st.metric("Expenses", money(stats["total_expenses"]), border=True)
        st.metric("Net Savings", money(stats["net_savings"]), border=True)
        st.metric("Savings Rate", f"{stats['savings_rate']:.0f}%", border=True)

    st.space("large")

    # 5. AI Coach
    with st.container(border=True):
        st.markdown("### \U0001F916 AI Coach")
        st.caption("Receive personalized recommendations based on your spending.")
        if st.button("Analyze my spending", type="primary", width="stretch"):
            with st.spinner("Thinking..."):
                try:
                    st.session_state.ai_summary = generate_summary(stats)
                except AICoachError as e:
                    st.session_state.ai_summary = None
                    st.warning(str(e))
        if st.session_state.ai_summary:
            with st.container(border=True):
                st.write(st.session_state.ai_summary)

    st.space("large")

    # 6. Spending Overview - only the two most important charts.
    st.header("Spending Overview")
    col_bar, col_pie = st.columns(2)
    with col_bar:
        with st.container(border=True):
            st.plotly_chart(category_bar_chart(stats), width="stretch")
            st.caption(bar_caption(stats))
    with col_pie:
        with st.container(border=True):
            st.plotly_chart(category_pie_chart(stats), width="stretch")
            st.caption(pie_caption(stats))

    st.space("large")

    # 7. Details - everything else, tucked away and collapsed by default.
    st.header("Details")

    with st.expander("View spending breakdown"):
        if not stats["category_totals"].empty:
            category_df = pd.DataFrame(
                {
                    "Category": stats["category_totals"].index,
                    "Total Spent": stats["category_totals"].values,
                    "Percent": stats["category_percentages"].values,
                }
            )
            st.dataframe(
                category_df,
                width="stretch",
                hide_index=True,
                column_config={
                    "Total Spent": st.column_config.NumberColumn(format="$%.2f"),
                    "Percent": st.column_config.NumberColumn(format="%.1f%%"),
                },
            )
        else:
            st.write("No expenses to categorize yet.")

    with st.expander("View top merchants"):
        if not stats["top_merchants"].empty:
            merchants_df = pd.DataFrame(
                {
                    "Merchant": stats["top_merchants"].index,
                    "Total Spent": stats["top_merchants"].values,
                }
            )
            st.dataframe(
                merchants_df,
                width="stretch",
                hide_index=True,
                column_config={"Total Spent": st.column_config.NumberColumn(format="$%.2f")},
            )
        else:
            st.write("No expenses yet.")

    with st.expander("View monthly trend"):
        if len(stats["monthly_spending"]) >= 2:
            st.plotly_chart(monthly_line_chart(stats), width="stretch")
        st.caption(line_caption(stats))

    with st.expander("View transactions"):
        st.dataframe(transactions, width="stretch")
