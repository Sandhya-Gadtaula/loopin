import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, BeforeValidator, Field, StringConstraints

Kind = Literal["commitment", "promise", "task", "payment", "renewal", "document", "follow_up", "other"]
Priority = Literal["low", "medium", "high"]
Status = Literal["open", "in_progress", "waiting", "completed", "cancelled"]


def blank_to_none(value):
    if isinstance(value, str) and not value.strip():
        return None
    return value


def text(limit: int):
    return Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=limit)]


def optional(kind):
    return Annotated[kind | None, BeforeValidator(blank_to_none)]


Title = text(160)
Person = text(80)
LongText = optional(text(4000))
Money = Annotated[Decimal, Field(gt=0, max_digits=14, decimal_places=2)]
Day = Annotated[date, Field(ge=date(1970, 1, 1), le=date(2200, 1, 1))]


class ItemIn(BaseModel):
    title: Title
    kind: Kind = "task"
    description: LongText = None
    notes: LongText = None
    category_id: optional(uuid.UUID) = None
    person: optional(Person) = None
    priority: Priority = "medium"
    status: Status = "open"
    due_date: optional(Day) = None
    amount: optional(Money) = None
    last_contacted_on: optional(Day) = None


class ContactIn(BaseModel):
    name: Person
    email: optional(text(254)) = None
    phone: optional(text(32)) = None
    notes: LongText = None


class CategoryIn(BaseModel):
    name: text(40)
    color: Annotated[str, StringConstraints(pattern=r"^#[0-9A-Fa-f]{6}$")] = "#8A7A6B"


class TransactionIn(BaseModel):
    direction: Literal["lent", "borrowed"]
    asset_type: Literal["money", "item"]
    person: Person
    amount: optional(Money) = None
    item_description: optional(text(200)) = None
    transaction_date: Day
    due_date: optional(Day) = None
    notes: LongText = None


class RepaymentIn(BaseModel):
    amount: Money
    paid_on: Day
    note: optional(text(200)) = None


class ReminderIn(BaseModel):
    title: Title
    notes: LongText = None
    remind_at: datetime  # wall-clock time in the user's time zone
    recurrence: Literal["none", "daily", "weekly", "monthly", "yearly"] = "none"
    recurrence_until: optional(Day) = None
    item_id: optional(uuid.UUID) = None
    transaction_id: optional(uuid.UUID) = None
