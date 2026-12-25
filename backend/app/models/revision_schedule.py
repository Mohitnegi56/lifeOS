from datetime import date, datetime, timezone

from sqlalchemy import Date, DateTime, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class RevisionSchedule(Base):
    __tablename__ = "learning_revisions"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    learning_id: Mapped[int] = mapped_column(
        ForeignKey("learning.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )
    scheduled_for: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    status: Mapped[str] = mapped_column(
        String(20),
        default="scheduled",
        nullable=False
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )

    learning = relationship("Learning", back_populates="revisions")
