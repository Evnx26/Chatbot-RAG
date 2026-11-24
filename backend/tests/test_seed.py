import pytest
from sqlalchemy import text

from app.config import get_settings
from app.seed import seed


@pytest.fixture
def seed_env(monkeypatch):
    values = {
        "SEED_SUPER_ADMIN_EMAIL": "root@example.com",
        "SEED_SUPER_ADMIN_PASSWORD": "super-password-123",
        "SEED_DEMO_ADMIN_EMAIL": "demo@example.com",
        "SEED_DEMO_ADMIN_PASSWORD": "demo-password-123",
    }
    for key, value in values.items():
        monkeypatch.setenv(key, value)
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


def _counts(owner_engine) -> dict[str, int]:
    with owner_engine.connect() as conn:
        return {
            table: conn.execute(text(f"SELECT count(*) FROM {table}")).scalar_one()
            for table in ("business", "admin", "super_admin")
        }


def test_seed_is_idempotent(seed_env, owner_engine):
    seed()
    seed()
    assert _counts(owner_engine) == {"business": 1, "admin": 1, "super_admin": 1}


def test_seed_fails_loudly_when_demo_email_belongs_to_another_business(seed_env, owner_engine):
    with owner_engine.begin() as conn:
        business_id = conn.execute(
            text("INSERT INTO business (name, slug) VALUES ('Toko Lain', 'toko-lain') RETURNING id")
        ).scalar_one()
        conn.execute(
            text(
                "INSERT INTO admin (business_id, email, password_hash, full_name) "
                "VALUES (:b, 'Demo@Example.com', 'x', 'Admin Lain')"
            ),
            {"b": business_id},
        )

    with pytest.raises(RuntimeError, match="sudah dipakai"):
        seed()

    # The seed fails as a whole: no Toko Demo without an Admin, and no Super Admin.
    assert _counts(owner_engine) == {"business": 1, "admin": 1, "super_admin": 0}
