"""SQLAlchemy ORM models for CivicFlow (v1 baseline + v2 CivicFlow entities)."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.database import Base


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class Department(Base):
    __tablename__ = "departments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(80), unique=True, nullable=False, index=True)
    description: Mapped[str] = mapped_column(String(255), nullable=False)
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    sla_configs: Mapped[list["SLAConfig"]] = relationship(
        back_populates="department", cascade="all, delete-orphan"
    )
    complaints: Mapped[list["Complaint"]] = relationship(back_populates="assigned_department")
    users: Mapped[list["User"]] = relationship(back_populates="department")


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    email: Mapped[str] = mapped_column(String(160), unique=True, nullable=False, index=True)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(32), default="citizen", nullable=False, index=True)
    department_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("departments.id"), nullable=True, index=True
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_demo_account: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    failed_login_attempts: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    locked_until: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    department: Mapped[Optional["Department"]] = relationship(back_populates="users")
    sessions: Mapped[list["UserSession"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )


class UserSession(Base):
    __tablename__ = "user_sessions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    session_token_hash: Mapped[str] = mapped_column(
        String(128), unique=True, nullable=False, index=True
    )
    csrf_token: Mapped[str] = mapped_column(String(128), nullable=False)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
    revoked: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    user: Mapped["User"] = relationship(back_populates="sessions")


class SLAConfig(Base):
    __tablename__ = "sla_configs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    department_id: Mapped[int] = mapped_column(
        ForeignKey("departments.id"), nullable=False, index=True
    )
    acknowledgment_hours: Mapped[int] = mapped_column(Integer, default=4, nullable=False)
    resolution_hours: Mapped[int] = mapped_column(Integer, nullable=False)
    triage_hours: Mapped[int] = mapped_column(Integer, default=6, nullable=False)
    working_hours_only: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    priority_multipliers_json: Mapped[str] = mapped_column(
        Text,
        default='{"Critical":0.25,"High":0.5,"Medium":1.0,"Low":1.5}',
        nullable=False,
    )
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    updated_by: Mapped[str] = mapped_column(String(80), default="system", nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    department: Mapped["Department"] = relationship(back_populates="sla_configs")


class Complaint(Base):
    __tablename__ = "complaints"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    complaint_id: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)
    complaint_uuid: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    tracking_token: Mapped[Optional[str]] = mapped_column(
        String(64), unique=True, nullable=True, index=True
    )
    complaint_text: Mapped[str] = mapped_column(Text, nullable=False)
    pii_redacted_fields: Mapped[str] = mapped_column(String(128), default="[]", nullable=False)
    area_or_ward: Mapped[Optional[str]] = mapped_column(String(64), nullable=True, index=True)
    address_text: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    latitude: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    longitude: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    source_channel: Mapped[str] = mapped_column(String(40), default="Web Portal", nullable=False)
    detected_language: Mapped[str] = mapped_column(String(24), default="en", nullable=False)

    # State machine: Received -> Routed -> In Progress -> Resolved
    status: Mapped[str] = mapped_column(String(32), default="Received", nullable=False, index=True)
    # Kanban stage: Newly Assigned, In Progress, Awaiting Information, Resolution Submitted, Resolved
    kanban_stage: Mapped[str] = mapped_column(
        String(40), default="Newly Assigned", nullable=False, index=True
    )
    # Route state: Auto-Routed, Manual Review, Human-Reviewed
    route_status: Mapped[str] = mapped_column(
        String(32), default="Manual Review", nullable=False, index=True
    )
    priority: Mapped[str] = mapped_column(String(16), default="Medium", nullable=False, index=True)
    priority_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    assigned_department_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("departments.id"), nullable=True, index=True
    )
    citizen_user_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id"), nullable=True, index=True
    )
    assigned_officer_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id"), nullable=True, index=True
    )
    parent_complaint_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("complaints.id"), nullable=True, index=True
    )

    sla_config_version: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    triage_deadline: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    sla_deadline: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    is_public: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    support_count: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    review_lock_user_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    review_lock_expires_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False, index=True
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )
    resolved_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    assigned_department: Mapped[Optional["Department"]] = relationship(back_populates="complaints")
    citizen_user: Mapped[Optional["User"]] = relationship(foreign_keys=[citizen_user_id])
    assigned_officer: Mapped[Optional["User"]] = relationship(foreign_keys=[assigned_officer_id])
    routing_decisions: Mapped[list["RoutingDecision"]] = relationship(
        back_populates="complaint",
        cascade="all, delete-orphan",
        order_by="RoutingDecision.created_at",
    )
    status_history: Mapped[list["StatusHistory"]] = relationship(
        back_populates="complaint",
        cascade="all, delete-orphan",
        order_by="StatusHistory.created_at",
    )
    escalations: Mapped[list["Escalation"]] = relationship(
        back_populates="complaint",
        cascade="all, delete-orphan",
        order_by="Escalation.detected_at",
    )
    attachments: Mapped[list["ComplaintAttachment"]] = relationship(
        back_populates="complaint",
        cascade="all, delete-orphan",
        order_by="ComplaintAttachment.created_at",
    )
    notes: Mapped[list["ComplaintNote"]] = relationship(
        back_populates="complaint",
        cascade="all, delete-orphan",
        order_by="ComplaintNote.created_at",
    )
    resolution_evidences: Mapped[list["ResolutionEvidence"]] = relationship(
        back_populates="complaint",
        cascade="all, delete-orphan",
        order_by="ResolutionEvidence.submitted_at",
    )
    feedbacks: Mapped[list["CitizenFeedback"]] = relationship(
        back_populates="complaint",
        cascade="all, delete-orphan",
        order_by="CitizenFeedback.created_at",
    )


class RoutingDecision(Base):
    __tablename__ = "routing_decisions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    complaint_pk: Mapped[int] = mapped_column(
        ForeignKey("complaints.id"), nullable=False, index=True
    )
    model_version: Mapped[str] = mapped_column(String(64), nullable=False)
    predicted_department: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    assigned_department: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    confidence_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    class_scores_json: Mapped[str] = mapped_column(Text, default="{}", nullable=False)
    top_terms_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    threshold_used: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    decision: Mapped[str] = mapped_column(String(32), nullable=False)
    actor_role: Mapped[str] = mapped_column(String(32), nullable=False)
    actor_name: Mapped[str] = mapped_column(String(80), nullable=False)
    reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    override_category: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    complaint: Mapped["Complaint"] = relationship(back_populates="routing_decisions")


class StatusHistory(Base):
    __tablename__ = "status_history"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    complaint_pk: Mapped[int] = mapped_column(
        ForeignKey("complaints.id"), nullable=False, index=True
    )
    old_status: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    new_status: Mapped[str] = mapped_column(String(32), nullable=False)
    actor_role: Mapped[str] = mapped_column(String(32), nullable=False)
    actor_name: Mapped[str] = mapped_column(String(80), nullable=False)
    note: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    complaint: Mapped["Complaint"] = relationship(back_populates="status_history")


class Escalation(Base):
    __tablename__ = "escalations"
    __table_args__ = (
        UniqueConstraint(
            "complaint_pk",
            "sla_config_version",
            "escalation_level",
            name="uq_escalation_complaint_sla_level",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    complaint_pk: Mapped[int] = mapped_column(
        ForeignKey("complaints.id"), nullable=False, index=True
    )
    department_name: Mapped[str] = mapped_column(String(80), nullable=False)
    sla_config_version: Mapped[int] = mapped_column(Integer, nullable=False)
    sla_deadline: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    detected_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
    escalation_level: Mapped[str] = mapped_column(
        String(32), default="L1 Assigned Officer", nullable=False
    )
    status: Mapped[str] = mapped_column(String(24), default="OPEN", nullable=False)
    note: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    complaint: Mapped["Complaint"] = relationship(back_populates="escalations")


class ComplaintAttachment(Base):
    __tablename__ = "complaint_attachments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    complaint_pk: Mapped[int] = mapped_column(
        ForeignKey("complaints.id"), nullable=False, index=True
    )
    file_name: Mapped[str] = mapped_column(String(255), nullable=False)
    stored_name: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    content_type: Mapped[str] = mapped_column(String(64), nullable=False)
    file_size: Mapped[int] = mapped_column(Integer, nullable=False)
    attachment_kind: Mapped[str] = mapped_column(String(32), default="evidence", nullable=False)
    description: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    uploaded_by_user_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    complaint: Mapped["Complaint"] = relationship(back_populates="attachments")


class ComplaintRelationship(Base):
    __tablename__ = "complaint_relationships"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    source_complaint_pk: Mapped[int] = mapped_column(
        ForeignKey("complaints.id"), nullable=False, index=True
    )
    target_complaint_pk: Mapped[int] = mapped_column(
        ForeignKey("complaints.id"), nullable=False, index=True
    )
    relationship_type: Mapped[str] = mapped_column(
        String(32), nullable=False
    )  # DUPLICATE_CANDIDATE, CONFIRMED_DUPLICATE, REJECTED_DUPLICATE, CHILD_ISSUE, RELATED
    similarity_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    matching_reasons_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="PENDING", nullable=False)
    reviewed_by: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )


class ComplaintSupport(Base):
    __tablename__ = "complaint_supports"
    __table_args__ = (
        UniqueConstraint("complaint_pk", "voter_key", name="uq_support_complaint_voter"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    complaint_pk: Mapped[int] = mapped_column(
        ForeignKey("complaints.id"), nullable=False, index=True
    )
    user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id"), nullable=True)
    voter_key: Mapped[str] = mapped_column(String(128), nullable=False)
    support_type: Mapped[str] = mapped_column(String(24), default="AFFECTED", nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )


class ComplaintNote(Base):
    __tablename__ = "complaint_notes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    complaint_pk: Mapped[int] = mapped_column(
        ForeignKey("complaints.id"), nullable=False, index=True
    )
    author_user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id"), nullable=True)
    author_name: Mapped[str] = mapped_column(String(120), nullable=False)
    author_role: Mapped[str] = mapped_column(String(32), nullable=False)
    visibility: Mapped[str] = mapped_column(
        String(24), default="INTERNAL", nullable=False
    )  # INTERNAL or CITIZEN_VISIBLE
    content: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    complaint: Mapped["Complaint"] = relationship(back_populates="notes")


class ResolutionEvidence(Base):
    __tablename__ = "resolution_evidences"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    complaint_pk: Mapped[int] = mapped_column(
        ForeignKey("complaints.id"), nullable=False, index=True
    )
    submitted_by_user_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id"), nullable=True
    )
    submitted_by_name: Mapped[str] = mapped_column(String(120), default="Officer", nullable=False)
    action_taken: Mapped[str] = mapped_column(Text, nullable=False)
    resolution_summary: Mapped[str] = mapped_column(Text, nullable=False)
    before_attachment_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("complaint_attachments.id"), nullable=True
    )
    after_attachment_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("complaint_attachments.id"), nullable=True
    )
    submitted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    complaint: Mapped["Complaint"] = relationship(back_populates="resolution_evidences")


class CitizenFeedback(Base):
    __tablename__ = "citizen_feedbacks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    complaint_pk: Mapped[int] = mapped_column(
        ForeignKey("complaints.id"), nullable=False, index=True
    )
    rating: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    comment: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    confirmed_resolved: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    reopen_requested: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    reopen_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    complaint: Mapped["Complaint"] = relationship(back_populates="feedbacks")


class Notification(Base):
    __tablename__ = "notifications"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id"), nullable=True, index=True
    )
    target_role: Mapped[Optional[str]] = mapped_column(String(32), nullable=True, index=True)
    complaint_id: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    event_type: Mapped[str] = mapped_column(String(48), nullable=False)
    is_read: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False, index=True
    )


class TrainingFeedback(Base):
    __tablename__ = "training_feedbacks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    complaint_pk: Mapped[int] = mapped_column(
        ForeignKey("complaints.id"), nullable=False, index=True
    )
    complaint_text: Mapped[str] = mapped_column(Text, nullable=False)
    original_prediction: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    corrected_label: Mapped[str] = mapped_column(String(80), nullable=False)
    review_status: Mapped[str] = mapped_column(
        String(24), default="PENDING", nullable=False, index=True
    )
    reviewed_by: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )


class ModelVersion(Base):
    __tablename__ = "model_versions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    version_tag: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    model_name: Mapped[str] = mapped_column(String(120), nullable=False)
    artifact_path: Mapped[str] = mapped_column(String(255), nullable=False)
    accuracy: Mapped[float] = mapped_column(Float, nullable=False)
    macro_f1: Mapped[float] = mapped_column(Float, nullable=False)
    threshold: Mapped[float] = mapped_column(Float, nullable=False)
    is_deployed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    trained_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    event_type: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    actor_role: Mapped[str] = mapped_column(String(32), nullable=False)
    actor_name: Mapped[str] = mapped_column(String(80), nullable=False)
    target_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    details_json: Mapped[str] = mapped_column(Text, default="{}", nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
