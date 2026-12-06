"""add tutor decisions, practice logs, and 3-level realtime coaching tables

Revision ID: 0004_tutor_and_realtime
Revises: 0003_student_profile
Create Date: 2026-12-06
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "0004_tutor_and_realtime"
down_revision = "0003_student_profile"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "student_decisions",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("student_id", sa.String(length=64), sa.ForeignKey("students.id"), nullable=False),
        sa.Column("drawing_id", sa.String(length=64), sa.ForeignKey("drawings.id"), nullable=True),
        sa.Column("lesson_id", sa.String(length=64), nullable=True),
        sa.Column("rule_id", sa.String(length=96), nullable=False),
        sa.Column("action", sa.String(length=64), nullable=False),
        sa.Column("target_skill_id", sa.String(length=64), nullable=False),
        sa.Column("recommended_exercise_id", sa.String(length=128), nullable=False),
        sa.Column("rationale_he", sa.Text(), nullable=False),
        sa.Column("evidence_summary", sa.JSON(), nullable=False),
        sa.Column("confidence", sa.Float(), nullable=False, server_default="0.75"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_student_decisions_student_id", "student_decisions", ["student_id"])
    op.create_index("ix_student_decisions_target_skill_id", "student_decisions", ["target_skill_id"])

    op.create_table(
        "student_practice_logs",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("student_id", sa.String(length=64), sa.ForeignKey("students.id"), nullable=False),
        sa.Column("drawing_id", sa.String(length=64), sa.ForeignKey("drawings.id"), nullable=True),
        sa.Column("skill_id", sa.String(length=64), nullable=False),
        sa.Column("difficulty_level", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("duration_seconds", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("coaching_level", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_student_practice_logs_student_id", "student_practice_logs", ["student_id"])

    op.create_table(
        "coaching_sessions",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("student_id", sa.String(length=64), sa.ForeignKey("students.id"), nullable=False),
        sa.Column("level", sa.Integer(), nullable=False),
        sa.Column("skill_id", sa.String(length=64), nullable=False),
        sa.Column("exercise_id", sa.String(length=128), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="active"),
        sa.Column("media_consent_granted", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("interval_seconds", sa.Integer(), nullable=False, server_default="5"),
        sa.Column("feedback_frequency", sa.String(length=24), nullable=False, server_default="medium"),
        sa.Column("is_muted", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("current_step_index", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("steps_json", sa.JSON(), nullable=False),
        sa.Column("state_json", sa.JSON(), nullable=False),
        sa.Column("total_frames_received", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("total_frames_analyzed", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("total_interventions", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("estimated_cost_usd", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("avg_latency_ms", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_coaching_sessions_student_id", "coaching_sessions", ["student_id"])

    op.create_table(
        "coaching_events",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("session_id", sa.String(length=64), sa.ForeignKey("coaching_sessions.id"), nullable=False),
        sa.Column("event_type", sa.String(length=48), nullable=False),
        sa.Column("step_index", sa.Integer(), nullable=False, default=0),
        sa.Column("frame_fingerprint", sa.String(length=64), nullable=True),
        sa.Column("change_score", sa.Float(), nullable=True),
        sa.Column("intervened", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("suppression_reason", sa.String(length=64), nullable=True),
        sa.Column("latency_ms", sa.Float(), nullable=True),
        sa.Column("payload_json", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_coaching_events_session_id", "coaching_events", ["session_id"])


def downgrade() -> None:
    op.drop_index("ix_coaching_events_session_id", table_name="coaching_events")
    op.drop_table("coaching_events")
    op.drop_index("ix_coaching_sessions_student_id", table_name="coaching_sessions")
    op.drop_table("coaching_sessions")
    op.drop_index("ix_student_practice_logs_student_id", table_name="student_practice_logs")
    op.drop_table("student_practice_logs")
    op.drop_index("ix_student_decisions_target_skill_id", table_name="student_decisions")
    op.drop_index("ix_student_decisions_student_id", table_name="student_decisions")
    op.drop_table("student_decisions")
