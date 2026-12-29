import uuid
from datetime import date, datetime

from sqlalchemy import (
    CheckConstraint, Date, DateTime, ForeignKeyConstraint, Index, SmallInteger, String, Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, CreatedMixin, IdMixin, OwnedMixin, TimestampMixin


class Reminder(IdMixin, OwnedMixin, TimestampMixin, Base):
    __tablename__ = "reminders"

    title: Mapped[str] = mapped_column(String(160))
    notes: Mapped[str | None] = mapped_column(Text)
    remind_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    recurrence: Mapped[str] = mapped_column(String(8), server_default="none")
    recurrence_until: Mapped[date | None] = mapped_column(Date)
    repeat_day: Mapped[int | None] = mapped_column(SmallInteger)  # keeps "the 31st" monthly
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    item_id: Mapped[uuid.UUID | None]
    transaction_id: Mapped[uuid.UUID | None]

    __table_args__ = (
        UniqueConstraint("id", "user_id"),
        ForeignKeyConstraint(
            ["item_id", "user_id"], ["items.id", "items.user_id"],
            ondelete="CASCADE", name="fk_reminders_item",
        ),
        ForeignKeyConstraint(
            ["transaction_id", "user_id"], ["transactions.id", "transactions.user_id"],
            ondelete="CASCADE", name="fk_reminders_transaction",
        ),
        CheckConstraint("length(btrim(title)) > 0", name="title_not_blank"),
        CheckConstraint("recurrence IN ('none','daily','weekly','monthly','yearly')", name="recurrence"),
        CheckConstraint("item_id IS NULL OR transaction_id IS NULL", name="one_link"),
        Index("ix_reminders_user_pending", "user_id", "completed_at", "remind_at"),
        Index("ix_reminders_item", "item_id"),
        Index("ix_reminders_transaction", "transaction_id"),
    )


class Notification(IdMixin, OwnedMixin, CreatedMixin, Base):
    """An in-app alert, created when a reminder becomes due."""

    __tablename__ = "notifications"

    reminder_id: Mapped[uuid.UUID]
    scheduled_for: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    __table_args__ = (
        ForeignKeyConstraint(
            ["reminder_id", "user_id"], ["reminders.id", "reminders.user_id"],
            ondelete="CASCADE", name="fk_notifications_reminder",
        ),
        UniqueConstraint("reminder_id", "scheduled_for"),
        Index("ix_notifications_user_unread", "user_id", "read_at"),
    )
