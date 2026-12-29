from typing import Annotated

from fastapi import APIRouter, Cookie, Request, Response

from app.api.deps import CurrentUser, Db
from app.core.config import get_settings
from app.core.errors import error_response
from app.core.rate_limit import login_limiter, password_limiter, register_limiter
from app.schemas.auth import LoginIn, PasswordIn, RegisterIn, SessionOut
from app.services import auth as service

router = APIRouter(prefix="/auth", tags=["auth"])

COOKIE = "loopin_refresh"
COOKIE_PATH = "/api/v1/auth"
RefreshCookie = Annotated[str | None, Cookie(alias=COOKIE)]


def set_cookie(response: Response, token: str) -> None:
    settings = get_settings()
    response.set_cookie(
        COOKIE, token, max_age=settings.refresh_token_days * 86400, path=COOKIE_PATH,
        httponly=True, secure=settings.is_production, samesite="lax",
    )


def client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


@router.post("/register", response_model=SessionOut, status_code=201)
def register(body: RegisterIn, request: Request, response: Response, db: Db):
    register_limiter.hit(client_ip(request))
    user = service.register(db, **body.model_dump())
    access, refresh = service.start_session(db, user.id)
    set_cookie(response, refresh)
    return {"access_token": access, "user": user}


@router.post("/login", response_model=SessionOut)
def login(body: LoginIn, request: Request, response: Response, db: Db):
    key = f"{client_ip(request)}:{body.email.lower()}"
    login_limiter.hit(key)
    user = service.authenticate(db, body.email, body.password)
    login_limiter.reset(key)
    access, refresh = service.start_session(db, user.id)
    set_cookie(response, refresh)
    return {"access_token": access, "user": user}


@router.post("/refresh", response_model=SessionOut)
def refresh_session(response: Response, db: Db, token: RefreshCookie = None):
    if not token:
        return error_response(401, "session_expired", "Log in to continue.")
    user, access, new_refresh = service.rotate_session(db, token)
    set_cookie(response, new_refresh)
    return {"access_token": access, "user": user}


@router.post("/logout", status_code=204)
def logout(response: Response, db: Db, token: RefreshCookie = None):
    if token:
        service.end_session(db, token)
    response.delete_cookie(COOKIE, path=COOKIE_PATH)


@router.post("/logout-all", status_code=204)
def logout_all(response: Response, user: CurrentUser, db: Db):
    service.end_all_sessions(db, user.id)
    response.delete_cookie(COOKIE, path=COOKIE_PATH)


@router.post("/change-password", status_code=204)
def change_password(body: PasswordIn, response: Response, user: CurrentUser, db: Db):
    password_limiter.hit(str(user.id))
    service.change_password(db, user, body.current_password, body.new_password)
    response.delete_cookie(COOKIE, path=COOKIE_PATH)
