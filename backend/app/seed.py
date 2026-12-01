"""Idempotent seed: the Super Admin and the "Toko Demo" Business with its Admin and catalog.

Runs as migrator/owner (bypasses RLS), because creating data across Businesses
is an operator task, not an application task.
"""

from pathlib import Path

from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

from app.catalog.csv_import import parse_catalog_csv
from app.catalog.service import import_products
from app.config import get_settings, require
from app.models import Admin, Business, SuperAdmin
from app.security import hash_password

DEMO_BUSINESS_SLUG = "toko-demo"
CATALOG_CSV = Path(__file__).parent / "seed_data" / "toko_demo_products.csv"


def seed() -> None:
    settings = get_settings()
    engine = create_engine(require(settings.migrator_database_url, "MIGRATOR_DATABASE_URL"))
    with Session(engine) as session, session.begin():
        super_email = require(settings.seed_super_admin_email, "SEED_SUPER_ADMIN_EMAIL").lower()
        if session.scalar(text("SELECT 1 FROM super_admin WHERE email = :e"), {"e": super_email}) is None:
            session.add(
                SuperAdmin(
                    email=super_email,
                    password_hash=hash_password(
                        require(settings.seed_super_admin_password, "SEED_SUPER_ADMIN_PASSWORD")
                    ),
                )
            )

        business_id = session.scalar(
            text("SELECT id FROM business WHERE slug = :s"), {"s": DEMO_BUSINESS_SLUG}
        )
        if business_id is None:
            business = Business(name="Toko Demo", slug=DEMO_BUSINESS_SLUG)
            session.add(business)
            session.flush()
            business_id = business.id

        demo_email = require(settings.seed_demo_admin_email, "SEED_DEMO_ADMIN_EMAIL").lower()
        owner_business_id = session.scalar(
            text("SELECT business_id FROM admin WHERE lower(email) = :e"), {"e": demo_email}
        )
        if owner_business_id is not None and owner_business_id != business_id:
            # The demo email is already used by an Admin in another Business
            # (e.g. via signup). Silently skipping would leave Toko Demo without an Admin.
            raise RuntimeError(
                f"SEED_DEMO_ADMIN_EMAIL ({demo_email}) sudah dipakai Admin di Business lain. "
                "Ganti email demo di .env atau hapus Admin tersebut."
            )
        if owner_business_id is None:
            session.add(
                Admin(
                    business_id=business_id,
                    email=demo_email,
                    password_hash=hash_password(
                        require(settings.seed_demo_admin_password, "SEED_DEMO_ADMIN_PASSWORD")
                    ),
                    full_name="Admin Toko Demo",
                )
            )

        seed_catalog(session, business_id)
    print("Seed selesai: Super Admin, Toko Demo, dan katalognya siap.")


def seed_catalog(session: Session, business_id) -> None:
    """Load the demo catalog through the SAME parser and import code an Admin uses.

    Only when the shop has no Products yet: seeding runs on every `docker compose up`, and
    importing again would reset stock the Admin has since edited.
    """
    if session.scalar(text("SELECT 1 FROM product WHERE business_id = :b LIMIT 1"), {"b": business_id}):
        return
    parsed = parse_catalog_csv(CATALOG_CSV.read_bytes())
    if parsed.errors:
        raise RuntimeError(
            "Katalog demo tidak valid: " + "; ".join(f"baris {e.row}: {e.message}" for e in parsed.errors)
        )
    import_products(session, business_id, parsed.products)


if __name__ == "__main__":
    seed()
