from datetime import datetime, timezone
from typing import Any

from sqlalchemy import DateTime, ForeignKey, JSON
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class LearningQuiz(Base):
    __tablename__ = "learning_quizzes"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    learning_id: Mapped[int] = mapped_column(
        ForeignKey("learning.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )
    questions: Mapped[list[dict[str, Any]]] = mapped_column(JSON, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )

    learning = relationship("Learning", back_populates="quizzes")
    attempts = relationship(
        "QuizAttempt",
        back_populates="quiz",
        cascade="all, delete-orphan"
    )
