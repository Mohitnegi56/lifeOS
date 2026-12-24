
from datetime import datetime, timezone, date, time, timedelta

from sqlalchemy.orm import Session

from app.models.task import Task
from app.schemas.task import TaskCreate, TaskUpdate

def validate_schedule(start_at, end_at):
    if (start_at is None) != (end_at is None):
        raise ValueError("Both schedule start and end times are required.")

    if start_at is not None and end_at <= start_at:
        raise ValueError("Schedule end time must be after start time.")


def create_task(db: Session, user_id: int, data: TaskCreate):
    validate_schedule(data.scheduled_start_at, data.scheduled_end_at)
    if data.reminder_enabled and data.due_at is None:
        raise ValueError("A deadline is required to enable a task reminder.")

    task = Task(
        user_id=user_id,
        title=data.title,
        description=data.description,
        priority=data.priority,
        due_at=data.due_at,
        scheduled_start_at=data.scheduled_start_at,
        scheduled_end_at=data.scheduled_end_at,
        reminder_enabled=data.reminder_enabled
    )

    db.add(task)
    db.commit()
    db.refresh(task)

    return task


def get_tasks(
    db: Session,
    user_id: int,
    status: str | None = None,
    priority: str | None = None,
    search: str | None = None,
    due_date: date | None = None,
    utc_offset_minutes: int = 0
):
    query = db.query(Task).filter(Task.user_id == user_id)

    if status:
        query = query.filter(Task.status == status)

    if priority:
        query = query.filter(Task.priority == priority)

    if search:
        query = query.filter(Task.title.ilike(f"%{search}%"))

    if due_date:
        start = datetime.combine(
            due_date,
            time.min,
            tzinfo=timezone.utc
        ) + timedelta(minutes=utc_offset_minutes)
        end = start + timedelta(days=1)
        query = query.filter(Task.due_at >= start, Task.due_at < end)

    return query.order_by(Task.created_at.desc()).all()


def get_task(db: Session, user_id: int, task_id: int):
    return db.query(Task).filter(
        Task.id == task_id,
        Task.user_id == user_id
    ).first()


def update_task(db: Session, task: Task, data: TaskUpdate):
    updates = data.model_dump(exclude_unset=True)
    reminder_enabled = updates.get("reminder_enabled", task.reminder_enabled)
    due_at = updates.get("due_at", task.due_at)
    if reminder_enabled and due_at is None:
        raise ValueError("A deadline is required to enable a task reminder.")

    reminder_schedule_changed = (
        ("due_at" in updates and updates["due_at"] != task.due_at)
        or (
            updates.get("reminder_enabled") is True
            and not task.reminder_enabled
        )
    )

    validate_schedule(
        updates.get("scheduled_start_at", task.scheduled_start_at),
        updates.get("scheduled_end_at", task.scheduled_end_at)
    )

    for field, value in updates.items():
        setattr(task, field, value)

    if reminder_schedule_changed:
        task.reminder_sent_at = None

    if "status" in updates:
        if updates["status"] == "completed":
            if task.completed_at is None:
                task.completed_at = datetime.now(timezone.utc)
        else:
            task.completed_at = None

    db.commit()
    db.refresh(task)

    return task


def delete_task(db: Session, task: Task):
    db.delete(task)
    db.commit()

    return True

def get_daily_schedule(db: Session, user_id: int, schedule_date: date):
    start = datetime.combine(
        schedule_date,
        time.min,
        tzinfo=timezone.utc
    )
    end = start + timedelta(days=1)

    return db.query(Task).filter(
        Task.user_id == user_id,
        Task.scheduled_start_at >= start,
        Task.scheduled_start_at < end
    ).order_by(Task.scheduled_start_at.asc()).all()
