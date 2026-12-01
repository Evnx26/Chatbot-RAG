"""Migration 0003 must be reversible even after the catalog's demand signal was recorded."""

import uuid

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, text

from .conftest import OWNER_ADMIN_URL, ROOT, _owner

SCRATCH_DB = "chatbot_downgrade_check"


@pytest.fixture
def scratch_urls():
    admin = create_engine(OWNER_ADMIN_URL, isolation_level="AUTOCOMMIT")
    with admin.connect() as conn:
        conn.execute(text(f"DROP DATABASE IF EXISTS {SCRATCH_DB} WITH (FORCE)"))
        conn.execute(text(f"CREATE DATABASE {SCRATCH_DB}"))
    host = OWNER_ADMIN_URL.rsplit("@", 1)[1].rsplit("/", 1)[0]
    yield f"postgresql+psycopg://{_owner}@{host}/{SCRATCH_DB}"
    with admin.connect() as conn:
        conn.execute(text(f"DROP DATABASE IF EXISTS {SCRATCH_DB} WITH (FORCE)"))
    admin.dispose()


def test_downgrading_0003_removes_product_not_found_rows_instead_of_failing(scratch_urls):
    cfg = Config(str(ROOT / "backend" / "alembic.ini"))
    cfg.set_main_option("script_location", str(ROOT / "backend" / "alembic"))
    cfg.set_main_option("sqlalchemy.url", scratch_urls)
    command.upgrade(cfg, "head")

    engine = create_engine(scratch_urls)
    business, conversation = uuid.uuid4(), uuid.uuid4()
    with engine.begin() as conn:
        conn.execute(text("INSERT INTO business (id, name, slug) VALUES (:i, 'B', 'b')"), {"i": business})
        conn.execute(
            text("INSERT INTO conversation (id, business_id) VALUES (:c, :b)"), {"c": conversation, "b": business}
        )
        for reason in ("not_in_knowledge", "product_not_found"):
            conn.execute(
                text(
                    "INSERT INTO unanswered_question (business_id, conversation_id, question, reason) "
                    "VALUES (:b, :c, 'q', :r)"
                ),
                {"b": business, "c": conversation, "r": reason},
            )

    command.downgrade(cfg, "-1")  # raised a CheckViolation before the rows were removed

    with engine.connect() as conn:
        reasons = list(conn.execute(text("SELECT reason FROM unanswered_question")).scalars())
    engine.dispose()
    assert reasons == ["not_in_knowledge"]


def _config(url: str) -> Config:
    cfg = Config(str(ROOT / "backend" / "alembic.ini"))
    cfg.set_main_option("script_location", str(ROOT / "backend" / "alembic"))
    cfg.set_main_option("sqlalchemy.url", url)
    return cfg


def test_a_database_that_ran_the_original_0002_is_brought_to_the_current_schema(scratch_urls):
    """Regression: 0002 was edited after release, so such a database kept the roles user/assistant
    and had no unanswered_question.reason, and every conversation turn failed."""
    cfg = _config(scratch_urls)
    command.upgrade(cfg, "0002")  # exactly what the first release of Phase 1 created

    engine = create_engine(scratch_urls)
    business, conversation = uuid.uuid4(), uuid.uuid4()
    with engine.begin() as conn:
        conn.execute(text("INSERT INTO business (id, name, slug) VALUES (:i, 'B', 'b')"), {"i": business})
        conn.execute(text("INSERT INTO conversation (id, business_id) VALUES (:c, :b)"), {"c": conversation, "b": business})
        for role in ("user", "assistant"):
            conn.execute(
                text("INSERT INTO message (conversation_id, business_id, role, content) VALUES (:c, :b, :r, 'x')"),
                {"c": conversation, "b": business, "r": role},
            )
        conn.execute(
            text("INSERT INTO unanswered_question (business_id, conversation_id, question) VALUES (:b, :c, 'q')"),
            {"b": business, "c": conversation},
        )

    command.upgrade(cfg, "head")

    with engine.connect() as conn:
        roles = sorted(conn.execute(text("SELECT role FROM message")).scalars())
        reasons = list(conn.execute(text("SELECT reason FROM unanswered_question")).scalars())
    assert roles == ["bot", "visitor"]  # the old rows were converted, not lost
    assert reasons == ["not_in_knowledge"]  # and backfilled as declines
    with pytest.raises(Exception, match="ck_message_role"), engine.begin() as conn:
        conn.execute(
            text("INSERT INTO message (conversation_id, business_id, role, content) VALUES (:c, :b, 'user', 'x')"),
            {"c": conversation, "b": business},
        )
    engine.dispose()


def test_the_alignment_is_safe_to_run_on_a_database_that_already_has_the_result(scratch_urls):
    """A database created while 0002 still carried the edits (the author's own) must not break."""
    cfg = _config(scratch_urls)
    command.upgrade(cfg, "head")
    command.stamp(cfg, "0002")  # pretend 0002a never ran, although its result is already there
    command.upgrade(cfg, "0002a")
    engine = create_engine(scratch_urls)
    with engine.connect() as conn:
        columns = set(
            conn.execute(
                text("SELECT column_name FROM information_schema.columns WHERE table_name = 'unanswered_question'")
            ).scalars()
        )
    engine.dispose()
    assert "reason" in columns


def test_the_alignment_can_be_reversed_and_applied_again(scratch_urls):
    cfg = _config(scratch_urls)
    command.upgrade(cfg, "head")
    command.downgrade(cfg, "0002")  # 0003 first, then 0002a
    command.upgrade(cfg, "head")
