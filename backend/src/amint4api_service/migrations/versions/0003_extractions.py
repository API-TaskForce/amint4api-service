"""extractions"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "provider_key",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("provider", sa.String(), nullable=False),
        sa.Column("ciphertext", sa.LargeBinary(), nullable=False),
        sa.Column("last4", sa.String(length=4), nullable=False),
        sa.Column("checked_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["app_user.id"], name=op.f("fk_provider_key_user_id"), ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_provider_key")),
        sa.UniqueConstraint("user_id", "provider", name=op.f("uq_provider_key_user_id_provider")),
    )
    op.create_table(
        "extraction",
        sa.Column("user_id", sa.Uuid(), nullable=True),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("url", sa.String(), nullable=False),
        sa.Column("domains", postgresql.JSONB(none_as_null=True, astext_type=sa.Text()), nullable=True),
        sa.Column("datasheet_id", sa.Uuid(), nullable=True),
        sa.Column("paid_by", sa.String(), nullable=False),
        sa.Column("limit_usd", sa.Numeric(precision=12, scale=6), nullable=False),
        sa.Column("cost_usd", sa.Numeric(precision=12, scale=6), nullable=False),
        sa.Column("state", sa.String(), nullable=False),
        sa.Column("stage", sa.String(), nullable=True),
        sa.Column("error_code", sa.String(), nullable=True),
        sa.Column("error_message", sa.String(), nullable=True),
        sa.Column("failures", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("cancel_requested_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("heartbeat_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("paid_by in ('own_key', 'service')", name=op.f("ck_extraction_paid_by")),
        sa.CheckConstraint(
            "state in ('waiting', 'running', 'completed', 'failed', 'cancelled', 'interrupted')",
            name=op.f("ck_extraction_state"),
        ),
        sa.ForeignKeyConstraint(
            ["datasheet_id"], ["datasheet.id"], name=op.f("fk_extraction_datasheet_id"), ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(["user_id"], ["app_user.id"], name=op.f("fk_extraction_user_id"), ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_extraction")),
    )
    op.create_index(op.f("ix_extraction_datasheet_id"), "extraction", ["datasheet_id"], unique=False)
    op.create_index("ix_extraction_state_created_at", "extraction", ["state", "created_at"], unique=False)
    op.create_index(op.f("ix_extraction_user_id"), "extraction", ["user_id"], unique=False)
    op.add_column("version", sa.Column("extraction_id", sa.Uuid(), nullable=True))
    op.create_unique_constraint(op.f("uq_version_extraction_id"), "version", ["extraction_id"])
    op.create_foreign_key(
        op.f("fk_version_extraction_id"), "version", "extraction", ["extraction_id"], ["id"], ondelete="SET NULL"
    )


def downgrade() -> None:
    op.drop_constraint(op.f("fk_version_extraction_id"), "version", type_="foreignkey")
    op.drop_constraint(op.f("uq_version_extraction_id"), "version", type_="unique")
    op.drop_column("version", "extraction_id")
    op.drop_index(op.f("ix_extraction_user_id"), table_name="extraction")
    op.drop_index("ix_extraction_state_created_at", table_name="extraction")
    op.drop_index(op.f("ix_extraction_datasheet_id"), table_name="extraction")
    op.drop_table("extraction")
    op.drop_table("provider_key")
