"""Commitments, tasks, payments, renewals, documents and follow-ups."""
import uuid
from datetime import date

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models import Category, Contact, FollowUpDetail, Item, User
from app.services import activity
from app.services.common import contact_named, owned, paginate, today, utcnow

ACTIVE = ("open", "in_progress", "waiting")


def serialize(db: Session, user: User, items: list[Item]) -> list[dict]:
    contacts = dict(db.execute(select(Contact.id, Contact.name).where(Contact.user_id == user.id)).all())
    categories = {c.id: c for c in db.scalars(select(Category).where(Category.user_id == user.id))}
    contacted = dict(db.execute(select(FollowUpDetail.item_id, FollowUpDetail.last_contacted_on)
                                .where(FollowUpDetail.item_id.in_([i.id for i in items]))).all())
    now = today(user)
    result = []
    for i in items:
        category = categories.get(i.category_id)
        result.append({
            "id": i.id, "title": i.title, "kind": i.kind, "description": i.description,
            "notes": i.notes, "category_id": i.category_id,
            "category": category.name if category else None,
            "category_color": category.color if category else None,
            "person": contacts.get(i.contact_id), "priority": i.priority, "status": i.status,
            "due_date": i.due_date, "amount": i.amount, "completed_at": i.completed_at,
            "last_contacted_on": contacted.get(i.id),
            "overdue": bool(i.due_date and i.due_date < now and i.status in ACTIVE),
        })
    return result


def search(db: Session, user: User, *, kind: str | None = None, category: uuid.UUID | None = None,
           priority: str | None = None, status: str | None = None, start: date | None = None,
           end: date | None = None, person: str | None = None, overdue: bool = False,
           q: str | None = None, page: int = 1, page_size: int = 20) -> dict:
    query = (select(Item).outerjoin(Contact, Contact.id == Item.contact_id)
             .where(Item.user_id == user.id))
    if kind:
        kinds = kind.split(",")
        query = query.where(Item.kind.in_(kinds))
    if category:
        query = query.where(Item.category_id == category)
    if priority:
        query = query.where(Item.priority == priority)
    if status == "active":
        query = query.where(Item.status.in_(ACTIVE))
    elif status:
        query = query.where(Item.status == status)
    if start:
        query = query.where(Item.due_date >= start)
    if end:
        query = query.where(Item.due_date <= end)
    if person:
        query = query.where(Contact.name.icontains(person, autoescape=True))
    if overdue:
        query = query.where(Item.due_date < today(user), Item.status.in_(ACTIVE))
    if q:
        query = query.where(or_(*(column.icontains(q, autoescape=True) for column in
                                  (Item.title, Item.description, Item.notes, Contact.name))))
    query = query.order_by(Item.status.in_(ACTIVE).desc(), Item.due_date.asc().nulls_last(),
                           Item.created_at.desc())
    rows, total = paginate(db, query, page, page_size)
    return {"items": serialize(db, user, rows), "total": total, "page": page, "page_size": page_size}


def save(db: Session, user: User, data: dict, item_id: uuid.UUID | None = None) -> dict:
    person, contacted = data.pop("person"), data.pop("last_contacted_on")
    if data["category_id"]:
        owned(db, Category, data["category_id"], user)
    item = owned(db, Item, item_id, user, lock=True) if item_id else Item(user_id=user.id)
    for field, value in data.items():
        setattr(item, field, value)
    item.contact_id = contact_named(db, user, person).id if person else None
    item.completed_at = (item.completed_at or utcnow()) if item.status == "completed" else None
    db.add(item)
    db.flush()
    detail = db.get(FollowUpDetail, item.id)
    if item.kind == "follow_up":
        if not detail:
            detail = FollowUpDetail(item_id=item.id, user_id=user.id)
            db.add(detail)
        detail.last_contacted_on = contacted
    elif detail:
        db.delete(detail)
    verb = "updated" if item_id else "created"
    activity.record(db, user.id, verb, item.kind, f"{verb.title()} {label(item)}: {item.title}", item.id)
    db.commit()
    return serialize(db, user, [item])[0]


def label(item: Item) -> str:
    return item.kind.replace("_", "-")


def set_done(db: Session, user: User, item_id: uuid.UUID, done: bool) -> dict:
    item = owned(db, Item, item_id, user, lock=True)
    if done != (item.status == "completed"):
        item.status = "completed" if done else "open"
        item.completed_at = utcnow() if done else None
        verb = "completed" if done else "reopened"
        activity.record(db, user.id, verb, item.kind,
                        f"{verb.title()} {label(item)}: {item.title}", item.id)
    db.commit()
    return serialize(db, user, [item])[0]


def log_contact(db: Session, user: User, item_id: uuid.UUID, next_date: date | None) -> dict:
    """Record that you got in touch today and, optionally, when to do it next."""
    item = owned(db, Item, item_id, user, lock=True)
    if item.kind != "follow_up":
        raise AppError(400, "not_follow_up", "Only follow-ups can log a contact.")
    detail = db.get(FollowUpDetail, item.id)
    if not detail:
        detail = FollowUpDetail(item_id=item.id, user_id=user.id)
        db.add(detail)
    detail.last_contacted_on = today(user)
    item.due_date, item.status, item.completed_at = next_date, "waiting", None
    activity.record(db, user.id, "updated", item.kind, f"Logged contact: {item.title}", item.id)
    db.commit()
    return serialize(db, user, [item])[0]


def delete(db: Session, user: User, item_id: uuid.UUID) -> None:
    item = owned(db, Item, item_id, user)
    activity.record(db, user.id, "deleted", item.kind, f"Deleted {label(item)}: {item.title}", item.id)
    db.delete(item)
    db.commit()
