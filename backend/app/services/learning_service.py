import json
import logging
from datetime import datetime, timezone
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from pydantic import BaseModel, Field, ValidationError, field_validator
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.config import settings
from app.models.learning import Learning
from app.models.learning_quiz import LearningQuiz
from app.models.learning_session import LearningSession
from app.models.quiz_attempt import QuizAttempt
from app.models.revision_schedule import RevisionSchedule
from app.schemas.learning import (
    LearningCreate,
    LearningSessionCreate,
    LearningUpdate,
    RevisionCreate,
    RevisionUpdate,
)


logger = logging.getLogger(__name__)
GROQ_CHAT_COMPLETIONS_URL = "https://api.groq.com/openai/v1/chat/completions"


class QuizGenerationError(Exception):
    pass


class GeneratedQuestion(BaseModel):
    prompt: str = Field(min_length=1, max_length=1000)
    choices: list[str] = Field(min_length=2, max_length=6)
    correct_answer: int = Field(ge=0, le=5)
    explanation: str = Field(min_length=1, max_length=2000)

    @field_validator("choices")
    @classmethod
    def require_four_choices(cls, choices: list[str]) -> list[str]:
        if len(choices) != 4:
            raise ValueError("Generated quiz questions must have four choices.")
        return choices


class GeneratedQuiz(BaseModel):
    questions: list[GeneratedQuestion] = Field(min_length=3, max_length=10)


def get_topic(db: Session, user_id: int, topic_id: int) -> Learning | None:
    return db.query(Learning).filter(
        Learning.id == topic_id,
        Learning.user_id == user_id
    ).first()


def list_topics(db: Session, user_id: int) -> list[Learning]:
    return db.query(Learning).filter(
        Learning.user_id == user_id
    ).order_by(Learning.created_at.desc()).all()


def create_topic(db: Session, user_id: int, data: LearningCreate) -> Learning:
    now = datetime.now(timezone.utc)
    progress = data.progress
    topic = Learning(
        user_id=user_id,
        title=data.title.strip(),
        subject=data.subject.strip(),
        resource_url=data.resource_url,
        description=data.description,
        progress=progress,
        status="completed" if progress == 100 else "in_progress" if progress else "not_started",
        started_at=now if progress else None,
        completed_at=now if progress == 100 else None,
    )
    db.add(topic)
    db.commit()
    db.refresh(topic)
    return topic


def update_topic(db: Session, topic: Learning, data: LearningUpdate) -> Learning:
    updates = data.model_dump(exclude_unset=True)
    now = datetime.now(timezone.utc)

    for field in ("title", "subject"):
        if field in updates and updates[field] is not None:
            updates[field] = updates[field].strip()

    for field, value in updates.items():
        if value is not None or field in {"description", "resource_url"}:
            setattr(topic, field, value)

    if "progress" in updates and updates["progress"] is not None:
        if topic.progress == 100:
            topic.status = "completed"
            topic.completed_at = topic.completed_at or now
            topic.started_at = topic.started_at or now
        elif topic.progress > 0:
            topic.status = "in_progress"
            topic.completed_at = None
            topic.started_at = topic.started_at or now
        else:
            topic.status = "not_started"
            topic.completed_at = None
    elif "status" in updates and updates["status"] is not None:
        if topic.status == "completed":
            topic.progress = 100
            topic.completed_at = topic.completed_at or now
            topic.started_at = topic.started_at or now
        elif topic.status == "not_started":
            topic.progress = 0
            topic.completed_at = None
            topic.started_at = None
        else:
            topic.completed_at = None
            topic.started_at = topic.started_at or now

    db.commit()
    db.refresh(topic)
    return topic


def delete_topic(db: Session, topic: Learning) -> None:
    db.delete(topic)
    db.commit()


def list_sessions(db: Session, topic: Learning) -> list[LearningSession]:
    return db.query(LearningSession).filter(
        LearningSession.learning_id == topic.id
    ).order_by(LearningSession.session_date.desc(), LearningSession.id.desc()).all()


