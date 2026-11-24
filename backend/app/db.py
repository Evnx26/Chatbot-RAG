import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from functools import lru_cache

from sqlalchemy import Connection, Engine, create_engine, text
from sqlalchemy.orm import Session, sessionmaker

from app.config import get_settings, require


@lru_cache
def get_engine() -> Engine:
    return create_engine(
        require(get_settings().database_url, "DATABASE_URL"), pool_pre_ping=True
    )


def _new_session() -> Session:
    return sessionmaker(get_engine(), expire_on_commit=False)()


def set_business_context(session: Session | Connection, business_id: uuid.UUID) -> None:
    """Set the Business context for this transaction (Session or Connection).

    `true` scopes the setting to the current transaction, so a connection
    returned to the pool does not carry the context into the next request.
    After a commit the context is gone and later queries see nothing.
    """
    session.execute(
        text("SELECT set_config('app.current_business_id', :bid, true)"),
        {"bid": str(business_id)},
    )


def anonymous_session() -> Iterator[Session]:
    """Session without a Business context: RLS hides all Business-owned data.
    For signup (sets its own context) and login (via the SECURITY DEFINER function)."""
    with _new_session() as session:
        yield session


def business_session(business_id: uuid.UUID) -> Iterator[Session]:
    with _new_session() as session:
        set_business_context(session, business_id)
        yield session


@contextmanager
def business_scope(business_id: uuid.UUID) -> Iterator[Session]:
    """Short-lived unit of work for one Business: commits on success, rolls back on error.

    Use this (not the request-scoped dependency) for work that must not hold a
    DB connection open, such as around slow LLM calls. The Business context lives
    only inside the scope: after commit it is gone, so open a new scope to continue.
    """
    with _new_session() as session:
        set_business_context(session, business_id)
        yield session
        session.commit()
