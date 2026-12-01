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


# --- catalog (migration 0003) ---


@pytest.fixture
def two_products(owner_engine):
    """A Product in Business A and another in Business B, created through the owner role."""
    ids = {}
    with owner_engine.begin() as conn:
        for key in ("a", "b"):
            business = conn.execute(
                text("INSERT INTO business (name, slug) VALUES (:n, :s) RETURNING id"),
                {"n": f"Toko {key}", "s": f"toko-{key}"},
            ).scalar_one()
            product = conn.execute(
                text(
                    "INSERT INTO product (business_id, name, slug, category, gender, price) "
                    "VALUES (:b, 'Rok', 'rok', 'rok', 'wanita', 1000) RETURNING id"
                ),
                {"b": business},
            ).scalar_one()
            ids[key] = (business, product)
    return ids


def _insert_variant(owner_engine, business, product, color="hitam", size="M", stock=1):
    with owner_engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO product_variant (business_id, product_id, color, size, stock) "
                "VALUES (:b, :p, :c, :s, :st)"
            ),
            {"b": business, "p": product, "c": color, "s": size, "st": stock},
        )


def test_a_variant_cannot_point_at_another_businesses_product(owner_engine, two_products):
    business_a, _ = two_products["a"]
    _, product_b = two_products["b"]
    with pytest.raises(DBAPIError):  # composite FK (product_id, business_id)
        _insert_variant(owner_engine, business_a, product_b)


@pytest.mark.parametrize(
    "color, size, stock",
    [("Hitam", "M", 1), (" hitam", "M", 1), ("", "M", 1), ("hitam", "m", 1), ("hitam", "", 1), ("hitam", "M", -1)],
)
def test_variant_canonical_forms_are_enforced_by_the_database(owner_engine, two_products, color, size, stock):
    business, product = two_products["a"]
    with pytest.raises(DBAPIError):
        _insert_variant(owner_engine, business, product, color, size, stock)


def test_a_variant_color_and_size_are_unique_per_product(owner_engine, two_products):
    business, product = two_products["a"]
    _insert_variant(owner_engine, business, product)
    with pytest.raises(DBAPIError):
        _insert_variant(owner_engine, business, product)


def test_product_prices_categories_and_genders_are_constrained(owner_engine, two_products):
    business, _ = two_products["a"]
    for category, gender, price in (("sepatu", "pria", 1), ("rok", "anak", 1), ("rok", "pria", -1)):
        with pytest.raises(DBAPIError), owner_engine.begin() as conn:
            conn.execute(
                text(
                    "INSERT INTO product (business_id, name, slug, category, gender, price) "
                    "VALUES (:b, 'X', 'x', :c, :g, :p)"
                ),
                {"b": business, "c": category, "g": gender, "p": price},
            )


def test_product_not_found_is_an_accepted_unanswered_question_reason(owner_engine, conversation_id):
    business_id, conversation = conversation_id
    with owner_engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO unanswered_question (business_id, conversation_id, question, reason) "
                "VALUES (:b, :c, 'ada jaket kulit?', 'product_not_found')"
            ),
            {"b": business_id, "c": conversation},
        )
