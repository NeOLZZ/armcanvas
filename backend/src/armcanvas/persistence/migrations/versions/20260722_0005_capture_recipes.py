"""Add reusable capture recipes.

Revision ID: 20260722_0005
Revises: 20260722_0004
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20260722_0005"
down_revision: str | None = "20260722_0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "capture_recipes",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("profile_id", sa.String(length=36), nullable=False),
        sa.Column("repo_id", sa.String(length=200), nullable=False),
        sa.Column("task", sa.Text(), nullable=False),
        sa.Column("episode_count", sa.Integer(), nullable=False),
        sa.Column("episode_duration_s", sa.Integer(), nullable=False),
        sa.Column("reset_duration_s", sa.Integer(), nullable=False),
        sa.Column("fps", sa.Integer(), nullable=False),
        sa.Column("camera_ids_json", sa.Text(), nullable=False),
        sa.Column("push_to_hub", sa.Boolean(), nullable=False),
        sa.Column("hub_private", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["profile_id"], ["hardware_profiles.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_capture_recipes_profile_id", "capture_recipes", ["profile_id"])


def downgrade() -> None:
    op.drop_index("ix_capture_recipes_profile_id", table_name="capture_recipes")
    op.drop_table("capture_recipes")
