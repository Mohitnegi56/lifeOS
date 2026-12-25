from collections import defaultdict
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.ml.evaluation import evaluate_analytics_models
from app.ml.productivity_clustering import cluster_productivity_days
from app.ml.recommendations import recommend_learning_actions
from app.ml.spending_forecast import forecast_monthly_spending
from app.models.expense import Expense
from app.models.learning import Learning
from app.models.learning_quiz import LearningQuiz
from app.models.learning_session import LearningSession
from app.models.quiz_attempt import QuizAttempt
from app.models.revision_schedule import RevisionSchedule
from app.models.task import Task


ANALYTICS_HISTORY_MONTHS = 6
PRODUCTIVITY_WINDOW_DAYS = 30
MAX_LABELED_EXPENSES = 500


def get_dashboard_analytics(db: Session, user_id: int) -> dict[str, object]:
    today = date.today()
    monthly_history = _monthly_expense_history(db, user_id, today)
    observed_months = sum(amount > 0 for _, amount in monthly_history)
    forecast = forecast_monthly_spending(monthly_history)
    if observed_months < 3:
        forecast.update(
            status="insufficient_history",
            forecast_amount=None,
            method="insufficient_history",
            observed_months=observed_months,
        )
    else:
        forecast.update(status="ready", observed_months=observed_months)

    daily_activity = _daily_productivity_activity(db, user_id, today)
    productivity = cluster_productivity_days(daily_activity)
    learning_context = _learning_context(db, user_id, today)
    recommendations = recommend_learning_actions(
        learning_context["topics"],
        learning_context["overdue_revisions"],
        learning_context["quiz_averages"],
        today,
    )
    labeled_expenses = _labeled_expense_examples(db, user_id)
    evaluation = evaluate_analytics_models(
        labeled_expenses,
        monthly_history,
        daily_activity=daily_activity,
        learning_inputs={
            **learning_context,
            "today": today,
            "recommendations": recommendations,
        },
    )
    if observed_months < 4:
        evaluation["spending_forecast"] = {
            "available": False,
            "mae": None,
            "backtest_months": 0,
            "reason": "At least four months with spending are needed for evaluation.",
        }

    return {
        "generated_at": datetime.now(timezone.utc),
        "spending_forecast": forecast,
        "productivity": productivity,
        "learning_recommendations": recommendations,
        "model_evaluation": evaluation,
    }


def _monthly_expense_history(
    db: Session,
    user_id: int,
    today: date,
) -> list[tuple[str, float]]:
    current_month = today.replace(day=1)
    first_month = _shift_month(current_month, -(ANALYTICS_HISTORY_MONTHS - 1))
    rows = (
        db.query(Expense.transaction_date, Expense.amount)
        .filter(
            Expense.user_id == user_id,
            Expense.transaction_type == "expense",
            Expense.transaction_date >= first_month,
            Expense.transaction_date <= today,
        )
        .all()
    )
    totals: dict[str, Decimal] = defaultdict(Decimal)
    for transaction_date, amount in rows:
        key = f"{transaction_date.year:04d}-{transaction_date.month:02d}"
        totals[key] += Decimal(amount)

    history = []
    for offset in range(ANALYTICS_HISTORY_MONTHS):
        month = _shift_month(first_month, offset)
        key = f"{month.year:04d}-{month.month:02d}"
        history.append((key, float(totals.get(key, Decimal("0")))))
    return history


def _daily_productivity_activity(
    db: Session,
    user_id: int,
    today: date,
) -> list[tuple[date, int, int]]:
    first_day = today - timedelta(days=PRODUCTIVITY_WINDOW_DAYS - 1)
    first_timestamp = datetime.combine(first_day, time.min, tzinfo=timezone.utc)
    completed_rows = (
        db.query(Task.completed_at)
        .filter(
            Task.user_id == user_id,
            Task.completed_at.isnot(None),
            Task.completed_at >= first_timestamp,
        )
        .all()
    )
    study_rows = (
        db.query(LearningSession.session_date, LearningSession.duration_minutes)
        .join(Learning, Learning.id == LearningSession.learning_id)
        .filter(
            Learning.user_id == user_id,
            LearningSession.session_date >= first_day,
            LearningSession.session_date <= today,
        )
        .all()
    )
    completed_by_day: dict[date, int] = defaultdict(int)
    study_minutes_by_day: dict[date, int] = defaultdict(int)
    for (completed_at,) in completed_rows:
        if completed_at is not None:
            completed_by_day[completed_at.date()] += 1
    for session_date, duration in study_rows:
        study_minutes_by_day[session_date] += duration

    return [
        (
            first_day + timedelta(days=offset),
            completed_by_day[first_day + timedelta(days=offset)],
            study_minutes_by_day[first_day + timedelta(days=offset)],
        )
        for offset in range(PRODUCTIVITY_WINDOW_DAYS)
    ]


def _learning_context(
    db: Session,
    user_id: int,
    today: date,
) -> dict[str, list[dict[str, object]]]:
    topics = (
        db.query(Learning.id, Learning.title, Learning.status, Learning.progress)
        .filter(Learning.user_id == user_id)
        .order_by(Learning.progress.asc(), Learning.created_at.asc())
        .all()
    )
    topic_rows: list[dict[str, object]] = [
        {
            "id": topic_id,
            "title": title,
            "status": status,
            "progress": progress,
        }
        for topic_id, title, status, progress in topics
    ]
    overdue_rows = (
        db.query(RevisionSchedule.scheduled_for, Learning.title)
        .join(Learning, Learning.id == RevisionSchedule.learning_id)
        .filter(
            Learning.user_id == user_id,
            RevisionSchedule.status == "scheduled",
            RevisionSchedule.scheduled_for < today,
        )
        .order_by(RevisionSchedule.scheduled_for.asc())
        .limit(10)
        .all()
    )
    overdue: list[dict[str, object]] = [
        {"scheduled_for": due_date, "title": title}
        for due_date, title in overdue_rows
    ]
    quiz_rows = (
        db.query(Learning.title, func.avg(QuizAttempt.score_percent))
        .join(LearningQuiz, LearningQuiz.learning_id == Learning.id)
        .join(QuizAttempt, QuizAttempt.quiz_id == LearningQuiz.id)
        .filter(Learning.user_id == user_id)
        .group_by(Learning.id, Learning.title)
        .all()
    )
    quiz_averages: list[dict[str, object]] = [
        {"title": title, "average_score": float(score)}
        for title, score in quiz_rows
    ]
    return {
        "topics": topic_rows,
        "overdue_revisions": overdue,
        "quiz_averages": quiz_averages,
    }


def _learning_recommendations(
    db: Session,
    user_id: int,
    today: date,
) -> list[dict[str, str]]:
    context = _learning_context(db, user_id, today)
    return recommend_learning_actions(
        context["topics"],
        context["overdue_revisions"],
        context["quiz_averages"],
        today,
    )


def _labeled_expense_examples(
    db: Session,
    user_id: int,
) -> list[tuple[str, str | None, str]]:
    rows = (
        db.query(Expense.title, Expense.notes, Expense.category)
        .filter(
            Expense.user_id == user_id,
            Expense.transaction_type == "expense",
            Expense.category_source == "user",
        )
        .order_by(Expense.transaction_date.desc(), Expense.id.desc())
        .limit(MAX_LABELED_EXPENSES)
        .all()
    )
    return list(reversed(rows))


def _shift_month(month: date, offset: int) -> date:
    month_index = month.year * 12 + month.month - 1 + offset
    return date(month_index // 12, month_index % 12 + 1, 1)