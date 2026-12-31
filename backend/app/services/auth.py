"""Business rules for accounts and sessions. No HTTP code in here."""
import logging
import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core import security
from app.core.config import get_settings
from app.core.errors import AppError
from app.models import Category, RefreshToken, User
from app.services import activity

log = logging.getLogger("loopin.auth")

DEFAULT_CATEGORIES = (
    ("Personal", "#8C4A5A"), ("Work", "#6B6257"), ("Money", "#8A6A2F"),
    ("Study", "#5F6B4E"), ("Home", "#9C6B4E"),
)


def now() -> datetime:
    return datetime.now(timezone.utc)


def session_expired() -> AppError:
    return AppError(401, "session_expired", "Your session has ended. Log in again.")


def register(db: Session, *, name: str, email: str, password: str, timezone: str, currency: str) -> User:
    user = User(name=name, email=email.lower(), password_hash=security.hash_password(password),
                timezone=timezone, currency=currency)
    db.add(user)
    try:
        db.flush()  # the unique index rejects duplicate emails, even under concurrency
    except IntegrityError:
        db.rollback()
        message = "An account with this email already exists."
        raise AppError(409, "email_taken", message, {"email": message}) from None
    db.add_all(Category(user_id=user.id, name=n, color=c) for n, c in DEFAULT_CATEGORIES)
    activity.record(db, user.id, "created", "account", "Created your LOOPIN account", user.id)
    db.commit()
    db.refresh(user)
    log.info("Registered user %s", user.id)
    return user


def authenticate(db: Session, email: str, password: str) -> User:
    user = db.scalar(select(User).where(func.lower(User.email) == email.lower()))
    ok = security.verify_password(password, user.password_hash if user else security.DUMMY_HASH)
    if not user or not ok:
        raise AppError(401, "invalid_credentials", "Email or password is incorrect.")
    return user


def start_session(db: Session, user_id: uuid.UUID, family_id: uuid.UUID | None = None) -> tuple[str, str]:
    """Return (access_token, refresh_token). Only the refresh token's hash is stored."""
    family_id = family_id or uuid.uuid4()
    refresh = security.new_refresh_token()
    db.add(RefreshToken(
        user_id=user_id, family_id=family_id, token_hash=security.hash_token(refresh),
        expires_at=now() + timedelta(days=get_settings().refresh_token_days),
    ))
    db.commit()
    return security.create_access_token(user_id, family_id), refresh


def _revoke(db: Session, *conditions) -> None:
    db.execute(update(RefreshToken).where(*conditions, RefreshToken.revoked_at.is_(None))
               .values(revoked_at=now()))


def rotate_session(db: Session, refresh: str) -> tuple[User, str, str]:
    row = db.scalar(select(RefreshToken)
                    .where(RefreshToken.token_hash == security.hash_token(refresh))
                    .with_for_update())
    if not row or row.expires_at <= now():
        raise session_expired()
    if row.revoked_at:
        # A used token came back: assume it was stolen and end that whole login.
        log.warning("Refresh token reuse for user %s", row.user_id)
        _revoke(db, RefreshToken.family_id == row.family_id)
        db.commit()
        raise session_expired()
    row.revoked_at = now()
    access, new_refresh = start_session(db, row.user_id, row.family_id)
    return db.get(User, row.user_id), access, new_refresh


def end_session(db: Session, refresh: str) -> None:
    family = db.scalar(select(RefreshToken.family_id)
                       .where(RefreshToken.token_hash == security.hash_token(refresh)))
    if family:
        _revoke(db, RefreshToken.family_id == family)
        db.commit()


def end_all_sessions(db: Session, user_id: uuid.UUID) -> None:
    _revoke(db, RefreshToken.user_id == user_id)
    db.commit()


def session_is_active(db: Session, user_id: uuid.UUID, family_id: uuid.UUID) -> bool:
    return db.scalar(select(RefreshToken.id).where(
        RefreshToken.user_id == user_id, RefreshToken.family_id == family_id,
        RefreshToken.revoked_at.is_(None), RefreshToken.expires_at > now(),
    ).limit(1)) is not None


def update_profile(db: Session, user: User, *, name: str, timezone: str, currency: str) -> User:
    user.name, user.timezone, user.currency = name, timezone, currency
    activity.record(db, user.id, "updated", "account", "Updated your profile", user.id)
    db.commit()
    db.refresh(user)
    return user


def change_password(db: Session, user: User, current: str, new: str) -> None:
    if not security.verify_password(current, user.password_hash):
        message = "That is not your current password."
        raise AppError(400, "wrong_password", message, {"current_password": message})
    user.password_hash = security.hash_password(new)
    activity.record(db, user.id, "updated", "account", "Changed your password", user.id)
    _revoke(db, RefreshToken.user_id == user.id)  # signs out every device
    db.commit()