def create_session(
    db: Session,
    topic: Learning,
    data: LearningSessionCreate
) -> LearningSession:
    session = LearningSession(
        learning_id=topic.id,
        session_date=data.session_date,
        duration_minutes=data.duration_minutes,
        notes=data.notes,
    )
    if topic.status == "not_started":
        topic.status = "in_progress"
        topic.started_at = datetime.now(timezone.utc)
    db.add(session)
    db.commit()
    db.refresh(session)
    return session


def list_revisions(db: Session, user_id: int) -> list[RevisionSchedule]:
    return (
        db.query(RevisionSchedule)
        .join(Learning, Learning.id == RevisionSchedule.learning_id)
        .filter(Learning.user_id == user_id)
        .order_by(RevisionSchedule.scheduled_for.asc(), RevisionSchedule.id.asc())
        .all()
    )


def get_revision(db: Session, topic: Learning, revision_id: int) -> RevisionSchedule | None:
    return db.query(RevisionSchedule).filter(
        RevisionSchedule.id == revision_id,
        RevisionSchedule.learning_id == topic.id
    ).first()


def create_revision(
    db: Session,
    topic: Learning,
    data: RevisionCreate
) -> RevisionSchedule:
    revision = RevisionSchedule(
        learning_id=topic.id,
        scheduled_for=data.scheduled_for,
        notes=data.notes,
    )
    db.add(revision)
    db.commit()
    db.refresh(revision)
    return revision


def update_revision(
    db: Session,
    revision: RevisionSchedule,
    data: RevisionUpdate
) -> RevisionSchedule:
    updates = data.model_dump(exclude_unset=True)
    for field, value in updates.items():
        if value is not None or field == "notes":
            setattr(revision, field, value)

    if updates.get("status") == "completed":
        revision.completed_at = datetime.now(timezone.utc)
    elif updates.get("status") == "scheduled":
        revision.completed_at = None

    db.commit()
    db.refresh(revision)
    return revision


def delete_revision(db: Session, revision: RevisionSchedule) -> None:
    db.delete(revision)
    db.commit()


def list_quizzes(db: Session, topic: Learning) -> list[LearningQuiz]:
    return db.query(LearningQuiz).filter(
        LearningQuiz.learning_id == topic.id
    ).order_by(LearningQuiz.created_at.desc()).all()


def get_quiz(db: Session, quiz_id: int) -> LearningQuiz | None:
    return db.query(LearningQuiz).filter(LearningQuiz.id == quiz_id).first()


def public_quiz(quiz: LearningQuiz) -> dict[str, Any]:
    return {
        "id": quiz.id,
        "learning_id": quiz.learning_id,
        "questions": [
            {"prompt": question["prompt"], "choices": question["choices"]}
            for question in quiz.questions
        ],
        "created_at": quiz.created_at,
    }


def generate_quiz(
    db: Session,
    topic: Learning,
    question_count: int
) -> LearningQuiz:
    if not settings.GROQ_API_KEY:
        raise QuizGenerationError(
            "Quiz generation is not configured. Set GROQ_API_KEY in the repository .env file."
        )

    topic_context = "\n".join(
        part for part in (
            f"Topic: {topic.title}",
            f"Subject: {topic.subject}",
            f"Description: {topic.description}" if topic.description else "",
        ) if part
    )
    payload = {
        "model": settings.GROQ_MODEL,
        "temperature": 0.2,
        "response_format": {"type": "json_object"},
        "messages": [
            {
                "role": "system",
                "content": (
                    "Create educational multiple-choice quizzes. Return only a JSON object "
                    'with a "questions" array. Each question must have "prompt", "choices" '
                    '(exactly four strings), "correct_answer" (zero-based choice index), '
                    'and "explanation". Do not include markdown.'
                ),
            },
            {
                "role": "user",
                "content": (
                    f"Create exactly {question_count} distinct questions based on this topic. "
                    "Use accurate, unambiguous answers and plausible distractors.\n\n"
                    f"{topic_context}"
                ),
            },
        ],
    }
    request = Request(
        GROQ_CHAT_COMPLETIONS_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {settings.GROQ_API_KEY}",
            "Content-Type": "application/json",
        },
        method="POST",
    )

    try:
        with urlopen(request, timeout=45) as response:
            response_body = json.loads(response.read().decode("utf-8"))
        raw_content = response_body["choices"][0]["message"]["content"]
        generated = GeneratedQuiz.model_validate_json(raw_content)
    except HTTPError as exc:
        logger.error("Groq quiz generation failed with HTTP status %s", exc.code)
        raise QuizGenerationError("The quiz provider rejected the generation request.") from exc
    except (URLError, TimeoutError) as exc:
        logger.error("Groq quiz generation request failed: %s", type(exc).__name__)
        raise QuizGenerationError("The quiz provider could not be reached.") from exc
    except (KeyError, IndexError, TypeError, json.JSONDecodeError, ValidationError) as exc:
        logger.error("Groq returned an invalid quiz response.")
        raise QuizGenerationError("The quiz provider returned invalid quiz data.") from exc

    questions = [question.model_dump() for question in generated.questions]
    if len(questions) != question_count or any(
        question["correct_answer"] >= len(question["choices"])
        for question in questions
    ):
        raise QuizGenerationError("The quiz provider returned an invalid question count or answer.")

    quiz = LearningQuiz(learning_id=topic.id, questions=questions)
    db.add(quiz)
    db.commit()
    db.refresh(quiz)
    return quiz


