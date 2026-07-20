"""Add hardware profiles for Phase 2.

Revision ID: 20260721_0002
Revises: 20260720_0001
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20260721_0002"
down_revision: str | None = "20260720_0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "hardware_profiles",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("model", sa.String(length=32), nullable=False),
        sa.Column("leader_port", sa.String(length=240), nullable=False),
        sa.Column("follower_port", sa.String(length=240), nullable=False),
        sa.Column("leader_voltage", sa.Integer(), nullable=False),
        sa.Column("follower_voltage", sa.Integer(), nullable=False),
        sa.Column("safety_confirmations_json", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_hardware_profiles_model", "hardware_profiles", ["model"])


def downgrade() -> None:
    op.drop_index("ix_hardware_profiles_model", table_name="hardware_profiles")
    op.drop_table("hardware_profiles")
