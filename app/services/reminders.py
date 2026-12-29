import calendar
import uuid
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import or_, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models import Item, Notification, Reminder, Transaction, User
from app.services import activity
from app.services.common import owned, paginate, utcnow


def add_months(day: date, months: int, wanted_day: int) -> date:
    year, month = divmod(day.year * 12 + day.month - 1 + months, 12)
    month += 1
    return date(year, month, min(wanted_day, calendar.monthrange(year, month)[1]))


def next_time(current: datetime, recurrence: str, repeat_day: int) -> datetime:
    """`current` is local wall-clock time, so 9:00 stays 9:00 across clock changes."""
    if recurrence == "daily":
        return current + timedelta(days=1)
    if recurrence == "weekly":
        return current + timedelta(weeks=1)
    day = add_months(current.date(), 1 if recurrence == "monthly" else 12, repeat_day)
    return datetime.combine(day, current.timetz())


def serialize(user: User, r: Reminder) -> dict:
    local = r.remind_at.astimezone(ZoneInfo(user.timezone))
    return {
        "id": r.id, "title": r.title, "notes": r.notes, "remind_at": r.remind_at,
        "remind_at_local": local.strftime("%Y-%m-%dT%H:%M"), "recurrence": r.recurrence,
        "recurrence_until": r.recurrence_until, "completed_at": r.completed_at,
        "item_id": r.item_id, "transaction_id": r.transaction_id,
        "overdue": r.completed_at is None and r.remind_at < utcnow(),
    }


def search(db: Session, user: User, *, status="active", q=None, page=1, page_size=20) -> dict:
    query = select(Reminder).where(Reminder.user_id == user.id)
    if status == "active":
        query = query.where(Reminder.completed_at.is_(None)).order_by(Reminder.remind_at)
    elif status == "completed":
        query = query.where(Reminder.completed_at.is_not(None)).order_by(Reminder.completed_at.desc())
    else:
        query = query.order_by(Reminder.remind_at)
    if q:
        query = query.where(or_(Reminder.title.icontains(q, autoescape=True),
                                Reminder.notes.icontains(q, autoescape=True)))
    rows, total = paginate(db, query, page, page_size)
    return {"items": [serialize(user, r) for r in rows], "total": total,
            "page": page, "page_size": page_size}


def save(db: Session, user: User, data: dict, reminder_id: uuid.UUID | None = None) -> dict:
    local = data["remind_at"].replace(tzinfo=None).replace(tzinfo=ZoneInfo(user.timezone))
    if data["recurrence"] == "none":
        data["recurrence_until"] = None
    elif data["recurrence_until"] and data["recurrence_until"] < local.date():
        message = "The end date is before the first reminder."
        raise AppError(422, "validation_error", message, {"recurrence_until": message})
    if data["item_id"]:
        owned(db, Item, data["item_id"], user)
    if data["transaction_id"]:
        owned(db, Transaction, data["transaction_id"], user)
    reminder = (owned(db, Reminder, reminder_id, user, lock=True) if reminder_id
                else Reminder(user_id=user.id))
    if reminder_id:  # links are kept when editing
        data.pop("item_id"), data.pop("transaction_id")
    moved = reminder.remind_at != local
    for field, value in data.items():
        setattr(reminder, field, value)
    reminder.remind_at = local
    if moved:
        reminder.repeat_day, reminder.completed_at = local.day, None
    db.add(reminder)
    db.flush()
    verb = "updated" if reminder_id else "created"
    activity.record(db, user.id, verb, "reminder", f"{verb.title()} reminder: {reminder.title}", reminder.id)
    db.commit()
    return serialize(user, reminder)


def complete(db: Session, user: User, reminder_id: uuid.UUID) -> dict:
    reminder = owned(db, Reminder, reminder_id, user, lock=True)
    if reminder.completed_at:
        return serialize(user, reminder)
    upcoming = None
    if reminder.recurrence != "none":
        zone = ZoneInfo(user.timezone)
        upcoming = reminder.remind_at.astimezone(zone)
        repeat_day = reminder.repeat_day or upcoming.day
        upcoming = next_time(upcoming, reminder.recurrence, repeat_day)
        while upcoming <= utcnow():  # skip occurrences that were missed
            upcoming = next_time(upcoming, reminder.recurrence, repeat_day)
        if reminder.recurrence_until and upcoming.date() > reminder.recurrence_until:
            upcoming = None
    if upcoming:
        reminder.remind_at = upcoming
    else:
        reminder.completed_at = utcnow()
    activity.record(db, user.id, "completed", "reminder", f"Completed reminder: {reminder.title}", reminder.id)
    db.commit()
    return serialize(user, reminder)


def delete(db: Session, user: User, reminder_id: uuid.UUID) -> None:
    reminder = owned(db, Reminder, reminder_id, user)
    activity.record(db, user.id, "deleted", "reminder", f"Deleted reminder: {reminder.title}", reminder.id)
    db.delete(reminder)
    db.commit()


def notifications(db: Session, user: User) -> list[dict]:
    """Create alerts for reminders that are now due, then return the unread ones."""
    due = db.scalars(select(Reminder).where(
        Reminder.user_id == user.id, Reminder.completed_at.is_(None),
        Reminder.remind_at <= utcnow())).all()
    if due:
        db.execute(insert(Notification).values([
            {"user_id": user.id, "reminder_id": r.id, "scheduled_for": r.remind_at} for r in due
        ]).on_conflict_do_nothing())
        db.commit()
    rows = db.execute(
        select(Notification, Reminder.title).join(Reminder, Reminder.id == Notification.reminder_id)
        .where(Notification.user_id == user.id, Notification.read_at.is_(None),
               Notification.scheduled_for == Reminder.remind_at, Reminder.completed_at.is_(None))
        .order_by(Notification.scheduled_for.desc()).limit(50)).all()
    return [{"id": n.id, "reminder_id": n.reminder_id, "title": title,
             "scheduled_for": n.scheduled_for} for n, title in rows]


def mark_all_read(db: Session, user: User) -> None:
    for n in db.scalars(select(Notification).where(
            Notification.user_id == user.id, Notification.read_at.is_(None))):
        n.read_at = utcnow()
    db.commit()
