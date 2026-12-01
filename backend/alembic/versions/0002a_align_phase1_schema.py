"""align the Phase 1 schema: message roles visitor/bot, unanswered_question.reason

Revision ID: 0002a
Revises: 0002
Create Date: 2026-12-01

Migration 0002 was edited after it had already been applied (commit 5c0728f renamed the message
roles from user/assistant to visitor/bot and added unanswered_question.reason). A database that
had run the earlier 0002 did not receive those changes, and every conversation turn failed on
ck_message_role. 0002 is back to what was first released, and this migration brings both kinds of
database to the same shape. It is idempotent: a database created while 0002 still carried the
edits already has the result, and running it changes nothing there.

The migrator role is a superuser (it owns the tables and bypasses RLS), which the UPDATEs rely
on, like every other data migration here.
"""

from alembic import op

revision = "0002a"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Roles: drop the check first, because the new values would violate the old one.
    op.execute("ALTER TABLE message DROP CONSTRAINT IF EXISTS ck_message_role")
    op.execute("UPDATE message SET role = 'visitor' WHERE role = 'user'")
    op.execute("UPDATE message SET role = 'bot' WHERE role = 'assistant'")
    op.create_check_constraint("ck_message_role", "message", "role IN ('visitor', 'bot')")

    # Why a question was logged. not_in_knowledge: the bot declined for lack of Knowledge.
    # model_error: the provider failed, so the Visitor got no answer at all. Rows logged before
    # the column existed were all declines, which is what the default backfills.
    op.execute(
        "ALTER TABLE unanswered_question ADD COLUMN IF NOT EXISTS reason text NOT NULL DEFAULT 'not_in_knowledge'"
    )
    op.execute("ALTER TABLE unanswered_question DROP CONSTRAINT IF EXISTS ck_unanswered_question_reason")
    op.create_check_constraint(
        "ck_unanswered_question_reason", "unanswered_question", "reason IN ('not_in_knowledge', 'model_error')"
    )


def downgrade() -> None:
    op.execute("ALTER TABLE unanswered_question DROP CONSTRAINT IF EXISTS ck_unanswered_question_reason")
    op.execute("ALTER TABLE unanswered_question DROP COLUMN IF EXISTS reason")

    op.execute("ALTER TABLE message DROP CONSTRAINT IF EXISTS ck_message_role")
    op.execute("UPDATE message SET role = 'user' WHERE role = 'visitor'")
    op.execute("UPDATE message SET role = 'assistant' WHERE role = 'bot'")
    op.create_check_constraint("ck_message_role", "message", "role IN ('user', 'assistant')")
