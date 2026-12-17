"""v2 CivicFlow upgrade: users, sessions, attachments, relationships, feedback, notifications, ML registry

Revision ID: 0002_v2_civicflow_upgrade
Revises: 0001_v1_baseline
Create Date: 2026-12-17
"""

from __future__ import annotations

import secrets
from alembic import op
import sqlalchemy as sa

revision = "0002_v2_civicflow_upgrade"
down_revision = "0001_v1_baseline"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("email", sa.String(length=160), nullable=False),
        sa.Column("full_name", sa.String(length=120), nullable=False),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("role", sa.String(length=32), nullable=False, server_default="citizen"),
        sa.Column("department_id", sa.Integer(), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("is_demo_account", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("failed_login_attempts", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("locked_until", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["department_id"], ["departments.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("email"),
    )
    op.create_index("ix_users_email", "users", ["email"])
    op.create_index("ix_users_role", "users", ["role"])

    op.create_table(
        "user_sessions",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("session_token_hash", sa.String(length=128), nullable=False),
        sa.Column("csrf_token", sa.String(length=128), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("session_token_hash"),
    )
    op.create_index("ix_user_sessions_token", "user_sessions", ["session_token_hash"])

    with op.batch_alter_table("sla_configs") as batch_op:
        batch_op.add_column(sa.Column("triage_hours", sa.Integer(), nullable=False, server_default="6"))
        batch_op.add_column(sa.Column("working_hours_only", sa.Boolean(), nullable=False, server_default=sa.false()))
        batch_op.add_column(
            sa.Column(
                "priority_multipliers_json",
                sa.Text(),
                nullable=False,
                server_default='{"Critical":0.25,"High":0.5,"Medium":1.0,"Low":1.5}',
            )
        )

    with op.batch_alter_table("complaints") as batch_op:
        batch_op.add_column(sa.Column("tracking_token", sa.String(length=64), nullable=True))
        batch_op.add_column(sa.Column("address_text", sa.String(length=255), nullable=True))
        batch_op.add_column(sa.Column("latitude", sa.Float(), nullable=True))
        batch_op.add_column(sa.Column("longitude", sa.Float(), nullable=True))
        batch_op.add_column(sa.Column("detected_language", sa.String(length=24), nullable=False, server_default="en"))
        batch_op.add_column(sa.Column("kanban_stage", sa.String(length=40), nullable=False, server_default="Newly Assigned"))
        batch_op.add_column(sa.Column("priority", sa.String(length=16), nullable=False, server_default="Medium"))
        batch_op.add_column(sa.Column("priority_reason", sa.Text(), nullable=True))
        batch_op.add_column(sa.Column("citizen_user_id", sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column("assigned_officer_id", sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column("parent_complaint_id", sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column("triage_deadline", sa.DateTime(timezone=True), nullable=True))
        batch_op.add_column(sa.Column("is_public", sa.Boolean(), nullable=False, server_default=sa.true()))
        batch_op.add_column(sa.Column("support_count", sa.Integer(), nullable=False, server_default="1"))
        batch_op.add_column(sa.Column("is_demo", sa.Boolean(), nullable=False, server_default=sa.false()))
        batch_op.add_column(sa.Column("review_lock_user_id", sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column("review_lock_expires_at", sa.DateTime(timezone=True), nullable=True))

    with op.batch_alter_table("routing_decisions") as batch_op:
        batch_op.add_column(sa.Column("override_category", sa.String(length=64), nullable=True))

    # Backfill tracking tokens and kanban_stage on preserved v1 rows
    conn = op.get_bind()
    rows = conn.execute(sa.text("SELECT id, status FROM complaints")).fetchall()
    for row_id, st in rows:
        token = secrets.token_urlsafe(12)
        stage = "Resolved" if st == "Resolved" else ("In Progress" if st == "In Progress" else "Newly Assigned")
        conn.execute(
            sa.text("UPDATE complaints SET tracking_token = :tok, kanban_stage = :stg WHERE id = :rid"),
            {"tok": token, "stg": stage, "rid": row_id},
        )

    op.create_index("ix_complaints_tracking_token", "complaints", ["tracking_token"], unique=True)

    op.create_table(
        "complaint_attachments",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("complaint_pk", sa.Integer(), nullable=False),
        sa.Column("file_name", sa.String(length=255), nullable=False),
        sa.Column("stored_name", sa.String(length=255), nullable=False),
        sa.Column("content_type", sa.String(length=64), nullable=False),
        sa.Column("file_size", sa.Integer(), nullable=False),
        sa.Column("attachment_kind", sa.String(length=32), nullable=False, server_default="evidence"),
        sa.Column("description", sa.String(length=255), nullable=True),
        sa.Column("uploaded_by_user_id", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["complaint_pk"], ["complaints.id"]),
        sa.ForeignKeyConstraint(["uploaded_by_user_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("stored_name"),
    )

    op.create_table(
        "complaint_relationships",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("source_complaint_pk", sa.Integer(), nullable=False),
        sa.Column("target_complaint_pk", sa.Integer(), nullable=False),
        sa.Column("relationship_type", sa.String(length=32), nullable=False),
        sa.Column("similarity_score", sa.Float(), nullable=True),
        sa.Column("matching_reasons_json", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("status", sa.String(length=24), nullable=False, server_default="PENDING"),
        sa.Column("reviewed_by", sa.String(length=80), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["source_complaint_pk"], ["complaints.id"]),
        sa.ForeignKeyConstraint(["target_complaint_pk"], ["complaints.id"]),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_table(
        "complaint_supports",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("complaint_pk", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=True),
        sa.Column("voter_key", sa.String(length=128), nullable=False),
        sa.Column("support_type", sa.String(length=24), nullable=False, server_default="AFFECTED"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["complaint_pk"], ["complaints.id"]),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("complaint_pk", "voter_key", name="uq_support_complaint_voter"),
    )

    op.create_table(
        "complaint_notes",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("complaint_pk", sa.Integer(), nullable=False),
        sa.Column("author_user_id", sa.Integer(), nullable=True),
        sa.Column("author_name", sa.String(length=120), nullable=False),
        sa.Column("author_role", sa.String(length=32), nullable=False),
        sa.Column("visibility", sa.String(length=24), nullable=False, server_default="INTERNAL"),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["complaint_pk"], ["complaints.id"]),
        sa.ForeignKeyConstraint(["author_user_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_table(
        "resolution_evidences",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("complaint_pk", sa.Integer(), nullable=False),
        sa.Column("submitted_by_user_id", sa.Integer(), nullable=True),
        sa.Column("submitted_by_name", sa.String(length=120), nullable=False),
        sa.Column("action_taken", sa.Text(), nullable=False),
        sa.Column("resolution_summary", sa.Text(), nullable=False),
        sa.Column("before_attachment_id", sa.Integer(), nullable=True),
        sa.Column("after_attachment_id", sa.Integer(), nullable=True),
        sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["after_attachment_id"], ["complaint_attachments.id"]),
        sa.ForeignKeyConstraint(["before_attachment_id"], ["complaint_attachments.id"]),
        sa.ForeignKeyConstraint(["complaint_pk"], ["complaints.id"]),
        sa.ForeignKeyConstraint(["submitted_by_user_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_table(
        "citizen_feedbacks",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("complaint_pk", sa.Integer(), nullable=False),
        sa.Column("rating", sa.Integer(), nullable=True),
        sa.Column("comment", sa.Text(), nullable=True),
        sa.Column("confirmed_resolved", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("reopen_requested", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("reopen_reason", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["complaint_pk"], ["complaints.id"]),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_table(
        "notifications",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=True),
        sa.Column("target_role", sa.String(length=32), nullable=True),
        sa.Column("complaint_id", sa.String(length=32), nullable=True),
        sa.Column("title", sa.String(length=160), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("event_type", sa.String(length=48), nullable=False),
        sa.Column("is_read", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_table(
        "training_feedbacks",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("complaint_pk", sa.Integer(), nullable=False),
        sa.Column("complaint_text", sa.Text(), nullable=False),
        sa.Column("original_prediction", sa.String(length=80), nullable=True),
        sa.Column("corrected_label", sa.String(length=80), nullable=False),
        sa.Column("review_status", sa.String(length=24), nullable=False, server_default="PENDING"),
        sa.Column("reviewed_by", sa.String(length=80), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["complaint_pk"], ["complaints.id"]),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_table(
        "model_versions",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("version_tag", sa.String(length=64), nullable=False),
        sa.Column("model_name", sa.String(length=120), nullable=False),
        sa.Column("artifact_path", sa.String(length=255), nullable=False),
        sa.Column("accuracy", sa.Float(), nullable=False),
        sa.Column("macro_f1", sa.Float(), nullable=False),
        sa.Column("threshold", sa.Float(), nullable=False),
        sa.Column("is_deployed", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("trained_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("version_tag"),
    )


def downgrade() -> None:
    op.drop_table("model_versions")
    op.drop_table("training_feedbacks")
    op.drop_table("notifications")
    op.drop_table("citizen_feedbacks")
    op.drop_table("resolution_evidences")
    op.drop_table("complaint_notes")
    op.drop_table("complaint_supports")
    op.drop_table("complaint_relationships")
    op.drop_table("complaint_attachments")
    op.drop_index("ix_complaints_tracking_token", table_name="complaints")
    op.drop_table("user_sessions")
    op.drop_table("users")
