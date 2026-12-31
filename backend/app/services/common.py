import uuid
from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models import Contact, User


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def today(user: User) -> date:
    return datetime.now(ZoneInfo(user.timezone)).date()


def owned(db: Session, model, record_id: uuid.UUID, user: User, lock: bool = False):
    """Fetch a row only if it belongs to the user. Otherwise 404, never 403."""
    query = select(model).where(model.id == record_id, model.user_id == user.id)
    row = db.scalar(query.with_for_update() if lock else query)
    if not row:
        raise AppError(404, "not_found", "That record no longer exists.")
    return row


def contact_named(db: Session, user: User, name: str) -> Contact:
    """Reuse a person with the same name (any case), else create them."""
    contact = db.scalar(select(Contact).where(
        Contact.user_id == user.id, func.lower(Contact.name) == func.lower(name)).limit(1))
    if not contact:
        contact = Contact(user_id=user.id, name=name)
        db.add(contact)
        db.flush()
    return contact


def paginate(db: Session, query, page: int, page_size: int) -> tuple[list, int]:
    total = db.scalar(select(func.count()).select_from(query.order_by(None).subquery()))
    rows = db.scalars(query.limit(page_size).offset((page - 1) * page_size)).all()
    return rows, total
