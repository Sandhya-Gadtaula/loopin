import uuid

from sqlalchemy import Index, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, CreatedMixin, IdMixin, OwnedMixin


class ActivityHistory(IdMixin, OwnedMixin, CreatedMixin, Base):
    """Append-only log. No foreign key to the record, so history survives deletion."""

    __tablename__ = "activity_history"

    action: Mapped[str] = mapped_column(String(30))  # created, completed, repayment_added...
    entity_type: Mapped[str] = mapped_column(String(20))
    entity_id: Mapped[uuid.UUID | None]
    summary: Mapped[str] = mapped_column(String(200))

    __table_args__ = (Index("ix_activity_history_user_created", "user_id", "created_at"),)
