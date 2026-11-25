"""knowledge, knowledge_chunk, conversation, message, unanswered_question

Revision ID: 0002
Revises: 0001
Create Date: 2026-11-24
"""

import sqlalchemy as sa
from alembic import op
from pgvector.sqlalchemy import Vector
from sqlalchemy.dialects import postgresql

from app.rls import enable_business_rls

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

# Written out on purpose: a migration must not change when app.config.EMBEDDING_DIM does.
# Changing the embedding model means a NEW migration (ADR 0004). tests/test_schema.py
# fails if this column and EMBEDDING_DIM ever drift apart.
EMBEDDING_COLUMN_DIM = 4096


def _id() -> sa.Column:
    return sa.Column(
        "id",
        postgresql.UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )


def _business_id() -> sa.Column:
    return sa.Column(
        "business_id",
        postgresql.UUID(as_uuid=True),
        sa.ForeignKey("business.id", ondelete="CASCADE"),
        nullable=False,
    )


def _created_at() -> sa.Column:
    return sa.Column(
        "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
    )


def upgrade() -> None:
    op.create_table(
        "knowledge",
        _id(),
        _business_id(),
        sa.Column("filename", sa.Text, nullable=False),
        sa.Column("content_type", sa.Text, nullable=False),
        sa.Column("byte_size", sa.Integer, nullable=False),
        sa.Column("chunk_count", sa.Integer, nullable=False),
        _created_at(),
        # Target of the composite foreign keys below: a child row can only point
        # at a parent that belongs to the SAME Business.
        sa.UniqueConstraint("id", "business_id", name="uq_knowledge_id_business"),
    )
    op.create_index("ix_knowledge_business_id", "knowledge", ["business_id"])

    op.create_table(
        "knowledge_chunk",
        _id(),
        _business_id(),
        sa.Column("knowledge_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("position", sa.Integer, nullable=False),
        sa.Column("content", sa.Text, nullable=False),
        sa.Column("embedding", Vector(EMBEDDING_COLUMN_DIM), nullable=False),
        sa.ForeignKeyConstraint(
            ["knowledge_id", "business_id"],
            ["knowledge.id", "knowledge.business_id"],
            ondelete="CASCADE",
            name="fk_knowledge_chunk_knowledge_same_business",
        ),
    )
    # Exact (sequential) vector scan, filtered by business_id: correct and simple at
    # this scale. A plain HNSW index would post-filter across Businesses and could
    # return fewer than k rows for a Business; revisit with iterative scan if needed.
    op.create_index("ix_knowledge_chunk_business_id", "knowledge_chunk", ["business_id"])
    op.create_index("ix_knowledge_chunk_knowledge_id", "knowledge_chunk", ["knowledge_id"])

    op.create_table(
        "conversation",
        _id(),
        _business_id(),
        _created_at(),
        sa.UniqueConstraint("id", "business_id", name="uq_conversation_id_business"),
    )
    op.create_index("ix_conversation_business_id", "conversation", ["business_id"])

    op.create_table(
        "message",
        _id(),
        _business_id(),
        sa.Column("conversation_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("role", sa.Text, nullable=False),
        sa.Column("content", sa.Text, nullable=False),
        _created_at(),
        sa.CheckConstraint("role IN ('visitor', 'bot')", name="ck_message_role"),
        sa.ForeignKeyConstraint(
            ["conversation_id", "business_id"],
            ["conversation.id", "conversation.business_id"],
            ondelete="CASCADE",
            name="fk_message_conversation_same_business",
        ),
    )
    op.create_index("ix_message_conversation_id", "message", ["conversation_id", "created_at"])

    op.create_table(
        "unanswered_question",
        _id(),
        _business_id(),
        sa.Column("conversation_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("question", sa.Text, nullable=False),
        # Why it was logged. not_in_knowledge: the bot declined for lack of Knowledge.
        # model_error: the provider failed, so the Visitor got no answer at all.
        sa.Column("reason", sa.Text, nullable=False, server_default="not_in_knowledge"),
        _created_at(),
        sa.CheckConstraint("reason IN ('not_in_knowledge', 'model_error')", name="ck_unanswered_question_reason"),
        sa.ForeignKeyConstraint(
            ["conversation_id", "business_id"],
            ["conversation.id", "conversation.business_id"],
            ondelete="CASCADE",
            name="fk_unanswered_question_conversation_same_business",
        ),
    )
    op.create_index("ix_unanswered_question_business_id", "unanswered_question", ["business_id"])

    for table in ("knowledge", "knowledge_chunk", "conversation", "message", "unanswered_question"):
        enable_business_rls(table)

    # Minimum privileges for app_user. Chunks, messages and unanswered questions are
    # removed through ON DELETE CASCADE, which does not need DELETE on those tables.
    op.execute("GRANT SELECT, INSERT, DELETE ON knowledge TO app_user")
    op.execute("GRANT SELECT, INSERT ON knowledge_chunk, conversation, message, unanswered_question TO app_user")


def downgrade() -> None:
    for table in ("unanswered_question", "message", "conversation", "knowledge_chunk", "knowledge"):
        op.drop_table(table)
