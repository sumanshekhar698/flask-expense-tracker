"""Expense request body validation."""

import datetime as dt
from decimal import ROUND_HALF_UP, Decimal

MAX_AMOUNT = Decimal("10000000")


def validate_expense(data) -> tuple[dict, dict]:
    """Return (clean_data, errors). If errors is not empty, reject the request."""
    if not isinstance(data, dict):
        return {}, {"body": "Request body must be a JSON object"}
    clean, errors = {}, {}

    raw_date = data.get("date")
    try:
        clean["date"] = dt.datetime.strptime(str(raw_date), "%Y-%m-%d").date()
    except ValueError:
        errors["date"] = "must be a date in the format YYYY-MM-DD"

    category = data.get("category")
    if not isinstance(category, str) or not category.strip():
        errors["category"] = "is required"
    elif len(category.strip()) > 50:
        errors["category"] = "must be at most 50 characters"
    else:
        clean["category"] = category.strip().lower()

    amount = data.get("amount")
    if isinstance(amount, bool) or not isinstance(amount, (int, float)):
        errors["amount"] = "must be a number"
    elif not (0 < Decimal(str(amount)) <= MAX_AMOUNT):
        errors["amount"] = "must be greater than 0 and at most 10,000,000"
    else:
        clean["amount"] = Decimal(str(amount)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    note = data.get("note")
    if not isinstance(note, str) or not note.strip():
        errors["note"] = "is required"
    elif len(note.strip()) > 200:
        errors["note"] = "must be at most 200 characters"
    else:
        clean["note"] = note.strip()

    return clean, errors
