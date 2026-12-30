"""cost of each version, and what an extraction is doing"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("version", sa.Column("cost_usd", sa.Numeric(precision=12, scale=6), nullable=True))
    op.execute("UPDATE version SET cost_usd = e.cost_usd FROM extraction e WHERE e.id = version.extraction_id")
    op.add_column(
        "extraction", sa.Column("activity", postgresql.JSONB(none_as_null=True, astext_type=sa.Text()), nullable=True)
    )


def downgrade() -> None:
    op.drop_column("extraction", "activity")
    op.drop_column("version", "cost_usd")
