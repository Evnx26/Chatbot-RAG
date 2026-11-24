"""Row-Level Security helpers shared by Alembic migrations (ADR 0001).

Every Business-owned table MUST be passed through enable_business_rls().
tests/test_rls.py fails if a table with a business_id column is missed.
"""

from alembic import op

BUSINESS_PREDICATE = "app_current_business_id()"


def enable_business_rls(table: str, column: str = "business_id") -> None:
    """Enable and FORCE RLS on `table`, scoped by `column` (the owning Business)."""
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
