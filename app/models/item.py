"""Categories, contacts and items (commitments, tasks, payments, follow-ups...).

Composite foreign keys (x_id, user_id) make the DATABASE reject any attempt to link
one user's row to another user's row, even if application code has a bug.
"""
import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint, Date, DateTime, ForeignKeyConstraint, Index, Numeric, String, Text,
    UniqueConstraint, func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, IdMixin, OwnedMixin, TimestampMixin

ITEM_KINDS = ("commitment", "promise", "task", "payment", "renewal", "document", "follow_up", "other")
PRIORITIES = ("low", "medium", "high")
ITEM_STATUSES = ("open", "in_progress", "waiting", "completed", "cancelled")


def one_of(column: str, values: tuple[str, ...]) -> str:
    return f"{column} IN ({', '.join(repr(v) for v in values)})"


class Category(IdMixin, OwnedMixin, TimestampMixin, Base):
    __tablename__ = "categories"

    name: Mapped[str] = mapped_column(String(40))
    color: Mapped[str] = mapped_column(String(7), server_default="#8A7A6B")

    __table_args__ = (
        UniqueConstraint("id", "user_id"),
        CheckConstraint("length(btrim(name)) > 0", name="name_not_blank"),
        CheckConstraint("color ~ '^#[0-9A-Fa-f]{6}$'", name="color_hex"),
        Index("uq_categories_user_name", "user_id", func.lower(name), unique=True),
    )


class Contact(IdMixin, OwnedMixin, TimestampMixin, Base):
    __tablename__ = "contacts"

    name: Mapped[str] = mapped_column(String(80))
    email: Mapped[str | None] = mapped_column(String(254))
    phone: Mapped[str | None] = mapped_column(String(32))
    notes: Mapped[str | None] = mapped_column(Text)

    __table_args__ = (
        UniqueConstraint("id", "user_id"),
        CheckConstraint("length(btrim(name)) > 0", name="name_not_blank"),
        Index("ix_contacts_user_name", "user_id", func.lower(name)),
    )


class Item(IdMixin, OwnedMixin, TimestampMixin, Base):
    __tablename__ = "items"

    kind: Mapped[str] = mapped_column(String(20), server_default="task")
    title: Mapped[str] = mapped_column(String(160))
    description: Mapped[str | None] = mapped_column(Text)
    notes: Mapped[str | None] = mapped_column(Text)
    category_id: Mapped[uuid.UUID | None]
    contact_id: Mapped[uuid.UUID | None]
    priority: Mapped[str] = mapped_column(String(10), server_default="medium")
    status: Mapped[str] = mapped_column(String(15), server_default="open")
    due_date: Mapped[date | None] = mapped_column(Date)  # next follow-up date for follow-ups
    amount: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    __table_args__ = (
        UniqueConstraint("id", "user_id"),
        ForeignKeyConstraint(
            ["category_id", "user_id"], ["categories.id", "categories.user_id"],
            ondelete="SET NULL (category_id)", name="fk_items_category",
        ),
        ForeignKeyConstraint(
            ["contact_id", "user_id"], ["contacts.id", "contacts.user_id"],
            ondelete="SET NULL (contact_id)", name="fk_items_contact",
        ),
        CheckConstraint("length(btrim(title)) > 0", name="title_not_blank"),
        CheckConstraint(one_of("kind", ITEM_KINDS), name="kind"),
        CheckConstraint(one_of("priority", PRIORITIES), name="priority"),
        CheckConstraint(one_of("status", ITEM_STATUSES), name="status"),
        CheckConstraint("amount IS NULL OR amount > 0", name="amount_positive"),
        CheckConstraint("(status = 'completed') = (completed_at IS NOT NULL)", name="completed_at"),
        Index("ix_items_user_status_due", "user_id", "status", "due_date"),
        Index("ix_items_user_kind", "user_id", "kind"),
        Index("ix_items_contact", "contact_id"),
        Index("ix_items_category", "category_id"),
    )


class FollowUpDetail(TimestampMixin, Base):
    """Extra fields that only follow-ups need (one-to-one with items)."""

    __tablename__ = "follow_up_details"

    item_id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    user_id: Mapped[uuid.UUID]
    last_contacted_on: Mapped[date | None] = mapped_column(Date)

    __table_args__ = (
        ForeignKeyConstraint(
            ["item_id", "user_id"], ["items.id", "items.user_id"],
            ondelete="CASCADE", name="fk_follow_up_details_item",
        ),
    )
