"""Add reproducible training recipes.

Revision ID: 20260722_0006
Revises: 20260722_0005
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20260722_0006"
down_revision: str | None = "20260722_0005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "training_recipes",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("dataset_id", sa.String(length=36), nullable=False),
        sa.Column("policy_type", sa.String(length=32), nullable=False),
        sa.Column("steps", sa.Integer(), nullable=False),
        sa.Column("batch_size", sa.Integer(), nullable=False),
        sa.Column("save_freq", sa.Integer(), nullable=False),
        sa.Column("log_freq", sa.Integer(), nullable=False),
        sa.Column("num_workers", sa.Integer(), nullable=False),
        sa.Column("device", sa.String(length=16), nullable=False),
        sa.Column("use_amp", sa.Boolean(), nullable=False),
        sa.Column("wandb_enabled", sa.Boolean(), nullable=False),
        sa.Column("wandb_project", sa.String(length=120), nullable=False),
        sa.Column("push_to_hub", sa.Boolean(), nullable=False),
        sa.Column("model_repo_id", sa.String(length=200), nullable=True),
        sa.Column("pretrained_model", sa.String(length=300), nullable=True),
        sa.Column("peft_enabled", sa.Boolean(), nullable=False),
        sa.Column("peft_rank", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_training_recipes_dataset_id", "training_recipes", ["dataset_id"])
    op.create_index("ix_training_recipes_policy_type", "training_recipes", ["policy_type"])


def downgrade() -> None:
    op.drop_index("ix_training_recipes_policy_type", table_name="training_recipes")
    op.drop_index("ix_training_recipes_dataset_id", table_name="training_recipes")
    op.drop_table("training_recipes")
