from datetime import date

from fastapi import APIRouter, Query
from sqlalchemy import select

from app.api.deps import CurrentUser, Db
from app.models import ActivityHistory
from app.services import insights
from app.services.common import paginate

router = APIRouter(tags=["insights"])


@router.get("/dashboard")
def dashboard(user: CurrentUser, db: Db):
    return insights.dashboard(db, user)


@router.get("/calendar")
def calendar_events(start: date, end: date, user: CurrentUser, db: Db):
    return insights.calendar_events(db, user, start, end)


@router.get("/activity")
def activity(user: CurrentUser, db: Db, page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100)):
    query = (select(ActivityHistory).where(ActivityHistory.user_id == user.id)
             .order_by(ActivityHistory.created_at.desc()))
    rows, total = paginate(db, query, page, page_size)
    return {"items": [{"id": a.id, "summary": a.summary, "action": a.action, "created_at": a.created_at}
                      for a in rows], "total": total, "page": page, "page_size": page_size}
