"""The database itself must refuse bad data, whatever the application does."""
from datetime import date, datetime, timezone

import pytest
from sqlalchemy.exc import IntegrityError

from app.models import Contact, Item, Repayment, Transaction, User


def make_user(db, email):
    user = User(name="U", email=email, password_hash="x")
    db.add(user)
    db.commit()
    return user


def rejected(db, row):
    db.add(row)
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()


def test_cannot_link_to_another_users_contact(db):
    a, b = make_user(db, "a@x.com"), make_user(db, "b@x.com")
    contact = Contact(user_id=a.id, name="Ravi")
    db.add(contact)
    db.commit()
    rejected(db, Item(user_id=b.id, title="Sneaky", contact_id=contact.id))


def test_deleting_a_contact_keeps_the_item(db):
    user = make_user(db, "a@x.com")
    contact = Contact(user_id=user.id, name="Ravi")
    db.add(contact)
    db.commit()
    item = Item(user_id=user.id, title="Call Ravi", contact_id=contact.id)
    db.add(item)
    db.commit()
    db.delete(contact)
    db.commit()
    db.refresh(item)
    assert item.contact_id is None and item.user_id == user.id


def test_completed_items_need_a_completion_time(db):
    user = make_user(db, "a@x.com")
    rejected(db, Item(user_id=user.id, title="Done?", status="completed"))


def test_repayments_cannot_exceed_the_loan(db):
    user = make_user(db, "a@x.com")
    contact = Contact(user_id=user.id, name="Ravi")
    db.add(contact)
    db.commit()
    loan = Transaction(user_id=user.id, contact_id=contact.id, direction="lent", asset_type="money",
                       amount=1000, currency="NPR", transaction_date=date(2026, 1, 1))
    db.add(loan)
    db.commit()

    def repay(amount):
        return Repayment(user_id=user.id, transaction_id=loan.id, amount=amount,
                         paid_on=datetime.now(timezone.utc).date())

    db.add(repay(600))
    db.commit()
    rejected(db, repay(500))
    db.add(repay(400))
    db.commit()


def test_deleting_a_user_removes_everything(db):
    user = make_user(db, "a@x.com")
    contact = Contact(user_id=user.id, name="Ravi")
    db.add(contact)
    db.commit()
    db.add(Transaction(user_id=user.id, contact_id=contact.id, direction="lent", asset_type="item",
                       item_description="Book", transaction_date=date(2026, 1, 1)))
    db.commit()
    db.delete(user)
    db.commit()
    assert db.query(Contact).count() == 0 and db.query(Transaction).count() == 0
