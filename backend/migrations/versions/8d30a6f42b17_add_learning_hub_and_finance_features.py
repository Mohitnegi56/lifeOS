"""add learning hub and finance features

Revision ID: 8d30a6f42b17
Revises: 5f1c84d2e7a9
Create Date: 2026-12-25

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "8d30a6f42b17"
down_revision: Union[str, None] = "5f1c84d2e7a9"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("learning", sa.Column("description", sa.Text(), nullable=True))

    op.create_table(
        "learning_sessions",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("learning_id", sa.Integer(), nullable=False),
        sa.Column("session_date", sa.Date(), nullable=False),
        sa.Column("duration_minutes", sa.Integer(), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["learning_id"], ["learning.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_learning_sessions_id", "learning_sessions", ["id"])
    op.create_index(
        "ix_learning_sessions_learning_id",
        "learning_sessions",
        ["learning_id"],
    )

    op.create_table(
        "learning_revisions",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("learning_id", sa.Integer(), nullable=False),
        sa.Column("scheduled_for", sa.Date(), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["learning_id"], ["learning.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_learning_revisions_id", "learning_revisions", ["id"])
    op.create_index(
        "ix_learning_revisions_learning_id",
        "learning_revisions",
        ["learning_id"],
    )
    op.create_index(
        "ix_learning_revisions_scheduled_for",
        "learning_revisions",
        ["scheduled_for"],
    )

    op.create_table(
        "learning_quizzes",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("learning_id", sa.Integer(), nullable=False),
        sa.Column("questions", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["learning_id"], ["learning.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_learning_quizzes_id", "learning_quizzes", ["id"])
    op.create_index(
        "ix_learning_quizzes_learning_id",
        "learning_quizzes",
        ["learning_id"],
    )

    op.create_table(
        "learning_quiz_attempts",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("quiz_id", sa.Integer(), nullable=False),
        sa.Column("answers", sa.JSON(), nullable=False),
        sa.Column("correct_count", sa.Integer(), nullable=False),
        sa.Column("total_questions", sa.Integer(), nullable=False),
        sa.Column("score_percent", sa.Integer(), nullable=False),
        sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["quiz_id"],
            ["learning_quizzes.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_learning_quiz_attempts_id",
        "learning_quiz_attempts",
        ["id"],
    )
    op.create_index(
        "ix_learning_quiz_attempts_quiz_id",
        "learning_quiz_attempts",
        ["quiz_id"],
    )

    op.create_table(
        "monthly_budgets",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("year", sa.Integer(), nullable=False),
        sa.Column("month", sa.Integer(), nullable=False),
        sa.Column("category", sa.String(length=100), nullable=False),
        sa.Column("amount", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "user_id",
            "year",
            "month",
            "category",
            name="uq_monthly_budget_user_period_category",
        ),
    )
    op.create_index("ix_monthly_budgets_id", "monthly_budgets", ["id"])
    op.create_index(
        "ix_monthly_budgets_user_id",
        "monthly_budgets",
        ["user_id"],
    )


def downgrade() -> None:
    op.drop_index("ix_monthly_budgets_user_id", table_name="monthly_budgets")
    op.drop_index("ix_monthly_budgets_id", table_name="monthly_budgets")
    op.drop_table("monthly_budgets")

    op.drop_index(
        "ix_learning_quiz_attempts_quiz_id",
        table_name="learning_quiz_attempts",
    )
    op.drop_index(
        "ix_learning_quiz_attempts_id",
        table_name="learning_quiz_attempts",
    )
    op.drop_table("learning_quiz_attempts")

    op.drop_index(
        "ix_learning_quizzes_learning_id",
        table_name="learning_quizzes",
    )
    op.drop_index("ix_learning_quizzes_id", table_name="learning_quizzes")
    op.drop_table("learning_quizzes")

    op.drop_index(
        "ix_learning_revisions_scheduled_for",
        table_name="learning_revisions",
    )
    op.drop_index(
        "ix_learning_revisions_learning_id",
        table_name="learning_revisions",
    )
    op.drop_index("ix_learning_revisions_id", table_name="learning_revisions")
    op.drop_table("learning_revisions")

    op.drop_index(
        "ix_learning_sessions_learning_id",
        table_name="learning_sessions",
    )
    op.drop_index("ix_learning_sessions_id", table_name="learning_sessions")
    op.drop_table("learning_sessions")

    op.drop_column("learning", "description")
