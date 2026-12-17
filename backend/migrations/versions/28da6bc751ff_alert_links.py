"""Store reviewed job alert candidates separately from message text."""

import sqlalchemy as sa
from alembic import op

revision = "28da6bc751ff"
down_revision = "291511c8cfc9"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "notifications", sa.Column("links", sa.JSON(), nullable=False, server_default="[]")
    )


def downgrade():
    op.drop_column("notifications", "links")
