"""track expense category provenance for local model training

Revision ID: 4b29e8d1c6a7
Revises: 3c25d12f790a
Create Date: 2026-12-25

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "4b29e8d1c6a7"
down_revision: Union[str, None] = "3c25d12f790a"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "expenses",
        sa.Column(
            "category_source",
            sa.String(length=30),
            nullable=False,
            server_default="legacy",
        ),
    )
    op.alter_column("expenses", "category_source", server_default=None)


def downgrade() -> None:
    op.drop_column("expenses", "category_source")
