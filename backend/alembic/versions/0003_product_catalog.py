"""product and product_variant, public slug lookup, product_not_found reason

Revision ID: 0003
Revises: 0002
Create Date: 2026-11-30
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

from app.rls import enable_business_rls

revision = "0003"
down_revision = "0002a"
branch_labels = None
depends_on = None


def _id() -> sa.Column:
    return sa.Column(
        "id",
        postgresql.UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )


def _business_id() -> sa.Column:
    return sa.Column(
        "business_id",
        postgresql.UUID(as_uuid=True),
        sa.ForeignKey("business.id", ondelete="CASCADE"),
        nullable=False,
    )


def _timestamp(name: str) -> sa.Column:
    return sa.Column(name, sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False)


def upgrade() -> None:
    op.create_table(
        "product",
        _id(),
        _business_id(),
        sa.Column("name", sa.Text, nullable=False),
        # Stable per-Business URL part: the landing page and later the chat's product card use it.
        sa.Column("slug", sa.Text, nullable=False),
        sa.Column("category", sa.Text, nullable=False),
        sa.Column("gender", sa.Text, nullable=False),
        # Whole rupiah. Never a float: prices are compared and printed exactly.
        sa.Column("price", sa.Integer, nullable=False),
        sa.Column("description", sa.Text, nullable=False, server_default=""),
        sa.Column("image_url", sa.Text, nullable=True),
        sa.Column("is_active", sa.Boolean, nullable=False, server_default=sa.true()),
        _timestamp("created_at"),
        _timestamp("updated_at"),
        sa.CheckConstraint(
            "category IN ('baju', 'celana', 'rok', 'aksesoris')", name="ck_product_category"
        ),
        sa.CheckConstraint("gender IN ('pria', 'wanita', 'unisex')", name="ck_product_gender"),
        sa.CheckConstraint("price >= 0", name="ck_product_price_not_negative"),
        # Importing the same file again must update, never duplicate.
        sa.UniqueConstraint("business_id", "name", name="uq_product_business_name"),
        sa.UniqueConstraint("business_id", "slug", name="uq_product_business_slug"),
        # Target of the composite foreign key below.
        sa.UniqueConstraint("id", "business_id", name="uq_product_id_business"),
    )
    op.create_index("ix_product_business_id", "product", ["business_id"])

    op.create_table(
        "product_variant",
        _id(),
        _business_id(),
        sa.Column("product_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("color", sa.Text, nullable=False),
        sa.Column("size", sa.Text, nullable=False),
        sa.Column("stock", sa.Integer, nullable=False),
        # Canonical forms are enforced by the database so every writer, and every filter the
        # bot builds, agrees on them: "Hitam" and "hitam" can never be two colors.
        sa.CheckConstraint("color = lower(btrim(color)) AND color <> ''", name="ck_variant_color_canonical"),
        sa.CheckConstraint("size = upper(btrim(size)) AND size <> ''", name="ck_variant_size_canonical"),
        sa.CheckConstraint("stock >= 0", name="ck_variant_stock_not_negative"),
        sa.UniqueConstraint("product_id", "color", "size", name="uq_variant_product_color_size"),
        sa.ForeignKeyConstraint(
            ["product_id", "business_id"],
            ["product.id", "product.business_id"],
            ondelete="CASCADE",
            name="fk_variant_product_same_business",
        ),
    )
    op.create_index("ix_variant_business_id", "product_variant", ["business_id"])
    op.create_index("ix_variant_product_id", "product_variant", ["product_id"])

    enable_business_rls("product")
    enable_business_rls("product_variant")

    # The public storefront has no login, so there is no Business context yet and RLS hides
    # every row. This narrow lookup (slug -> id, name) runs with the function owner's rights,
    # exactly like auth_find_admin_by_email. Everything after it reads through a normal
    # Business-scoped session.
    op.execute(
        """
        CREATE FUNCTION public_find_business_by_slug(p_slug text)
          RETURNS TABLE (id uuid, name text)
          LANGUAGE sql STABLE SECURITY DEFINER
          SET search_path = public, pg_temp
          AS $$
            SELECT b.id, b.name FROM business b WHERE b.slug = p_slug LIMIT 1
          $$
        """
    )
    op.execute("REVOKE ALL ON FUNCTION public_find_business_by_slug(text) FROM PUBLIC")
    op.execute("GRANT EXECUTE ON FUNCTION public_find_business_by_slug(text) TO app_user")

    # A Visitor asking for something the shop does not sell is answered ("we don't have it"),
    # and also kept as a demand signal for the Admin, under its own reason.
    op.drop_constraint("ck_unanswered_question_reason", "unanswered_question")
    op.create_check_constraint(
        "ck_unanswered_question_reason",
        "unanswered_question",
        "reason IN ('not_in_knowledge', 'model_error', 'product_not_found')",
    )

    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON product, product_variant TO app_user")


def downgrade() -> None:
    # The older constraint does not know this reason, so those rows (a demand signal that only
    # exists with a catalog) must go first or the constraint cannot be created.
    op.execute("DELETE FROM unanswered_question WHERE reason = 'product_not_found'")
    op.drop_constraint("ck_unanswered_question_reason", "unanswered_question")
    op.create_check_constraint(
        "ck_unanswered_question_reason",
        "unanswered_question",
        "reason IN ('not_in_knowledge', 'model_error')",
    )
    op.execute("DROP FUNCTION public_find_business_by_slug(text)")
    op.drop_table("product_variant")
    op.drop_table("product")
