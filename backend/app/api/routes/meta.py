from fastapi import APIRouter
from sqlalchemy import text

from app.api.deps import Db
from app.schemas.auth import CURRENCIES

router = APIRouter(tags=["meta"])


@router.get("/health")
def health(db: Db):
    db.execute(text("SELECT 1"))
    return {"status": "ok"}


@router.get("/meta/currencies")
def currencies():
    return list(CURRENCIES)
