"""initial schema: business, admin, super_admin, RLS

Revision ID: 0001
Revises:
Create Date: 2026-11-23
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None

# Every Business-owned table MUST call enable_business_rls() with the column that
# points to its owning Business (business_id, or id for the business table).
BUSINESS_PREDICATE = "app_current_business_id()"


def enable_business_rls(table: str, column: str) -> None:
    op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
    # FORCE: the table owner is subject to the policy too (superusers still bypass).
    op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
    op.execute(
        f"""
        CREATE POLICY business_isolation ON {table}
          USING ({column} = {BUSINESS_PREDICATE})
          WITH CHECK ({column} = {BUSINESS_PREDICATE})
        """
    )


def upgrade() -> None:
    # app_user is created by db/init/01-app-role.sh, which only runs when the
    # Postgres volume is first created. Fail with a clear message if the role is missing.
    op.execute(
        """
        DO $$
        BEGIN
          IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'app_user') THEN
            RAISE EXCEPTION 'Role app_user belum ada. db/init/01-app-role.sh hanya jalan '
              'saat volume Postgres pertama kali dibuat. Untuk volume lama jalankan: '
              'docker compose down -v';
          END IF;
        END $$
        """
    )

    op.execute("CREATE EXTENSION IF NOT EXISTS vector")

    # Business context per transaction. If it is not set the result is NULL, so the
    # policy lets no row through (fail closed).
    op.execute(
        """
        CREATE FUNCTION app_current_business_id() RETURNS uuid
          LANGUAGE sql STABLE
          AS $$ SELECT NULLIF(current_setting('app.current_business_id', true), '')::uuid $$
        """
    )

    op.create_table(
        "business",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column("name", sa.Text, nullable=False),
        sa.Column("slug", sa.Text, nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.UniqueConstraint("slug", name="uq_business_slug"),
    )
    op.create_table(
        "admin",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column(
            "business_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("business.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("email", sa.Text, nullable=False),
        sa.Column("password_hash", sa.Text, nullable=False),
        sa.Column("full_name", sa.Text, nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
    )
    op.create_index("ix_admin_business_id", "admin", ["business_id"])
    # Login uses only email + password, so the email is globally unique.
    op.execute("CREATE UNIQUE INDEX uq_admin_email_lower ON admin (lower(email))")

    op.create_table(
        "super_admin",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column("email", sa.Text, nullable=False, unique=True),
        sa.Column("password_hash", sa.Text, nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
    )

    enable_business_rls("business", "id")
    enable_business_rls("admin", "business_id")

    # Login must look an Admin up by email BEFORE any Business context exists, yet
    # RLS hides every row. This narrow path runs with the function owner's rights
    # (bypassing RLS) and returns at most one Admin per email.
    op.execute(
        """
        CREATE FUNCTION auth_find_admin_by_email(p_email text)
          RETURNS TABLE (
            id uuid, business_id uuid, email text, password_hash text, full_name text
          )
          LANGUAGE sql STABLE SECURITY DEFINER
          SET search_path = public, pg_temp
          AS $$
            SELECT a.id, a.business_id, a.email, a.password_hash, a.full_name
            FROM admin a
            WHERE lower(a.email) = lower(p_email)
            LIMIT 1
          $$
        """
    )
    op.execute("REVOKE ALL ON FUNCTION auth_find_admin_by_email(text) FROM PUBLIC")
    op.execute("GRANT EXECUTE ON FUNCTION auth_find_admin_by_email(text) TO app_user")

    # Minimum privileges for app_user. super_admin is deliberately granted nothing
    # (ADR 0003); grants are only added in Phase 6 if needed.
    op.execute("GRANT SELECT, INSERT, UPDATE ON business, admin TO app_user")


def downgrade() -> None:
    op.execute("DROP FUNCTION auth_find_admin_by_email(text)")
    op.drop_table("super_admin")
    op.drop_table("admin")
    op.drop_table("business")
    op.execute("DROP FUNCTION app_current_business_id()")
