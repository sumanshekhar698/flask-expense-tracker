"""Expenses blueprint (Phase 1 placeholder: real logic arrives in Phase 3)."""
from flask import Blueprint

bp = Blueprint("expenses", __name__, url_prefix="/expenses")


@bp.get("")
def list_expenses():
    return {"count": 0, "expenses": []}