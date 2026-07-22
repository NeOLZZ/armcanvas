"""Add explicit camera backends and depth settings.

Revision ID: 20260722_0007
Revises: 20260722_0006
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20260722_0007"
down_revision: str | None = "20260722_0006"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("camera_configs") as batch:
        batch.add_column(sa.Column("backend", sa.String(length=24), nullable=False, server_default="opencv"))
        batch.add_column(sa.Column("device_id", sa.String(length=240), nullable=True))
        batch.add_column(sa.Column("use_depth", sa.Boolean(), nullable=False, server_default=sa.false()))


def downgrade() -> None:
    with op.batch_alter_table("camera_configs") as batch:
        batch.drop_column("use_depth")
        batch.drop_column("device_id")
        batch.drop_column("backend")
