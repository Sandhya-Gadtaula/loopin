"""Borrow & Lend. Outstanding balance is never stored: it is amount minus repayments."""
import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    CHAR, CheckConstraint, Date, DateTime, ForeignKeyConstraint, Index, Numeric, String, Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, CreatedMixin, IdMixin, OwnedMixin, TimestampMixin


class Transaction(IdMixin, OwnedMixin, TimestampMixin, Base):
    __tablename__ = "transactions"

    contact_id: Mapped[uuid.UUID]
    direction: Mapped[str] = mapped_column(String(8))  # lent | borrowed
    asset_type: Mapped[str] = mapped_column(String(5))  # money | item
    amount: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    currency: Mapped[str | None] = mapped_column(CHAR(3))
    item_description: Mapped[str | None] = mapped_column(String(200))
    transaction_date: Mapped[date] = mapped_column(Date)
    due_date: Mapped[date | None] = mapped_column(Date)
    settled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))  # paid or returned
    notes: Mapped[str | None] = mapped_column(Text)

    __table_args__ = (
        UniqueConstraint("id", "user_id"),
        ForeignKeyConstraint(
            ["contact_id", "user_id"], ["contacts.id", "contacts.user_id"],
            name="fk_transactions_contact",  # a contact with loans cannot be deleted
        ),
        CheckConstraint("direction IN ('lent', 'borrowed')", name="direction"),
        CheckConstraint(
            "(asset_type = 'money' AND amount > 0 AND amount IS NOT NULL "
            "AND currency IS NOT NULL AND item_description IS NULL) OR "
            "(asset_type = 'item' AND amount IS NULL AND currency IS NULL "
            "AND item_description IS NOT NULL)",
            name="money_or_item",
        ),
        CheckConstraint("due_date IS NULL OR due_date >= transaction_date", name="due_after_date"),
        Index("ix_transactions_user_due", "user_id", "settled_at", "due_date"),
        Index("ix_transactions_contact", "contact_id"),
    )


class Repayment(IdMixin, OwnedMixin, CreatedMixin, Base):
    __tablename__ = "repayments"

    transaction_id: Mapped[uuid.UUID] = mapped_column(index=True)
    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    paid_on: Mapped[date] = mapped_column(Date)
    note: Mapped[str | None] = mapped_column(String(200))

    __table_args__ = (
        ForeignKeyConstraint(
            ["transaction_id", "user_id"], ["transactions.id", "transactions.user_id"],
            ondelete="CASCADE", name="fk_repayments_transaction",
        ),
        CheckConstraint("amount > 0", name="amount_positive"),
    )
