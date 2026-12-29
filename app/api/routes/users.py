from fastapi import APIRouter

from app.api.deps import CurrentUser, Db
from app.schemas.auth import ProfileIn, UserOut
from app.services import auth as service

router = APIRouter(prefix="/users", tags=["users"])


@router.get("/me", response_model=UserOut)
def read_me(user: CurrentUser):
    return user


@router.patch("/me", response_model=UserOut)
def update_me(body: ProfileIn, user: CurrentUser, db: Db):
    return service.update_profile(db, user, **body.model_dump())
