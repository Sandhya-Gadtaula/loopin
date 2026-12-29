"""Items, people, categories, loans and reminders."""
import uuid
from datetime import date

from fastapi import APIRouter, Query
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from app.api.deps import CurrentUser, Db
from app.core.errors import AppError
from app.models import Category, Contact, Transaction
from app.schemas.records import (CategoryIn, ContactIn, ItemIn, ReminderIn, RepaymentIn, TransactionIn)
from app.services import items, money, reminders
from app.services.common import owned

router = APIRouter(tags=["records"])
Page = Query(1, ge=1)
Size = Query(20, ge=1, le=100)


# ---- items (commitments and follow-ups) ----
@router.get("/items")
def list_items(user: CurrentUser, db: Db, kind: str | None = None, category: uuid.UUID | None = None,
               priority: str | None = None, status: str | None = None, start: date | None = None,
               end: date | None = None, person: str | None = None, overdue: bool = False,
               q: str | None = None, page: int = Page, page_size: int = Size):
    return items.search(db, user, kind=kind, category=category, priority=priority, status=status,
                        start=start, end=end, person=person, overdue=overdue, q=q,
                        page=page, page_size=page_size)


@router.post("/items", status_code=201)
def create_item(body: ItemIn, user: CurrentUser, db: Db):
    return items.save(db, user, body.model_dump())


@router.put("/items/{item_id}")
def update_item(item_id: uuid.UUID, body: ItemIn, user: CurrentUser, db: Db):
    return items.save(db, user, body.model_dump(), item_id)


@router.post("/items/{item_id}/complete")
def complete_item(item_id: uuid.UUID, user: CurrentUser, db: Db):
    return items.set_done(db, user, item_id, True)


@router.post("/items/{item_id}/reopen")
def reopen_item(item_id: uuid.UUID, user: CurrentUser, db: Db):
    return items.set_done(db, user, item_id, False)


class ContactLog(BaseModel):
    next_date: date | None = None


@router.post("/items/{item_id}/log-contact")
def log_contact(item_id: uuid.UUID, body: ContactLog, user: CurrentUser, db: Db):
    return items.log_contact(db, user, item_id, body.next_date)


@router.delete("/items/{item_id}", status_code=204)
def delete_item(item_id: uuid.UUID, user: CurrentUser, db: Db):
    items.delete(db, user, item_id)


# ---- people and categories ----
def named_routes(path: str, model, schema, noun: str):
    def out(row):
        return {"id": row.id, **{f: getattr(row, f) for f in schema.model_fields}}

    def check_unique(db, user, name, ignore=None):
        query = select(model.id).where(model.user_id == user.id, func.lower(model.name) == func.lower(name))
        if ignore:
            query = query.where(model.id != ignore)
        if db.scalar(query.limit(1)):
            message = f"You already have a {noun} with this name."
            raise AppError(409, "name_taken", message, {"name": message})

    @router.get(path, name=f"list_{noun}")
    def list_all(user: CurrentUser, db: Db):
        return [out(r) for r in db.scalars(select(model).where(model.user_id == user.id)
                                           .order_by(func.lower(model.name)))]

    def save(db, user, body, row):
        check_unique(db, user, body.name, row.id)
        for field, value in body.model_dump().items():
            setattr(row, field, value)
        db.add(row)
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            raise AppError(409, "name_taken", f"You already have a {noun} with this name.") from None
        return out(row)

    @router.post(path, status_code=201, name=f"create_{noun}")
    def create(body: schema, user: CurrentUser, db: Db):
        return save(db, user, body, model(user_id=user.id))

    @router.put(path + "/{row_id}", name=f"update_{noun}")
    def update(row_id: uuid.UUID, body: schema, user: CurrentUser, db: Db):
        return save(db, user, body, owned(db, model, row_id, user))

    @router.delete(path + "/{row_id}", status_code=204, name=f"delete_{noun}")
    def remove(row_id: uuid.UUID, user: CurrentUser, db: Db):
        row = owned(db, model, row_id, user)
        if model is Contact and db.scalar(select(Transaction.id).where(Transaction.contact_id == row.id).limit(1)):
            raise AppError(409, "has_loans", "This person has borrow or lend records. Delete those first.")
        db.delete(row)
        db.commit()


named_routes("/contacts", Contact, ContactIn, "person")
named_routes("/categories", Category, CategoryIn, "category")


# ---- borrow and lend ----
@router.get("/transactions")
def list_transactions(user: CurrentUser, db: Db, direction: str | None = None, status: str | None = None,
                      person: str | None = None, q: str | None = None, start: date | None = None,
                      end: date | None = None, overdue: bool = False,
                      page: int = Page, page_size: int = Size):
    return money.search(db, user, direction=direction, status=status, person=person, q=q,
                        start=start, end=end, overdue=overdue, page=page, page_size=page_size)


@router.post("/transactions", status_code=201)
def create_transaction(body: TransactionIn, user: CurrentUser, db: Db):
    return money.save(db, user, body.model_dump())


@router.put("/transactions/{txn_id}")
def update_transaction(txn_id: uuid.UUID, body: TransactionIn, user: CurrentUser, db: Db):
    return money.save(db, user, body.model_dump(), txn_id)


@router.delete("/transactions/{txn_id}", status_code=204)
def delete_transaction(txn_id: uuid.UUID, user: CurrentUser, db: Db):
    money.delete(db, user, txn_id)


@router.post("/transactions/{txn_id}/settle")
def settle(txn_id: uuid.UUID, user: CurrentUser, db: Db):
    return money.set_settled(db, user, txn_id, True)


@router.post("/transactions/{txn_id}/reopen")
def reopen_transaction(txn_id: uuid.UUID, user: CurrentUser, db: Db):
    return money.set_settled(db, user, txn_id, False)


@router.post("/transactions/{txn_id}/repayments", status_code=201)
def add_repayment(txn_id: uuid.UUID, body: RepaymentIn, user: CurrentUser, db: Db):
    return money.add_repayment(db, user, txn_id, body.model_dump())


@router.delete("/repayments/{repayment_id}")
def delete_repayment(repayment_id: uuid.UUID, user: CurrentUser, db: Db):
    return money.delete_repayment(db, user, repayment_id)


# ---- reminders and notifications ----
@router.get("/reminders")
def list_reminders(user: CurrentUser, db: Db, status: str = "active", q: str | None = None,
                   page: int = Page, page_size: int = Size):
    return reminders.search(db, user, status=status, q=q, page=page, page_size=page_size)


@router.post("/reminders", status_code=201)
def create_reminder(body: ReminderIn, user: CurrentUser, db: Db):
    return reminders.save(db, user, body.model_dump())


@router.put("/reminders/{reminder_id}")
def update_reminder(reminder_id: uuid.UUID, body: ReminderIn, user: CurrentUser, db: Db):
    return reminders.save(db, user, body.model_dump(), reminder_id)


@router.post("/reminders/{reminder_id}/complete")
def complete_reminder(reminder_id: uuid.UUID, user: CurrentUser, db: Db):
    return reminders.complete(db, user, reminder_id)


@router.delete("/reminders/{reminder_id}", status_code=204)
def delete_reminder(reminder_id: uuid.UUID, user: CurrentUser, db: Db):
    reminders.delete(db, user, reminder_id)


@router.get("/notifications")
def list_notifications(user: CurrentUser, db: Db):
    return reminders.notifications(db, user)


@router.post("/notifications/read-all", status_code=204)
def read_notifications(user: CurrentUser, db: Db):
    reminders.mark_all_read(db, user)
