"""web"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("collection", sa.Column("icon", sa.String(), server_default="folder", nullable=False))
    op.add_column(
        "service_settings",
        sa.Column("max_datasheets_per_user", sa.Integer(), server_default=sa.text("200"), nullable=False),
    )
    op.add_column("version", sa.Column("endpoint_count", sa.Integer(), nullable=True))
    op.add_column("version", sa.Column("conflict_count", sa.Integer(), nullable=True))
    op.add_column("version", sa.Column("min_price", sa.Double(), nullable=True))
    op.add_column("version", sa.Column("max_price", sa.Double(), nullable=True))
    op.add_column(
        "version", sa.Column("evidence", postgresql.JSONB(none_as_null=True, astext_type=sa.Text()), nullable=True)
    )


def downgrade() -> None:
    op.drop_column("version", "evidence")
    op.drop_column("version", "max_price")
    op.drop_column("version", "min_price")
    op.drop_column("version", "conflict_count")
    op.drop_column("version", "endpoint_count")
    op.drop_column("service_settings", "max_datasheets_per_user")
    op.drop_column("collection", "icon")
