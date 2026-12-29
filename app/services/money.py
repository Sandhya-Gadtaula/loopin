"""Borrow & Lend. Outstanding balance is always calculated from repayments."""
import uuid
from decimal import Decimal

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models import Contact, Repayment, Transaction, User
from app.services import activity
from app.services.common import contact_named, owned, paginate, today, utcnow


def invalid(field: str, message: str) -> AppError:
    return AppError(422, "validation_error", message, {field: message})


def repaid_total(db: Session, txn_id: uuid.UUID) -> Decimal:
    return db.scalar(select(func.coalesce(func.sum(Repayment.amount), 0))
                     .where(Repayment.transaction_id == txn_id))


def serialize(db: Session, user: User, rows: list[Transaction]) -> list[dict]:
    contacts = dict(db.execute(select(Contact.id, Contact.name).where(Contact.user_id == user.id)).all())
    repayments: dict = {}
    for r in db.scalars(select(Repayment).where(Repayment.transaction_id.in_([t.id for t in rows]))
                        .order_by(Repayment.paid_on, Repayment.created_at)):
        repayments.setdefault(r.transaction_id, []).append(
            {"id": r.id, "amount": r.amount, "paid_on": r.paid_on, "note": r.note})
    now = today(user)
    result = []
    for t in rows:
        paid = sum((r["amount"] for r in repayments.get(t.id, [])), Decimal(0))
        outstanding = None
        if t.amount is not None:
            outstanding = Decimal(0) if t.settled_at else t.amount - paid
        status = "settled" if t.settled_at else "partial" if paid else "open"
        result.append({
            "id": t.id, "direction": t.direction, "asset_type": t.asset_type,
            "person": contacts.get(t.contact_id), "amount": t.amount, "currency": t.currency,
            "item_description": t.item_description, "transaction_date": t.transaction_date,
            "due_date": t.due_date, "notes": t.notes, "status": status, "repaid": paid,
            "outstanding": outstanding, "repayments": repayments.get(t.id, []),
            "overdue": bool(not t.settled_at and t.due_date and t.due_date < now),
        })
    return result


def one(db: Session, user: User, txn: Transaction) -> dict:
    return serialize(db, user, [txn])[0]


def describe(txn: Transaction) -> str:
    return f"{txn.currency} {txn.amount:,.2f}" if txn.asset_type == "money" else txn.item_description


def search(db: Session, user: User, *, direction=None, status=None, person=None, q=None,
           start=None, end=None, overdue=False, page=1, page_size=20) -> dict:
    query = (select(Transaction).join(Contact, Contact.id == Transaction.contact_id)
             .where(Transaction.user_id == user.id))
    if direction:
        query = query.where(Transaction.direction == direction)
    if status == "active":
        query = query.where(Transaction.settled_at.is_(None))
    elif status == "completed":
        query = query.where(Transaction.settled_at.is_not(None))
    if person:
        query = query.where(Contact.name.icontains(person, autoescape=True))
    if q:
        query = query.where(or_(*(c.icontains(q, autoescape=True) for c in
                                  (Contact.name, Transaction.item_description, Transaction.notes))))
    if start:
        query = query.where(Transaction.due_date >= start)
    if end:
        query = query.where(Transaction.due_date <= end)
    if overdue:
        query = query.where(Transaction.settled_at.is_(None), Transaction.due_date < today(user))
    query = query.order_by(Transaction.settled_at.is_not(None), Transaction.due_date.asc().nulls_last(),
                           Transaction.transaction_date.desc())
    rows, total = paginate(db, query, page, page_size)
    return {"items": serialize(db, user, rows), "total": total, "page": page, "page_size": page_size}


