"""Importing this package registers every table with SQLAlchemy and Alembic."""
from app.models.activity import ActivityHistory
from app.models.item import Category, Contact, FollowUpDetail, Item
from app.models.money import Repayment, Transaction
from app.models.reminder import Notification, Reminder
from app.models.user import RefreshToken, User

__all__ = [
    "ActivityHistory", "Category", "Contact", "FollowUpDetail", "Item", "Notification",
    "RefreshToken", "Reminder", "Repayment", "Transaction", "User",
]
