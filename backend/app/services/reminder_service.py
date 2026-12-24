import asyncio
import logging
import smtplib
import ssl
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage

from sqlalchemy.exc import SQLAlchemyError

from app.config import settings
from app.database import SessionLocal
from app.models.task import Task


logger = logging.getLogger(__name__)
REMINDER_LEAD_TIME = timedelta(minutes=15)


def smtp_configuration_error() -> str | None:
    required_settings = {
        "SMTP_HOST": settings.SMTP_HOST,
        "SMTP_FROM_EMAIL": settings.SMTP_FROM_EMAIL
    }
    missing = [key for key, value in required_settings.items() if not value]
    if missing:
        return f"Missing SMTP settings: {', '.join(missing)}"
    if bool(settings.SMTP_USERNAME) != bool(settings.SMTP_PASSWORD):
        return "SMTP_USERNAME and SMTP_PASSWORD must be configured together."
    return None


def _send_email(recipient: str, subject: str, body: str) -> None:
    message = EmailMessage()
    message["From"] = settings.SMTP_FROM_EMAIL
    message["To"] = recipient
    message["Subject"] = subject
    message.set_content(body)

    with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=15) as smtp:
        if settings.SMTP_USE_TLS:
            smtp.starttls(context=ssl.create_default_context())
        if settings.SMTP_USERNAME:
            smtp.login(settings.SMTP_USERNAME, settings.SMTP_PASSWORD)
        smtp.send_message(message)


def _send_due_reminders() -> None:
    now = datetime.now(timezone.utc)
    reminder_deadline = now + REMINDER_LEAD_TIME
    with SessionLocal() as db:
        task_ids = [
            task_id
            for (task_id,) in db.query(Task.id)
            .filter(
                Task.reminder_enabled.is_(True),
                Task.reminder_sent_at.is_(None),
                Task.due_at > now,
                Task.due_at <= reminder_deadline,
                Task.status.notin_(("completed", "cancelled"))
            )
            .order_by(Task.due_at.asc())
            .all()
        ]

    for task_id in task_ids:
        with SessionLocal() as db:
            task = (
                db.query(Task)
                .filter(Task.id == task_id)
                .with_for_update(skip_locked=True)
                .first()
            )
            if (
                task is None
                or not task.reminder_enabled
                or task.reminder_sent_at is not None
                or task.due_at is None
                or task.status in ("completed", "cancelled")
            ):
                continue

            now = datetime.now(timezone.utc)
            due_at = task.due_at
            if due_at.tzinfo is None:
                due_at = due_at.replace(tzinfo=timezone.utc)
            if not now < due_at <= now + REMINDER_LEAD_TIME:
                continue

            due_at = due_at.astimezone(timezone.utc)
            body = (
                f'Task "{task.title}" is due at '
                f'{due_at.strftime("%Y-%m-%d %H:%M UTC")}.'
            )
            _send_email(
                task.user.email,
                f"LifeOS reminder: {task.title}",
                body
            )
            task.reminder_sent_at = now
            db.commit()
            logger.info("Sent task reminder for task_id=%s", task.id)


async def run_reminder_scheduler() -> None:
    configuration_error = smtp_configuration_error()
    if configuration_error:
        logger.warning(
            "Task email reminders are disabled. %s",
            configuration_error
        )
        return

    while True:
        try:
            await asyncio.to_thread(_send_due_reminders)
        except (SQLAlchemyError, smtplib.SMTPException, OSError, ValueError):
            logger.exception("Task reminder check failed; it will retry.")
        await asyncio.sleep(settings.REMINDER_POLL_SECONDS)
