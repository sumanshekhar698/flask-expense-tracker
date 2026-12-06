"""Expenses blueprint — Phase 3 version (a demo user stands in for login until Phase 4)."""
from flask import Blueprint, abort, g, request, url_for

from app.errors import validation_error
from app.extensions import db
from app.models import Expense, User
from app.validators import validate_expense
from app.auth.decorators import login_required

bp = Blueprint("expenses", __name__, url_prefix="/expenses")
DEMO_EMAIL = "demo@example.com"


# @bp.before_request
def use_demo_user():
    """TEMPORARY (removed in Phase 4): pretend the demo user is logged in."""
    user = db.session.execute(db.select(User).filter_by(email=DEMO_EMAIL)).scalar_one_or_none()
    if user is None:
        user = User(email=DEMO_EMAIL, password_hash="not-used")
        db.session.add(user)
        db.session.commit()
    g.user = user


@bp.get("")
@login_required            # ← order matters: the route decorator on top, login_require
def list_expenses():
    expenses = db.session.execute(
        db.select(Expense)
        .where(Expense.user_id == g.user.id)
        .order_by(Expense.date, Expense.id)
    ).scalars().all()
    return {"count": len(expenses), "expenses": [e.to_dict() for e in expenses]}


@bp.post("")
@login_required
def create_expense():
    clean, errors = validate_expense(request.get_json(silent=True))
    if errors:
        return validation_error(errors)
    expense = Expense(user_id=g.user.id, **clean)
    db.session.add(expense)
    db.session.commit()
    location = url_for("expenses.get_expense", expense_id=expense.id)
    return expense.to_dict(), 201, {"Location": location}


# Authorized users only: check that the expense belongs to the current user
@bp.get("/<int:expense_id>")
@login_required
def get_expense(expense_id):
    return get_own_expense_or_404(expense_id).to_dict()


@bp.put("/<int:expense_id>")
@login_required
def update_expense(expense_id):
    expense = get_own_expense_or_404(expense_id)
    clean, errors = validate_expense(request.get_json(silent=True))
    if errors:
        return validation_error(errors)
    for field, value in clean.items():
        setattr(expense, field, value)
    db.session.commit()
    return expense.to_dict()


@bp.delete("/<int:expense_id>")
@login_required
def delete_expense(expense_id):
    expense = get_own_expense_or_404(expense_id)
    db.session.delete(expense)
    db.session.commit()
    return "", 204


# Helper function to get an expense that belongs to the current user, or stop with 404.
def get_own_expense_or_404(expense_id: int) -> Expense:
    """Find an expense that belongs to the current user, or stop with 404."""
    expense = db.session.execute(
        db.select(Expense).where(Expense.id == expense_id, Expense.user_id == g.user.id)
    ).scalar_one_or_none()
    if expense is None:
        abort(404, description="Expense not found")   # also for other users' expenses: don't reveal they exist
    return expense