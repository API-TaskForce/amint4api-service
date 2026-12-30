"""catalogue"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("create extension if not exists unaccent")  # to search without accents
    op.create_table(
        "collection",
        sa.Column("description", sa.String(), nullable=True),
        sa.Column("owner_id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("visibility", sa.String(), nullable=False),
        sa.Column("hidden_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("visibility in ('private', 'public')", name=op.f("ck_collection_visibility")),
        sa.ForeignKeyConstraint(["owner_id"], ["app_user.id"], name=op.f("fk_collection_owner_id"), ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_collection")),
    )
    op.create_index(
        "uq_collection_owner_id_name", "collection", ["owner_id", sa.literal_column("lower(name)")], unique=True
    )
    op.create_table(
        "datasheet",
        sa.Column("url", sa.String(), nullable=True),
        sa.Column("owner_id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("visibility", sa.String(), nullable=False),
        sa.Column("hidden_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("visibility in ('private', 'public')", name=op.f("ck_datasheet_visibility")),
        sa.ForeignKeyConstraint(["owner_id"], ["app_user.id"], name=op.f("fk_datasheet_owner_id"), ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_datasheet")),
    )
    op.create_index(
        "uq_datasheet_owner_id_name", "datasheet", ["owner_id", sa.literal_column("lower(name)")], unique=True
    )
    op.create_table(
        "collection_datasheet",
        sa.Column("collection_id", sa.Uuid(), nullable=False),
        sa.Column("datasheet_id", sa.Uuid(), nullable=False),
        sa.Column("added_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(
            ["collection_id"], ["collection.id"], name=op.f("fk_collection_datasheet_collection_id"), ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["datasheet_id"], ["datasheet.id"], name=op.f("fk_collection_datasheet_datasheet_id"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("collection_id", "datasheet_id", name=op.f("pk_collection_datasheet")),
    )
    op.create_index(
        op.f("ix_collection_datasheet_datasheet_id"), "collection_datasheet", ["datasheet_id"], unique=False
    )
    op.create_table(
        "version",
        sa.Column("datasheet_id", sa.Uuid(), nullable=False),
        sa.Column("number", sa.Integer(), nullable=False),
        sa.Column("origin", sa.String(), nullable=False),
        sa.Column("yaml", sa.String(), nullable=False),
        sa.Column("valid", sa.Boolean(), nullable=False),
        sa.Column("incomplete", sa.Boolean(), nullable=False),
        sa.Column("errors", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("warnings", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("datasheet_date", sa.Date(), nullable=True),
        sa.Column("currency", sa.String(), nullable=True),
        sa.Column("plan_count", sa.Integer(), nullable=False),
        sa.Column("produced_by", postgresql.JSONB(none_as_null=True, astext_type=sa.Text()), nullable=True),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("origin in ('generated', 'uploaded', 'reference')", name=op.f("ck_version_origin")),
        sa.CheckConstraint("number > 0", name=op.f("ck_version_number")),
        sa.ForeignKeyConstraint(
            ["datasheet_id"], ["datasheet.id"], name=op.f("fk_version_datasheet_id"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_version")),
        sa.UniqueConstraint("datasheet_id", "number", name=op.f("uq_version_datasheet_id_number")),
    )
    op.create_table(
        "fact",
        sa.Column("version_id", sa.Uuid(), nullable=False),
        sa.Column("code", sa.String(), nullable=False),
        sa.Column("kind", sa.String(), nullable=False),
        sa.Column("conflict", sa.Boolean(), nullable=False),
        sa.Column("data", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["version_id"], ["version.id"], name=op.f("fk_fact_version_id"), ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_fact")),
        sa.UniqueConstraint("version_id", "code", name=op.f("uq_fact_version_id_code")),
    )


def downgrade() -> None:
    op.drop_table("fact")
    op.drop_table("version")
    op.drop_index(op.f("ix_collection_datasheet_datasheet_id"), table_name="collection_datasheet")
    op.drop_table("collection_datasheet")
    op.drop_index("uq_datasheet_owner_id_name", table_name="datasheet")
    op.drop_table("datasheet")
    op.drop_index("uq_collection_owner_id_name", table_name="collection")
    op.drop_table("collection")
    op.execute("drop extension if exists unaccent")
