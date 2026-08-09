"""initial schema

Revision ID: 0001_initial
Revises:
Create Date: 2026-08-05
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "students",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("experience_level", sa.String(length=32), nullable=False),
        sa.Column("preferred_feedback_length", sa.String(length=32), nullable=False),
        sa.Column("preferred_tone", sa.String(length=32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_table(
        "drawings",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("student_id", sa.String(length=64), sa.ForeignKey("students.id"), nullable=False),
        sa.Column("image_path", sa.String(length=512), nullable=False),
        sa.Column("storage_url", sa.String(length=512), nullable=False),
        sa.Column("mime_type", sa.String(length=128), nullable=False),
        sa.Column("task_description", sa.Text(), nullable=False),
        sa.Column("student_intent", sa.Text(), nullable=True),
        sa.Column("medium", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_table(
        "assessments",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("request_id", sa.String(length=128), nullable=False, unique=True),
        sa.Column("drawing_id", sa.String(length=64), sa.ForeignKey("drawings.id"), nullable=False),
        sa.Column("payload_json", sa.JSON(), nullable=False),
        sa.Column("confidence", sa.Float(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_table(
        "teaching_feedback",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("request_id", sa.String(length=128), nullable=False, unique=True),
        sa.Column("assessment_id", sa.String(length=64), sa.ForeignKey("assessments.id"), nullable=False),
        sa.Column("payload_json", sa.JSON(), nullable=False),
        sa.Column("confidence", sa.Float(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_table(
        "student_skill_observations",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("student_id", sa.String(length=64), sa.ForeignKey("students.id"), nullable=False),
        sa.Column("drawing_id", sa.String(length=64), sa.ForeignKey("drawings.id"), nullable=False),
        sa.Column("skill_id", sa.String(length=128), nullable=False),
        sa.Column("score", sa.Float(), nullable=False),
        sa.Column("confidence", sa.Float(), nullable=False),
        sa.Column("evidence_finding_ids", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("student_skill_observations")
    op.drop_table("teaching_feedback")
    op.drop_table("assessments")
    op.drop_table("drawings")
    op.drop_table("students")
