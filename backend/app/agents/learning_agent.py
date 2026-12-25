from sqlalchemy.orm import Session

from app.services.learning_service import get_progress


def learning_overview(db: Session, user_id: int) -> dict[str, int | float | None]:
    return get_progress(db, user_id)