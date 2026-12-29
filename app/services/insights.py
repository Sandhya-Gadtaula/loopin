"""Read-only views: dashboard and calendar."""
from datetime import date, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models import ActivityHistory, Item, Reminder, Transaction, User
from app.services import items, money, reminders
from app.services.common import today
from app.services.items import ACTIVE


def dashboard(db: Session, user: User) -> dict:
    now = today(user)
    soon = now + timedelta(days=7)

    def count(model, *conditions):
        return db.scalar(select(func.count()).select_from(model).where(model.user_id == user.id, *conditions))

    open_item, open_loan = Item.status.in_(ACTIVE), Transaction.settled_at.is_(None)
    totals = {"lent": {}, "borrowed": {}}
    loans = db.scalars(select(Transaction).where(
        Transaction.user_id == user.id, open_loan, Transaction.asset_type == "money")).all()
    for loan in money.serialize(db, user, loans):
        bucket = totals[loan["direction"]]
        bucket[loan["currency"]] = bucket.get(loan["currency"], 0) + loan["outstanding"]

    def due_items(*conditions):
        rows = db.scalars(select(Item).where(Item.user_id == user.id, open_item, *conditions)
                          .order_by(Item.due_date).limit(8)).all()
        return items.serialize(db, user, rows)

    def due_loans(*conditions):
        rows = db.scalars(select(Transaction).where(Transaction.user_id == user.id, open_loan, *conditions)
                          .order_by(Transaction.due_date).limit(8)).all()
        return money.serialize(db, user, rows)

    soon_item, soon_loan = Item.due_date.between(now, soon), Transaction.due_date.between(now, soon)
    recent = db.scalars(select(ActivityHistory).where(
        ActivityHistory.user_id == user.id, ActivityHistory.action.in_(("completed", "repayment")))
        .order_by(ActivityHistory.created_at.desc()).limit(5)).all()
    upcoming = db.scalars(select(Reminder).where(
        Reminder.user_id == user.id, Reminder.completed_at.is_(None))
        .order_by(Reminder.remind_at).limit(5)).all()
    return {
        "open_loops": count(Item, open_item) + count(Transaction, open_loan),
        "due_soon": count(Item, open_item, soon_item) + count(Transaction, open_loan, soon_loan),
        "overdue": count(Item, open_item, Item.due_date < now)
        + count(Transaction, open_loan, Transaction.due_date < now),
        "follow_ups": count(Item, open_item, Item.kind == "follow_up"),
        "lent": totals["lent"], "borrowed": totals["borrowed"],
        "overdue_items": due_items(Item.due_date < now),
        "overdue_loans": due_loans(Transaction.due_date < now),
        "soon_items": due_items(soon_item), "soon_loans": due_loans(soon_loan),
        "recent": [{"summary": a.summary, "created_at": a.created_at} for a in recent],
        "reminders": [reminders.serialize(user, r) for r in upcoming],
    }


def calendar_events(db: Session, user: User, start: date, end: date) -> list[dict]:
    if not 0 <= (end - start).days <= 62:
        raise AppError(422, "validation_error", "Choose a range of up to 62 days.")
    events = []

    def add(day, kind, title, done, time=None):
        events.append({"date": day, "type": kind, "title": title, "done": done, "time": time})

    for i in db.scalars(select(Item).where(Item.user_id == user.id, Item.status != "cancelled",
                                           Item.due_date.between(start, end))):
        add(i.due_date, i.kind, i.title, i.status == "completed")
    loans = db.scalars(select(Transaction).where(
        Transaction.user_id == user.id, Transaction.due_date.between(start, end))).all()
    for t in money.serialize(db, user, loans):
        what = f"{t['currency']} {t['amount']:,.2f}" if t["amount"] else t["item_description"]
        add(t["due_date"], "loan", f"{t['person']}: {what} ({t['direction']})", t["status"] == "settled")
    zone = ZoneInfo(user.timezone)
    for r in db.scalars(select(Reminder).where(Reminder.user_id == user.id)):
        when = r.remind_at.astimezone(zone)
        repeat_day = r.repeat_day or when.day
        while when.date() <= end:
            if when.date() >= start:
                add(when.date(), "reminder", r.title, r.completed_at is not None, when.strftime("%H:%M"))
            if r.recurrence == "none" or r.completed_at:
                break
            when = reminders.next_time(when, r.recurrence, repeat_day)
            if r.recurrence_until and when.date() > r.recurrence_until:
                break
    return sorted(events, key=lambda e: (e["date"], e["time"] or ""))
