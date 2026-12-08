"""Database models: User and Expense (one user has many expenses)."""

from app.models.expense import Expense
from app.models.user import User

__all__ = ["Expense", "User"]
