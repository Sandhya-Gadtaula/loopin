import uuid

from sqlalchemy.orm import Session

from app.models import ActivityHistory


def record(db: Session, user_id: uuid.UUID, action: str, entity_type: str, summary: str,
           entity_id: uuid.UUID | None = None) -> None:
    """Add a history row. The caller commits, so the log and the change succeed or fail together."""
    db.add(ActivityHistory(user_id=user_id, action=action, entity_type=entity_type,
                           entity_id=entity_id, summary=summary[:200]))
