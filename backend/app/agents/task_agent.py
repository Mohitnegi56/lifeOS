import re
from datetime import date

from sqlalchemy.orm import Session

from app.models.task import Task


def task_overview(db: Session, user_id: int) -> dict[str, object]:
    tasks = (
        db.query(Task)
        .filter(Task.user_id == user_id)
        .order_by(Task.due_at.asc().nullslast(), Task.created_at.desc())
        .limit(20)
        .all()
    )
    active = [
        task for task in tasks
        if task.status not in {"completed", "cancelled"}
    ]
    return {
        "open_count": len(active),
        "due_today_count": sum(
            task.due_at is not None
            and task.due_at.date() == date.today()
            for task in active
        ),
        "tasks": [
            {
                "title": task.title,
                "status": task.status,
                "priority": task.priority,
                "due_at": task.due_at.isoformat() if task.due_at else None,
            }
            for task in active[:10]
        ],
    }


def task_creation_proposal(message: str) -> dict[str, str] | None:
    match = re.match(
        r"^\s*(?:please\s+)?(?:create|add|make)\s+(?:a\s+)?task\s*:?\s*(.{2,200})\s*$",
        message,
        re.IGNORECASE,
    )
    if not match:
        return None
    return {"title": match.group(1).strip()}
