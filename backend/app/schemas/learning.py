from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


LearningStatus = Literal["not_started", "in_progress", "completed"]
RevisionStatus = Literal["scheduled", "completed"]


class LearningCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    subject: str = Field(min_length=1, max_length=100)
    resource_url: str | None = Field(default=None, max_length=500)
    description: str | None = None
    progress: int = Field(default=0, ge=0, le=100)

    @field_validator("title", "subject")
    @classmethod
    def require_nonblank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("This field must not be blank.")
        return value


class LearningUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    subject: str | None = Field(default=None, min_length=1, max_length=100)
    resource_url: str | None = Field(default=None, max_length=500)
    description: str | None = None
    status: LearningStatus | None = None
    progress: int | None = Field(default=None, ge=0, le=100)

    @field_validator("title", "subject")
    @classmethod
    def require_nonblank_if_provided(cls, value: str | None) -> str | None:
        if value is None:
            return value
        value = value.strip()
        if not value:
            raise ValueError("This field must not be blank.")
        return value


class LearningResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    title: str
    subject: str
    resource_url: str | None
    description: str | None
    status: str
    progress: int
    started_at: datetime | None
    completed_at: datetime | None
    created_at: datetime


class LearningSessionCreate(BaseModel):
    session_date: date
    duration_minutes: int = Field(gt=0, le=1440)
    notes: str | None = None


class LearningSessionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    learning_id: int
    session_date: date
    duration_minutes: int
    notes: str | None
    created_at: datetime


class RevisionCreate(BaseModel):
    scheduled_for: date
    notes: str | None = None


class RevisionUpdate(BaseModel):
    scheduled_for: date | None = None
    status: RevisionStatus | None = None
    notes: str | None = None


class RevisionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    learning_id: int
    scheduled_for: date
    status: str
    notes: str | None
    completed_at: datetime | None
    created_at: datetime


class QuizGenerate(BaseModel):
    question_count: int = Field(default=5, ge=3, le=10)


class QuizQuestionPublic(BaseModel):
    prompt: str
    choices: list[str]


class QuizResponse(BaseModel):
    id: int
    learning_id: int
    questions: list[QuizQuestionPublic]
    created_at: datetime


class QuizAttemptCreate(BaseModel):
    answers: list[int] = Field(min_length=1, max_length=10)


class QuizAttemptResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    quiz_id: int
    answers: list[int]
    correct_count: int
    total_questions: int
    score_percent: int
    submitted_at: datetime


class LearningProgressResponse(BaseModel):
    topics_total: int
    topics_completed: int
    topics_in_progress: int
    total_session_minutes: int
    sessions_total: int
    quiz_attempts: int
    average_quiz_score: float | None
