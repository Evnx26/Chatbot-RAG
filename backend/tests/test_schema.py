"""Guards for decisions that live in the database schema rather than in Python."""

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from app.config import EMBEDDING_DIM


def test_embedding_column_width_matches_embedding_dim(owner_engine):
    """Migration 0002 hardcodes the width. If EMBEDDING_DIM changes without a new migration
    (and re-embedding), ingest would fail at runtime, so fail here instead."""
    with owner_engine.connect() as conn:
        column_type = conn.execute(
            text(
                "SELECT format_type(atttypid, atttypmod) FROM pg_attribute "
                "WHERE attrelid = 'knowledge_chunk'::regclass AND attname = 'embedding'"
            )
        ).scalar_one()
    assert column_type == f"vector({EMBEDDING_DIM})"


@pytest.fixture
def conversation_id(owner_engine):
    with owner_engine.begin() as conn:
        business_id = conn.execute(
            text("INSERT INTO business (name, slug) VALUES ('Toko Skema', 'toko-skema') RETURNING id")
        ).scalar_one()
        conversation = conn.execute(
            text("INSERT INTO conversation (business_id) VALUES (:b) RETURNING id"), {"b": business_id}
        ).scalar_one()
    return business_id, conversation


@pytest.mark.parametrize("role", ["visitor", "bot"])
def test_message_accepts_glossary_roles(owner_engine, conversation_id, role):
    business_id, conversation = conversation_id
    with owner_engine.begin() as conn:
        conn.execute(
            text("INSERT INTO message (business_id, conversation_id, role, content) VALUES (:b, :c, :r, 'halo')"),
            {"b": business_id, "c": conversation, "r": role},
        )


@pytest.mark.parametrize("role", ["user", "assistant"])
def test_message_rejects_roles_outside_the_glossary(owner_engine, conversation_id, role):
    business_id, conversation = conversation_id
    with pytest.raises(DBAPIError), owner_engine.begin() as conn:
        conn.execute(
            text("INSERT INTO message (business_id, conversation_id, role, content) VALUES (:b, :c, :r, 'halo')"),
            {"b": business_id, "c": conversation, "r": role},
        )


def test_unanswered_question_reason_is_constrained(owner_engine, conversation_id):
    business_id, conversation = conversation_id
    with pytest.raises(DBAPIError), owner_engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO unanswered_question (business_id, conversation_id, question, reason) "
                "VALUES (:b, :c, 'x', 'because')"
            ),
            {"b": business_id, "c": conversation},
        )
