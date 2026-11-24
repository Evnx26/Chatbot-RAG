"""First isolation layer: the business_id filter in application queries (ADR 0001).

test_rls.py proves RLS (the second layer) works on its own. This file proves the
application filter works on its own: the engine is swapped for the owner role,
which bypasses RLS, so removing a query filter turns the tests here red.
"""

import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app import db
from app.main import app
from app.security import AuthContext, create_access_token

from .test_auth_api import auth, signup


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture
def rls_bypassed(monkeypatch, owner_engine):
    """Every application session uses the owner role: RLS does not apply at all."""
    monkeypatch.setattr(db, "get_engine", lambda: owner_engine)


def _admin_count_seen_with_context(owner_engine, business_id: uuid.UUID) -> int:
    with owner_engine.begin() as conn:
        db.set_business_context(conn, business_id)
        return conn.execute(text("SELECT count(*) FROM admin")).scalar_one()


def _two_signed_up_businesses(client):
    token_a = signup(client, "Toko A", "a@example.com").json()["access_token"]
    token_b = signup(client, "Toko B", "b@example.com").json()["access_token"]
    me_a = client.get("/auth/me", headers=auth(token_a)).json()
    me_b = client.get("/auth/me", headers=auth(token_b)).json()
    return (token_a, me_a), (token_b, me_b)


def test_canary_rls_is_really_bypassed_in_this_configuration(client, rls_bypassed, owner_engine):
    """If this is 1, RLS is still active and the tests below do not exercise the application filter."""
    (_, me_a), _ = _two_signed_up_businesses(client)
    assert _admin_count_seen_with_context(owner_engine, uuid.UUID(me_a["business"]["id"])) == 2


def test_admin_list_is_filtered_by_application_query(client, rls_bypassed):
    (token_a, me_a), (_, me_b) = _two_signed_up_businesses(client)
    listing = client.get("/admins", headers=auth(token_a)).json()
    assert [a["id"] for a in listing] == [me_a["admin"]["id"]]
    assert me_b["admin"]["id"] not in [a["id"] for a in listing]


def test_admin_by_id_is_filtered_by_application_query(client, rls_bypassed):
    (token_a, me_a), (_, me_b) = _two_signed_up_businesses(client)
    assert client.get(f"/admins/{me_b['admin']['id']}", headers=auth(token_a)).status_code == 404
    assert client.get(f"/admins/{me_a['admin']['id']}", headers=auth(token_a)).status_code == 200


def test_current_admin_must_belong_to_business_in_token(client, rls_bypassed):
    """A valid but odd token (Admin B with Business A) must be rejected by the application filter."""
    (_, me_a), (_, me_b) = _two_signed_up_businesses(client)
    mismatched = create_access_token(
        AuthContext(uuid.UUID(me_b["admin"]["id"]), uuid.UUID(me_a["business"]["id"]))
    )
    assert client.get("/auth/me", headers=auth(mismatched)).status_code == 401


def test_me_returns_own_business_for_each_admin(client, rls_bypassed):
    (token_a, me_a), (token_b, me_b) = _two_signed_up_businesses(client)
    assert client.get("/auth/me", headers=auth(token_a)).json()["business"]["name"] == "Toko A"
    assert client.get("/auth/me", headers=auth(token_b)).json()["business"]["name"] == "Toko B"
    assert me_a["business"]["id"] != me_b["business"]["id"]
