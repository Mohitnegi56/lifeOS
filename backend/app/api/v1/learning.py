from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db
from app.config import settings
from app.models.learning import Learning
from app.models.learning_quiz import LearningQuiz
from app.models.user import User
from app.schemas.learning import (
    LearningCreate,
    LearningProgressResponse,
    LearningResponse,
    LearningSessionCreate,
    LearningSessionResponse,
    LearningUpdate,
    QuizAttemptCreate,
    QuizAttemptResponse,
    QuizGenerate,
    QuizResponse,
    RevisionCreate,
    RevisionResponse,
    RevisionUpdate,
)
from app.services import learning_service


router = APIRouter(prefix="/learning", tags=["Learning"])


def _topic_or_404(db: Session, user_id: int, topic_id: int) -> Learning:
    topic = learning_service.get_topic(db, user_id, topic_id)
    if topic is None:
        raise HTTPException(status_code=404, detail="Learning topic not found.")
    return topic


def _quiz_for_user(db: Session, user_id: int, quiz_id: int) -> LearningQuiz:
    quiz = learning_service.get_quiz(db, quiz_id)
    if quiz is None or learning_service.get_topic(db, user_id, quiz.learning_id) is None:
        raise HTTPException(status_code=404, detail="Quiz not found.")
    return quiz


@router.get("/progress", response_model=LearningProgressResponse)
def get_progress(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return learning_service.get_progress(db, current_user.id)


@router.get("/revisions", response_model=list[RevisionResponse])
def list_revisions(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return learning_service.list_revisions(db, current_user.id)


@router.get("/topics", response_model=list[LearningResponse])
def list_topics(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return learning_service.list_topics(db, current_user.id)


@router.post(
    "/topics",
    response_model=LearningResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_topic(
    data: LearningCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return learning_service.create_topic(db, current_user.id, data)


@router.get("/topics/{topic_id}", response_model=LearningResponse)
def get_topic(
    topic_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return _topic_or_404(db, current_user.id, topic_id)


@router.patch("/topics/{topic_id}", response_model=LearningResponse)
def update_topic(
    topic_id: int,
    data: LearningUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    topic = _topic_or_404(db, current_user.id, topic_id)
    return learning_service.update_topic(db, topic, data)


@router.delete("/topics/{topic_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_topic(
    topic_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    topic = _topic_or_404(db, current_user.id, topic_id)
    learning_service.delete_topic(db, topic)


@router.get(
    "/topics/{topic_id}/sessions",
    response_model=list[LearningSessionResponse],
)
def list_sessions(
    topic_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    topic = _topic_or_404(db, current_user.id, topic_id)
    return learning_service.list_sessions(db, topic)


@router.post(
    "/topics/{topic_id}/sessions",
    response_model=LearningSessionResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_session(
    topic_id: int,
    data: LearningSessionCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    topic = _topic_or_404(db, current_user.id, topic_id)
    return learning_service.create_session(db, topic, data)


@router.post(
    "/topics/{topic_id}/revisions",
    response_model=RevisionResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_revision(
    topic_id: int,
    data: RevisionCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    topic = _topic_or_404(db, current_user.id, topic_id)
    return learning_service.create_revision(db, topic, data)


@router.patch(
    "/topics/{topic_id}/revisions/{revision_id}",
    response_model=RevisionResponse,
)
def update_revision(
    topic_id: int,
    revision_id: int,
    data: RevisionUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    topic = _topic_or_404(db, current_user.id, topic_id)
    revision = learning_service.get_revision(db, topic, revision_id)
    if revision is None:
        raise HTTPException(status_code=404, detail="Revision schedule not found.")
    return learning_service.update_revision(db, revision, data)


@router.delete(
    "/topics/{topic_id}/revisions/{revision_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_revision(
    topic_id: int,
    revision_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    topic = _topic_or_404(db, current_user.id, topic_id)
    revision = learning_service.get_revision(db, topic, revision_id)
    if revision is None:
        raise HTTPException(status_code=404, detail="Revision schedule not found.")
    learning_service.delete_revision(db, revision)


@router.get("/topics/{topic_id}/quizzes", response_model=list[QuizResponse])
def list_quizzes(
    topic_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    topic = _topic_or_404(db, current_user.id, topic_id)
    return [
        learning_service.public_quiz(quiz)
        for quiz in learning_service.list_quizzes(db, topic)
    ]


@router.post(
    "/topics/{topic_id}/quizzes",
    response_model=QuizResponse,
    status_code=status.HTTP_201_CREATED,
)
def generate_quiz(
    topic_id: int,
    data: QuizGenerate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    topic = _topic_or_404(db, current_user.id, topic_id)
    if not settings.GROQ_API_KEY:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Quiz generation is not configured. Set GROQ_API_KEY in the repository .env file.",
        )
    try:
        quiz = learning_service.generate_quiz(db, topic, data.question_count)
    except learning_service.QuizGenerationError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(exc),
        ) from exc
    return learning_service.public_quiz(quiz)


@router.get("/quizzes/{quiz_id}", response_model=QuizResponse)
def get_quiz(
    quiz_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    quiz = _quiz_for_user(db, current_user.id, quiz_id)
    return learning_service.public_quiz(quiz)


@router.post(
    "/quizzes/{quiz_id}/attempts",
    response_model=QuizAttemptResponse,
    status_code=status.HTTP_201_CREATED,
)
def submit_quiz_attempt(
    quiz_id: int,
    data: QuizAttemptCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    quiz = _quiz_for_user(db, current_user.id, quiz_id)
    try:
        return learning_service.create_quiz_attempt(db, quiz, data.answers)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.get(
    "/topics/{topic_id}/attempts",
    response_model=list[QuizAttemptResponse],
)
def list_quiz_attempts(
    topic_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    topic = _topic_or_404(db, current_user.id, topic_id)
    return learning_service.list_quiz_attempts(db, topic)