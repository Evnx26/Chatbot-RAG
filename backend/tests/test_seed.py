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


def _stock_of(owner_engine, product_name: str, color: str, size: str) -> int:
    with owner_engine.connect() as conn:
        return conn.execute(
            text(
                "SELECT v.stock FROM product_variant v JOIN product p ON p.id = v.product_id "
                "WHERE p.name = :n AND v.color = :c AND v.size = :s"
            ),
            {"n": product_name, "c": color, "s": size},
        ).scalar_one()


def test_seed_loads_the_demo_catalog_through_the_real_import(seed_env, owner_engine):
    seed()
    with owner_engine.connect() as conn:
        products = conn.execute(text("SELECT count(*) FROM product")).scalar_one()
        sold_out = conn.execute(text("SELECT count(*) FROM product_variant WHERE stock = 0")).scalar_one()
        categories = set(conn.execute(text("SELECT DISTINCT category FROM product")).scalars())
    assert products >= 15
    assert sold_out >= 3  # sold-out variants exist, so "ada atau habis" can be tested
    assert categories == {"baju", "celana", "rok", "aksesoris"}


def test_reseeding_does_not_reset_stock_the_admin_has_edited(seed_env, owner_engine):
    seed()
    with owner_engine.begin() as conn:
        conn.execute(
            text(
                "UPDATE product_variant SET stock = 99 WHERE color = 'hitam' AND size = 'M' "
                "AND product_id = (SELECT id FROM product WHERE name = 'Rok Mini Denim')"
            )
        )
    seed()  # runs on every `docker compose up`
    assert _stock_of(owner_engine, "Rok Mini Denim", "hitam", "M") == 99
