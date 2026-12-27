"""Add opt-in RP interaction memory."""

from alembic import op
import sqlalchemy as sa

revision = "0003_rp_engine"
down_revision = "0002_group_management"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "rp_turns",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("chat_id", sa.Integer(), sa.ForeignKey("chats.id", ondelete="CASCADE"), nullable=False),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("trigger_message_id", sa.BigInteger(), nullable=False),
        sa.Column("response_message_id", sa.BigInteger(), nullable=True),
        sa.Column("thread_id", sa.BigInteger(), nullable=True),
        sa.Column("mode", sa.String(length=32), nullable=False),
        sa.Column("scenario", sa.String(length=64), nullable=False),
        sa.Column("prompt_text", sa.Text(), nullable=False),
        sa.Column("response_text", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("chat_id", "trigger_message_id", name="uq_rp_turns_chat_message"),
    )
    op.create_index(
        "ix_rp_turns_chat_thread_created",
        "rp_turns",
        ["chat_id", "thread_id", "created_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_rp_turns_chat_thread_created", table_name="rp_turns")
    op.drop_table("rp_turns")
