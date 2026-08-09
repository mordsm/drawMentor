"""add student profile fields

Revision ID: 0003_student_profile
Revises: 0002_drawing_metadata
Create Date: 2026-08-07
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "0003_student_profile"
down_revision = "0002_drawing_metadata"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("students", sa.Column("display_name", sa.String(length=128), nullable=True))
    op.add_column("students", sa.Column("learning_goals", sa.JSON(), nullable=True))
    op.add_column("students", sa.Column("preferences_json", sa.JSON(), nullable=True))
    op.add_column("students", sa.Column("privacy_consent", sa.Boolean(), nullable=True, server_default=sa.true()))
    op.add_column("students", sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    op.drop_column("students", "updated_at")
    op.drop_column("students", "privacy_consent")
    op.drop_column("students", "preferences_json")
    op.drop_column("students", "learning_goals")
    op.drop_column("students", "display_name")
