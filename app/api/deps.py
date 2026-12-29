"""Shared dependencies. Any route that takes CurrentUser is protected."""
from typing import Annotated

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core import security
from app.core.errors import AppError
from app.db.session import get_db
from app.models import User
from app.services import auth as auth_service

bearer = HTTPBearer(auto_error=False)
Db = Annotated[Session, Depends(get_db)]


def get_current_user(
    db: Db, credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)]
) -> User:
    ids = security.decode_access_token(credentials.credentials) if credentials else None
    if ids and auth_service.session_is_active(db, *ids):
        user = db.get(User, ids[0])
        if user:
            return user
    raise AppError(401, "not_authenticated", "Log in to continue.")


CurrentUser = Annotated[User, Depends(get_current_user)]
