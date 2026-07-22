"""Record the SO-101 Standard or Pro power profile.

Revision ID: 20260722_0004
Revises: 20260722_0003
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20260722_0004"
down_revision: str | None = "20260722_0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Profiles created before this migration always stored a 12V follower, so
    # they represent the Pro wiring profile. New profiles default to Standard.
    op.add_column(
        "hardware_profiles",
        sa.Column("kit_variant", sa.String(length=16), nullable=False, server_default="pro"),
    )
    op.add_column(
        "hardware_profiles",
        sa.Column("leader_serial_number", sa.String(length=240), nullable=True),
    )
    op.add_column(
        "hardware_profiles",
        sa.Column("follower_serial_number", sa.String(length=240), nullable=True),
    )
    op.create_index("ix_hardware_profiles_kit_variant", "hardware_profiles", ["kit_variant"])


def downgrade() -> None:
    op.drop_index("ix_hardware_profiles_kit_variant", table_name="hardware_profiles")
    op.drop_column("hardware_profiles", "follower_serial_number")
    op.drop_column("hardware_profiles", "leader_serial_number")
    op.drop_column("hardware_profiles", "kit_variant")
