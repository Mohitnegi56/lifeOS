"""add task email reminder fields

Revision ID: 5f1c84d2e7a9
Revises: 4973b6551308
Create Date: 2026-12-24

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "5f1c84d2e7a9"
down_revision: Union[str, None] = "4973b6551308"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "tasks",
        sa.Column(
            "reminder_enabled",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false()
        )
    )
    op.add_column(
        "tasks",
        sa.Column("reminder_sent_at", sa.DateTime(timezone=True), nullable=True)
    )


def downgrade() -> None:
    op.drop_column("tasks", "reminder_sent_at")
    op.drop_column("tasks", "reminder_enabled")
