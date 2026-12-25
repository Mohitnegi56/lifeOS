"""add knowledge vectors and agent approvals

Revision ID: 3c25d12f790a
Revises: 8d30a6f42b17
Create Date: 2026-12-25

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from pgvector.sqlalchemy import Vector


revision: str = "3c25d12f790a"
down_revision: Union[str, None] = "8d30a6f42b17"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, None] = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")

    op.add_column(
        "documents",
        sa.Column("extracted_text", sa.Text(), nullable=False, server_default=""),
    )
    op.alter_column("documents", "extracted_text", server_default=None)

    op.add_column(
        "conversation_messages",
        sa.Column("metadata", sa.JSON(), nullable=True),
    )

    op.create_table(
        "document_chunks",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("document_id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("chunk_index", sa.Integer(), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("embedding", Vector(384), nullable=False),
        sa.Column("source_label", sa.String(length=255), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["document_id"],
            ["documents.id"],
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_document_chunks_id", "document_chunks", ["id"])
    op.create_index(
        "ix_document_chunks_document_id",
        "document_chunks",
        ["document_id"],
    )
    op.create_index(
        "ix_document_chunks_user_id",
        "document_chunks",
        ["user_id"],
    )

    op.create_table(
        "agent_approvals",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("conversation_id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("action", sa.String(length=50), nullable=False),
        sa.Column("payload", sa.JSON(), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("result", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["conversation_id"],
            ["conversations.id"],
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_agent_approvals_id", "agent_approvals", ["id"])
    op.create_index(
        "ix_agent_approvals_conversation_id",
        "agent_approvals",
        ["conversation_id"],
    )
    op.create_index(
        "ix_agent_approvals_user_id",
        "agent_approvals",
        ["user_id"],
    )
    op.create_index(
        "ix_agent_approvals_status",
        "agent_approvals",
        ["status"],
    )


def downgrade() -> None:
    op.drop_index("ix_agent_approvals_status", table_name="agent_approvals")
    op.drop_index("ix_agent_approvals_user_id", table_name="agent_approvals")
    op.drop_index(
        "ix_agent_approvals_conversation_id",
        table_name="agent_approvals",
    )
    op.drop_index("ix_agent_approvals_id", table_name="agent_approvals")
    op.drop_table("agent_approvals")

    op.drop_index("ix_document_chunks_user_id", table_name="document_chunks")
    op.drop_index(
        "ix_document_chunks_document_id",
        table_name="document_chunks",
    )
    op.drop_index("ix_document_chunks_id", table_name="document_chunks")
    op.drop_table("document_chunks")

    op.drop_column("conversation_messages", "metadata")
    op.drop_column("documents", "extracted_text")
    op.execute("DROP EXTENSION IF EXISTS vector")
