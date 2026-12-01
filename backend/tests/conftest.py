"""Tests run against the real Postgres in docker-compose (SQLite has no RLS).

Each test session creates a fresh `chatbot_test` database through the owner role,
runs the Alembic migrations, then runs every assertion as `app_user`.
Seed/cleanup fixtures use the owner role. Assertions must not.
"""

import os
import uuid
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from dotenv import dotenv_values
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text

ROOT = Path(__file__).resolve().parents[2]
TEST_DB = "chatbot_test"

_env = {**dotenv_values(ROOT / ".env"), **os.environ}
_host = f"localhost:{_env.get('DB_HOST_PORT', '5433')}"
_owner = f"{_env['POSTGRES_USER']}:{_env['POSTGRES_PASSWORD']}"

OWNER_URL = f"postgresql+psycopg://{_owner}@{_host}/{TEST_DB}"
OWNER_ADMIN_URL = f"postgresql+psycopg://{_owner}@{_host}/postgres"
APP_URL = f"postgresql+psycopg://app_user:{_env['APP_DB_PASSWORD']}@{_host}/{TEST_DB}"

# Must be set before any test imports `app`.
os.environ["DATABASE_URL"] = APP_URL
os.environ["MIGRATOR_DATABASE_URL"] = OWNER_URL
os.environ["JWT_SECRET"] = "test-secret-" + "x" * 32


@pytest.fixture(scope="session", autouse=True)
def _database():
    admin_engine = create_engine(OWNER_ADMIN_URL, isolation_level="AUTOCOMMIT")
    with admin_engine.connect() as conn:
        conn.execute(text(f"DROP DATABASE IF EXISTS {TEST_DB} WITH (FORCE)"))
        conn.execute(text(f"CREATE DATABASE {TEST_DB}"))
    admin_engine.dispose()

    cfg = Config(str(ROOT / "backend" / "alembic.ini"))
    cfg.set_main_option("script_location", str(ROOT / "backend" / "alembic"))
    cfg.set_main_option("sqlalchemy.url", OWNER_URL)
    command.upgrade(cfg, "head")
    yield


@pytest.fixture(scope="session")
def owner_engine(_database):
    """Owner/superuser role: bypasses RLS. ONLY for seed and cleanup."""
    engine = create_engine(OWNER_URL)
    yield engine
    engine.dispose()


@pytest.fixture(scope="session")
def app_engine(_database):
    """app_user role: exactly what FastAPI uses. Subject to RLS."""
    engine = create_engine(APP_URL)
    yield engine
    engine.dispose()


@pytest.fixture(autouse=True)
def _clean_tables(owner_engine):
    yield
    with owner_engine.begin() as conn:
        conn.execute(text("TRUNCATE business, admin, super_admin CASCADE"))


@pytest.fixture
def two_businesses(owner_engine):
    """Two Businesses, each with one Admin, created through the owner role."""
    ids = {}
    with owner_engine.begin() as conn:
        for key in ("a", "b"):
            business_id = uuid.uuid4()
            admin_id = uuid.uuid4()
            conn.execute(
                text("INSERT INTO business (id, name, slug) VALUES (:id, :n, :s)"),
                {"id": business_id, "n": f"Business {key.upper()}", "s": f"business-{key}"},
            )
            conn.execute(
                text(
                    "INSERT INTO admin (id, business_id, email, password_hash, full_name) "
                    "VALUES (:id, :bid, :e, 'x', :n)"
                ),
                {"id": admin_id, "bid": business_id, "e": f"{key}@example.com", "n": f"Admin {key.upper()}"},
            )
            ids[key] = {"business_id": business_id, "admin_id": admin_id}
    return ids


@pytest.fixture
def client():
    from app.main import app

    with TestClient(app) as c:
        yield c


@pytest.fixture
def rls_bypassed(monkeypatch, owner_engine):
    """Every application session uses the owner role: RLS does not apply at all."""
    from app import db

    monkeypatch.setattr(db, "get_engine", lambda: owner_engine)


@pytest.fixture
def fake_models(monkeypatch):
    """Replace the model provider with deterministic fakes (see tests/fakes.py).

    Returns the ScriptedChat so tests can steer it and inspect the prompts it saw.
    """
    from app.ai import models

    from .fakes import HashEmbeddings, ScriptedChat

    chat = ScriptedChat()
    monkeypatch.setattr(models, "get_embeddings", lambda: HashEmbeddings())
    monkeypatch.setattr(models, "get_chat_model", lambda: chat)
    monkeypatch.setattr(models, "get_chat_tool_model", lambda tools: chat)
    return chat