def save(db: Session, user: User, data: dict, txn_id: uuid.UUID | None = None) -> dict:
    money = data["asset_type"] == "money"
    if money and data["amount"] is None:
        raise invalid("amount", "Enter an amount.")
    if not money and not data["item_description"]:
        raise invalid("item_description", "Describe the item.")
    if data["due_date"] and data["due_date"] < data["transaction_date"]:
        raise invalid("due_date", "The return date cannot be before the start date.")
    person = data.pop("person")
    txn = owned(db, Transaction, txn_id, user, lock=True) if txn_id else Transaction(user_id=user.id)
    paid = repaid_total(db, txn.id) if txn_id else Decimal(0)
    if paid and (not money or data["amount"] < paid):
        raise invalid("amount", f"{paid} has already been repaid, so this cannot be lower.")
    if paid:
        first = db.scalar(select(func.min(Repayment.paid_on)).where(Repayment.transaction_id == txn.id))
        if data["transaction_date"] > first:
            raise invalid("transaction_date", "This is after the first repayment.")
    data["item_description"] = None if money else data["item_description"]
    data["amount"] = data["amount"] if money else None
    was_money = txn.asset_type == "money"
    for field, value in data.items():
        setattr(txn, field, value)
    txn.currency = (txn.currency or user.currency) if money else None
    txn.contact_id = contact_named(db, user, person).id
    if txn_id and money and paid:
        txn.settled_at = (txn.settled_at or utcnow()) if paid >= data["amount"] else None
    elif txn_id and money != was_money:
        txn.settled_at = None
    db.add(txn)
    db.flush()
    verb = "updated" if txn_id else "created"
    activity.record(db, user.id, verb, "loan",
                    f"{verb.title()}: {txn.direction} {describe(txn)} ({person})", txn.id)
    db.commit()
    return one(db, user, txn)


def add_repayment(db: Session, user: User, txn_id: uuid.UUID, data: dict) -> dict:
    txn = owned(db, Transaction, txn_id, user, lock=True)  # lock stops double repayment
    if txn.asset_type != "money":
        raise invalid("amount", "Items are marked returned, not repaid.")
    if txn.settled_at:
        raise invalid("amount", "This is already settled.")
    outstanding = txn.amount - repaid_total(db, txn.id)
    if data["amount"] > outstanding:
        raise invalid("amount", f"Only {outstanding} is outstanding.")
    if data["paid_on"] < txn.transaction_date:
        raise invalid("paid_on", "This is before the loan started.")
    db.add(Repayment(user_id=user.id, transaction_id=txn.id, **data))
    if data["amount"] == outstanding:
        txn.settled_at = utcnow()
    activity.record(db, user.id, "repayment", "loan",
                    f"Recorded a repayment of {txn.currency} {data['amount']:,.2f}", txn.id)
    db.commit()
    return one(db, user, txn)


def delete_repayment(db: Session, user: User, repayment_id: uuid.UUID) -> dict:
    repayment = owned(db, Repayment, repayment_id, user)
    txn = owned(db, Transaction, repayment.transaction_id, user, lock=True)
    db.delete(repayment)
    txn.settled_at = None
    activity.record(db, user.id, "deleted", "loan",
                    f"Removed a repayment of {txn.currency} {repayment.amount:,.2f}", txn.id)
    db.commit()
    return one(db, user, txn)


def set_settled(db: Session, user: User, txn_id: uuid.UUID, settled: bool) -> dict:
    """Mark returned/paid in full, or reopen."""
    txn = owned(db, Transaction, txn_id, user, lock=True)
    if settled and not txn.settled_at:
        if txn.asset_type == "money":
            remaining = txn.amount - repaid_total(db, txn.id)
            if remaining > 0:  # keep the books complete: record the final payment
                db.add(Repayment(user_id=user.id, transaction_id=txn.id, amount=remaining,
                                 paid_on=max(today(user), txn.transaction_date), note="Settled in full"))
        txn.settled_at = utcnow()
        activity.record(db, user.id, "completed", "loan", f"Settled: {describe(txn)}", txn.id)
    elif not settled and txn.settled_at:
        if txn.asset_type == "money" and repaid_total(db, txn.id) >= txn.amount:
            raise AppError(400, "fully_repaid", "Remove a repayment to reopen this.")
        txn.settled_at = None
        activity.record(db, user.id, "reopened", "loan", f"Reopened: {describe(txn)}", txn.id)
    db.commit()
    return one(db, user, txn)


def delete(db: Session, user: User, txn_id: uuid.UUID) -> None:
    txn = owned(db, Transaction, txn_id, user)
    activity.record(db, user.id, "deleted", "loan", f"Deleted: {describe(txn)}", txn.id)
    db.delete(txn)
    db.commit()
