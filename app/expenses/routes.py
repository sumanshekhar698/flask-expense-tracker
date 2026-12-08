"""Expenses blueprint — JWT-protected CRUD (owner-scoped)."""

from flask import Blueprint, abort, g, request, url_for
from sqlalchemy import func

from app.auth.decorators import login_required
from app.errors import validation_error
from app.extensions import db
from app.models import Expense, User
from app.validators import validate_expense

bp = Blueprint("expenses", __name__, url_prefix="/expenses")
DEMO_EMAIL = "demo@example.com"


# TEMPORARY (part of Phase 3): pretend the demo user is logged in.
# @bp.before_request
def use_demo_user():
    """TEMPORARY (removed in Phase 4): pretend the demo user is logged in."""
    user = db.session.execute(db.select(User).filter_by(email=DEMO_EMAIL)).scalar_one_or_none()
    if user is None:
        user = User(email=DEMO_EMAIL, password_hash="not-used")
        db.session.add(user)
        db.session.commit()
    g.user = user


# @bp.get("")
# @login_required
# def list_expense_old():
#     expenses = db.session.execute(db.select(Expense).where(Expense.user_id == g.user.id).order_by(Expense.date, Expense.id)).scalars().all()
#     return {"count": len(expenses), "expenses": [e.to_dict() for e in expenses]}


@bp.get("")
@login_required
def list_expenses():
    query = db.select(Expense).where(Expense.user_id == g.user.id)
    category = request.args.get("category", "").strip().lower()
    if category:
        query = query.where(func.lower(Expense.category) == category)
    expenses = db.session.execute(query.order_by(Expense.date, Expense.id)).scalars().all()
    return {"count": len(expenses), "expenses": [e.to_dict() for e in expenses]}


@bp.get("/<int:expense_id>")
@login_required
def get_expense(expense_id):
    return _get_own_expense_or_404(expense_id).to_dict()


@bp.get("/categories")
@login_required
def list_categories():
    """Unique categories for the current user, sorted ascending."""
    categories = (
        db.session.execute(
            db.select(Expense.category)
            .where(Expense.user_id == g.user.id)
            .distinct()
            .order_by(Expense.category.asc())
        )
        .scalars()
        .all()
    )
    return {"count": len(categories), "categories": list(categories)}


@bp.get("/summary")
@login_required
def summary():
    rows = db.session.execute(
        db.select(Expense.category, func.sum(Expense.amount))
        .where(Expense.user_id == g.user.id)
        .group_by(Expense.category)
        .order_by(Expense.category)
    ).all()
    by_category = {category: round(float(total), 2) for category, total in rows}
    return {"total": round(sum(by_category.values()), 2), "by_category": by_category}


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


@bp.put("/<int:expense_id>")
@login_required
def update_expense(expense_id):
    expense = _get_own_expense_or_404(expense_id)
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
    expense = _get_own_expense_or_404(expense_id)
    db.session.delete(expense)
    db.session.commit()
    return "", 204


# Helper function to get an expense that belongs to the current user, or stop with 404.
def _get_own_expense_or_404(expense_id: int) -> Expense:
    """Find an expense that belongs to the current user, or stop with 404."""
    expense = db.session.execute(
        db.select(Expense).where(Expense.id == expense_id, Expense.user_id == g.user.id)
    ).scalar_one_or_none()
    if expense is None:
        abort(
            404, description="Expense not found"
        )  # also for other users' expenses: don't reveal they exist
    return expense
