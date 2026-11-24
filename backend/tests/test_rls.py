"""Isolation between Businesses at the database level (ADR 0001).

Every assertion uses `app_user`. The canary tests prove the harness can tell
a role that bypasses RLS from one that does not.
"""

from sqlalchemy import text

from app.db import set_business_context as _set_business_context


def _count(conn, table: str) -> int:
    return conn.execute(text(f"SELECT count(*) FROM {table}")).scalar_one()


# --- canary: these tests must fail if the harness uses the wrong role ---


def test_app_user_is_not_privileged(app_engine):
    with app_engine.connect() as conn:
        rolsuper, rolbypassrls = conn.execute(
            text("SELECT rolsuper, rolbypassrls FROM pg_roles WHERE rolname = current_user")
        ).one()
    assert conn.engine.url.username == "app_user"
    assert not rolsuper
    assert not rolbypassrls


def test_canary_owner_sees_both_businesses(owner_engine, two_businesses):
    """The owner bypasses RLS. If this is 1, the seed fixture is what is broken."""
    with owner_engine.connect() as conn:
        assert _count(conn, "business") == 2
        assert _count(conn, "admin") == 2


# --- isolation ---


def test_business_a_sees_only_its_own_rows(app_engine, two_businesses):
    a = two_businesses["a"]
    with app_engine.begin() as conn:
        _set_business_context(conn, a["business_id"])
        assert _count(conn, "business") == 1
        assert _count(conn, "admin") == 1
        assert conn.execute(text("SELECT id FROM admin")).scalar_one() == a["admin_id"]


def test_business_a_cannot_read_b_by_direct_id(app_engine, two_businesses):
    a, b = two_businesses["a"], two_businesses["b"]
    with app_engine.begin() as conn:
        _set_business_context(conn, a["business_id"])
        rows = conn.execute(
            text("SELECT * FROM admin WHERE id = :i OR business_id = :b"),
            {"i": b["admin_id"], "b": b["business_id"]},
        ).all()
    assert rows == []


def test_no_business_context_sees_nothing(app_engine, two_businesses):
    with app_engine.begin() as conn:
        assert _count(conn, "business") == 0
        assert _count(conn, "admin") == 0


def test_business_a_cannot_insert_admin_into_b(app_engine, two_businesses):
    import sqlalchemy.exc

    a, b = two_businesses["a"], two_businesses["b"]
    try:
        with app_engine.begin() as conn:
            _set_business_context(conn, a["business_id"])
            conn.execute(
                text(
                    "INSERT INTO admin (business_id, email, password_hash, full_name) "
                    "VALUES (:b, 'evil@example.com', 'x', 'Evil')"
                ),
                {"b": b["business_id"]},
            )
    except sqlalchemy.exc.DBAPIError:
        return
    raise AssertionError("insert lintas Business seharusnya ditolak policy WITH CHECK")


def test_business_a_cannot_update_b_rows(app_engine, owner_engine, two_businesses):
    a, b = two_businesses["a"], two_businesses["b"]
    with app_engine.begin() as conn:
        _set_business_context(conn, a["business_id"])
        updated = conn.execute(
            text("UPDATE admin SET full_name = 'hacked' WHERE id = :i"), {"i": b["admin_id"]}
        ).rowcount
    assert updated == 0
    with owner_engine.connect() as conn:
        name = conn.execute(
            text("SELECT full_name FROM admin WHERE id = :i"), {"i": b["admin_id"]}
        ).scalar_one()
    assert name == "Admin B"


def test_business_context_does_not_leak_across_transactions(app_engine, two_businesses):
    """set_config(..., true) is per transaction: a pooled connection carries no context."""
    a = two_businesses["a"]
    with app_engine.begin() as conn:
        _set_business_context(conn, a["business_id"])
        assert _count(conn, "admin") == 1
    with app_engine.begin() as conn:
        assert _count(conn, "admin") == 0


def test_super_admin_table_is_unreachable_for_app_user(app_engine):
    import sqlalchemy.exc

    try:
        with app_engine.begin() as conn:
            conn.execute(text("SELECT * FROM super_admin"))
    except sqlalchemy.exc.DBAPIError:
        return
    raise AssertionError("app_user tidak boleh punya akses ke super_admin (ADR 0003)")


def test_every_table_with_business_id_has_forced_rls(owner_engine):
    """Guard for future tables: a new Business-owned table without RLS = a red test."""
    with owner_engine.connect() as conn:
        rows = conn.execute(
            text(
                """
                SELECT c.relname, c.relrowsecurity, c.relforcerowsecurity
                FROM pg_class c
                JOIN pg_namespace n ON n.oid = c.relnamespace
                WHERE n.nspname = 'public' AND c.relkind = 'r'
                  AND (c.relname = 'business' OR EXISTS (
                        SELECT 1 FROM pg_attribute a
                        WHERE a.attrelid = c.oid AND a.attname = 'business_id' AND NOT a.attisdropped))
                """
            )
        ).all()
    assert {r.relname for r in rows} >= {"business", "admin"}
    for name, enabled, forced in rows:
        assert enabled and forced, f"RLS belum aktif dan di-FORCE pada tabel {name}"