def grade_quiz_answers(questions: list[dict[str, Any]], answers: list[int]) -> int:
    if not questions:
        raise ValueError("The quiz has no questions to score.")
    if len(answers) != len(questions):
        raise ValueError("Submit exactly one answer for every question.")
    if any(
        answer < 0 or answer >= len(question["choices"])
        for answer, question in zip(answers, questions)
    ):
        raise ValueError("One or more selected answers are invalid.")
    return sum(
        answer == question["correct_answer"]
        for answer, question in zip(answers, questions)
    )


def create_quiz_attempt(
    db: Session,
    quiz: LearningQuiz,
    answers: list[int]
) -> QuizAttempt:
    correct_count = grade_quiz_answers(quiz.questions, answers)
    total_questions = len(quiz.questions)
    attempt = QuizAttempt(
        quiz_id=quiz.id,
        answers=answers,
        correct_count=correct_count,
        total_questions=total_questions,
        score_percent=round(correct_count * 100 / total_questions),
    )
    db.add(attempt)
    db.commit()
    db.refresh(attempt)
    return attempt


def list_quiz_attempts(db: Session, topic: Learning) -> list[QuizAttempt]:
    return (
        db.query(QuizAttempt)
        .join(LearningQuiz, LearningQuiz.id == QuizAttempt.quiz_id)
        .filter(LearningQuiz.learning_id == topic.id)
        .order_by(QuizAttempt.submitted_at.desc())
        .all()
    )


def get_progress(db: Session, user_id: int) -> dict[str, int | float | None]:
    topic_rows = db.query(Learning.status, func.count(Learning.id)).filter(
        Learning.user_id == user_id
    ).group_by(Learning.status).all()
    status_counts = {status: count for status, count in topic_rows}

    session_summary = (
        db.query(
            func.count(LearningSession.id),
            func.coalesce(func.sum(LearningSession.duration_minutes), 0),
        )
        .join(Learning, Learning.id == LearningSession.learning_id)
        .filter(Learning.user_id == user_id)
        .one()
    )
    quiz_summary = (
        db.query(
            func.count(QuizAttempt.id),
            func.avg(QuizAttempt.score_percent),
        )
        .join(LearningQuiz, LearningQuiz.id == QuizAttempt.quiz_id)
        .join(Learning, Learning.id == LearningQuiz.learning_id)
        .filter(Learning.user_id == user_id)
        .one()
    )
    return {
        "topics_total": sum(status_counts.values()),
        "topics_completed": status_counts.get("completed", 0),
        "topics_in_progress": status_counts.get("in_progress", 0),
        "total_session_minutes": int(session_summary[1]),
        "sessions_total": int(session_summary[0]),
        "quiz_attempts": int(quiz_summary[0]),
        "average_quiz_score": (
            float(quiz_summary[1]) if quiz_summary[1] is not None else None
        ),
    }