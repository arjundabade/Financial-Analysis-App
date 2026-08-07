"""Sends summarized stats (never raw transactions) to OpenAI for a short financial summary."""

import os

import streamlit as st
from openai import OpenAI

MODEL = "gpt-4o-mini"

SYSTEM_PROMPT = (
    "You are a friendly, encouraging financial coach for teenagers and young adults. "
    "You are also a sharp data analyst: don't just recite the numbers back, find the "
    "single most important pattern in them. Never use financial jargon. "
    "Keep your entire response under 200 words."
)


class AICoachError(Exception):
    """Raised when the AI summary can't be generated."""


def _get_api_key():
    try:
        key = st.secrets.get("OPENAI_API_KEY")
    except Exception:
        key = None
    return key or os.environ.get("OPENAI_API_KEY")


def _build_prompt(stats: dict) -> str:
    totals = stats["category_totals"]
    top_category = totals.index[0] if not totals.empty else "N/A"
    largest = stats["largest_purchase"]
    largest_desc = f"${largest['spend']:.2f} at {largest['merchant']}" if largest is not None else "N/A"
    monthly = stats["monthly_spending"]
    trend = ", ".join(f"{month}: ${total:,.2f}" for month, total in monthly.items()) or "N/A"

    return (
        f"Income: ${stats['total_income']:,.2f}\n"
        f"Expenses: ${stats['total_expenses']:,.2f}\n"
        f"Net savings: ${stats['net_savings']:,.2f}\n"
        f"Largest spending category: {top_category}\n"
        f"Largest single purchase: {largest_desc}\n"
        f"Average purchase: ${stats['average_purchase']:,.2f}\n"
        f"Monthly spending trend: {trend}\n\n"
        "Based on this, write:\n"
        "1. A one-sentence overall summary\n"
        "2. Their biggest strength\n"
        "3. Their biggest weakness\n"
        "4. One specific, actionable recommendation\n"
    )


def generate_summary(stats: dict) -> str:
    api_key = _get_api_key()
    if not api_key:
        raise AICoachError(
            "No OpenAI API key found. Add OPENAI_API_KEY to .streamlit/secrets.toml to enable this."
        )

    client = OpenAI(api_key=api_key)
    response = client.chat.completions.create(
        model=MODEL,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": _build_prompt(stats)},
        ],
        max_tokens=300,
    )
    return response.choices[0].message.content
