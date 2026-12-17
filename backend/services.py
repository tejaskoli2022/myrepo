"""Core business logic for routing, human review, status transitions, and idempotent SLA escalation."""

from __future__ import annotations

import json
import secrets
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from backend.models import (
    AuditLog,
    Complaint,
    Department,
    Escalation,
    RoutingDecision,
    SLAConfig,
    StatusHistory,
    TrainingFeedback,
)
from backend.services_v2.notification_service import create_notification
from backend.services_v2.sla_v2_service import (
    calculate_priority_deadline,
    compute_sla_status_summary,
    run_multi_level_sla_check,
)
from ml.classifier import GrievanceClassifierService, ModelUnavailableError
from ml.preprocess import detect_language, redact_pii, validate_complaint_text
from ml.severity import assess_priority

VALID_STATUSES = ["Received", "Routed", "In Progress", "Resolved"]
VALID_KANBAN_STAGES = [
    "Newly Assigned",
    "In Progress",
    "Awaiting Information",
    "Resolution Submitted",
    "Resolved",
]

ALLOWED_TRANSITIONS: dict[str, set[str]] = {
    "Received": {"Routed", "In Progress", "Resolved"},
    "Routed": {"In Progress", "Resolved", "Routed"},
    "In Progress": {"Resolved", "Routed", "In Progress"},
    "Resolved": {"In Progress"},
}

STATUS_MEANINGS: dict[str, str] = {
    "Received": "Complaint logged and validated; awaiting automated routing or intake review.",
    "Routed": "Assigned to the responsible municipal department with an active SLA clock.",
    "In Progress": "Department field or office staff are actively working on the grievance.",
    "Resolved": "Department has marked the grievance response complete.",
}


def ensure_utc(dt: Optional[datetime]) -> Optional[datetime]:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _next_complaint_ref(db: Session) -> str:
    max_id = db.scalar(select(func.max(Complaint.id))) or 0
    year = datetime.now(timezone.utc).year
    return f"GRV-{year}-{max_id + 1:04d}"


def log_audit(
    db: Session,
    event_type: str,
    actor_role: str,
    actor_name: str,
    target_id: Optional[str] = None,
    details: Optional[dict[str, Any]] = None,
) -> AuditLog:
    entry = AuditLog(
        event_type=event_type,
        actor_role=actor_role,
        actor_name=actor_name,
        target_id=target_id,
        details_json=json.dumps(details or {}),
    )
    db.add(entry)
    return entry


def get_active_sla(db: Session, department_id: int) -> Optional[SLAConfig]:
    return db.scalar(
        select(SLAConfig)
        .where(SLAConfig.department_id == department_id, SLAConfig.is_active.is_(True))
        .order_by(SLAConfig.version.desc())
    )


def serialize_complaint(complaint: Complaint) -> dict[str, Any]:
    dept_name = complaint.assigned_department.name if complaint.assigned_department else None
    decisions = []
    for d in complaint.routing_decisions:
        decisions.append(
            {
                "id": d.id,
                "model_version": d.model_version,
                "predicted_department": d.predicted_department,
                "assigned_department": d.assigned_department,
                "confidence_score": d.confidence_score,
                "class_scores": json.loads(d.class_scores_json or "{}"),
                "top_terms": json.loads(d.top_terms_json or "[]"),
                "threshold_used": d.threshold_used,
                "decision": d.decision,
                "actor_role": d.actor_role,
                "actor_name": d.actor_name,
                "reason": d.reason,
                "override_category": d.override_category,
                "created_at": ensure_utc(d.created_at),
            }
        )

    history = [
        {
            "id": h.id,
            "old_status": h.old_status,
            "new_status": h.new_status,
            "actor_role": h.actor_role,
            "actor_name": h.actor_name,
            "note": h.note,
            "created_at": ensure_utc(h.created_at),
        }
        for h in complaint.status_history
    ]

    escalations = [
        {
            "id": e.id,
            "complaint_id": complaint.complaint_id,
            "department_name": e.department_name,
            "sla_config_version": e.sla_config_version,
            "sla_deadline": ensure_utc(e.sla_deadline),
            "detected_at": ensure_utc(e.detected_at),
            "escalation_level": e.escalation_level,
            "status": e.status,
            "note": e.note,
        }
        for e in complaint.escalations
    ]

    attachments = [
        {
            "id": a.id,
            "file_name": a.file_name,
            "stored_name": a.stored_name,
            "url": f"/api/attachments/{a.stored_name}",
            "content_type": a.content_type,
            "file_size": a.file_size,
            "attachment_kind": a.attachment_kind,
            "description": a.description,
            "created_at": ensure_utc(a.created_at),
        }
        for a in (complaint.attachments or [])
    ]

    sla_summary = compute_sla_status_summary(complaint)

    return {
        "complaint_id": complaint.complaint_id,
        "tracking_token": complaint.tracking_token,
        "complaint_text": complaint.complaint_text,
        "pii_redacted_fields": json.loads(complaint.pii_redacted_fields or "[]"),
        "area_or_ward": complaint.area_or_ward,
        "address_text": complaint.address_text,
        "latitude": complaint.latitude,
        "longitude": complaint.longitude,
        "source_channel": complaint.source_channel,
        "detected_language": complaint.detected_language,
        "status": complaint.status,
        "kanban_stage": complaint.kanban_stage,
        "route_status": complaint.route_status,
        "priority": complaint.priority,
        "priority_reason": complaint.priority_reason,
        "assigned_department": dept_name,
        "assigned_officer": complaint.assigned_officer.full_name if complaint.assigned_officer else None,
        "assigned_officer_id": complaint.assigned_officer_id,
        "parent_complaint_id": complaint.parent_complaint_id,
        "sla_config_version": complaint.sla_config_version,
        "triage_deadline": ensure_utc(complaint.triage_deadline),
        "sla_deadline": ensure_utc(complaint.sla_deadline),
        "sla_summary": sla_summary,
        "support_count": complaint.support_count,
        "is_escalated": len(escalations) > 0,
        "is_demo": complaint.is_demo,
        "created_at": ensure_utc(complaint.created_at),
        "updated_at": ensure_utc(complaint.updated_at),
        "resolved_at": ensure_utc(complaint.resolved_at),
        "latest_routing": decisions[-1] if decisions else None,
        "routing_decisions": decisions,
        "status_history": history,
        "escalations": escalations,
        "attachments": attachments,
    }


def serialize_citizen_tracking(complaint: Complaint) -> dict[str, Any]:
    """Citizen-safe tracking projection: excludes internal reviewer rationales and internal notes."""
    dept_name = complaint.assigned_department.name if complaint.assigned_department else None
    sla_summary = compute_sla_status_summary(complaint)

    # Include only citizen-visible notes and public resolution evidence
    citizen_notes = [
        {
            "id": n.id,
            "author_name": n.author_name,
            "author_role": n.author_role,
            "content": n.content,
            "created_at": ensure_utc(n.created_at),
        }
        for n in (complaint.notes or [])
        if n.visibility == "CITIZEN_VISIBLE"
    ]

    attachments = [
        {
            "id": a.id,
            "file_name": a.file_name,
            "url": f"/api/attachments/{a.stored_name}",
            "attachment_kind": a.attachment_kind,
            "description": a.description,
            "created_at": ensure_utc(a.created_at),
        }
        for a in (complaint.attachments or [])
    ]

    resolutions = [
        {
            "id": r.id,
            "submitted_by_name": r.submitted_by_name,
            "action_taken": r.action_taken,
            "resolution_summary": r.resolution_summary,
            "before_attachment_id": r.before_attachment_id,
            "after_attachment_id": r.after_attachment_id,
            "submitted_at": ensure_utc(r.submitted_at),
        }
        for r in (complaint.resolution_evidences or [])
    ]

    feedbacks = [
        {
            "id": f.id,
            "rating": f.rating,
            "comment": f.comment,
            "confirmed_resolved": f.confirmed_resolved,
            "reopen_requested": f.reopen_requested,
            "reopen_reason": f.reopen_reason,
            "created_at": ensure_utc(f.created_at),
        }
        for f in (complaint.feedbacks or [])
    ]

    timeline = [
        {
            "status": h.new_status,
            "timestamp": ensure_utc(h.created_at),
            "summary": (
                f"Status moved to {h.new_status}"
                if h.old_status
                else "Complaint received and reference ID issued"
            ),
        }
        for h in complaint.status_history
    ]

    return {
        "complaint_id": complaint.complaint_id,
        "tracking_token": complaint.tracking_token,
        "complaint_text": complaint.complaint_text,
        "area_or_ward": complaint.area_or_ward,
        "address_text": complaint.address_text,
        "detected_language": complaint.detected_language,
        "status": complaint.status,
        "kanban_stage": complaint.kanban_stage,
        "route_status": complaint.route_status,
        "priority": complaint.priority,
        "assigned_department": dept_name,
        "assigned_officer": complaint.assigned_officer.full_name if complaint.assigned_officer else None,
        "triage_deadline": ensure_utc(complaint.triage_deadline),
        "sla_deadline": ensure_utc(complaint.sla_deadline),
        "sla_summary": sla_summary,
        "is_escalated": len(complaint.escalations) > 0,
        "support_count": complaint.support_count,
        "created_at": ensure_utc(complaint.created_at),
        "updated_at": ensure_utc(complaint.updated_at),
        "resolved_at": ensure_utc(complaint.resolved_at),
        "status_meanings": STATUS_MEANINGS,
        "status_timeline": timeline,
        "public_updates": citizen_notes,
        "attachments": attachments,
        "resolution_evidences": resolutions,
        "feedbacks": feedbacks,
    }


def load_complaint_or_404(db: Session, complaint_id: str) -> Complaint:
    complaint = db.scalar(
        select(Complaint)
        .options(
            joinedload(Complaint.assigned_department),
            joinedload(Complaint.assigned_officer),
            joinedload(Complaint.routing_decisions),
            joinedload(Complaint.status_history),
            joinedload(Complaint.escalations),
            joinedload(Complaint.attachments),
            joinedload(Complaint.notes),
            joinedload(Complaint.resolution_evidences),
            joinedload(Complaint.feedbacks),
        )
        .where(Complaint.complaint_id == complaint_id)
    )
    if not complaint:
        raise HTTPException(status_code=404, detail=f"Complaint '{complaint_id}' not found.")
    return complaint


def submit_complaint(
    db: Session,
    classifier: GrievanceClassifierService,
    complaint_text: str,
    area_or_ward: Optional[str],
    source_channel: str,
    actor_role: str = "citizen",
    actor_name: str = "citizen-portal",
    created_at_override: Optional[datetime] = None,
    address_text: Optional[str] = None,
    latitude: Optional[float] = None,
    longitude: Optional[float] = None,
    citizen_user_id: Optional[int] = None,
    is_public: bool = True,
) -> Complaint:
    valid, err = validate_complaint_text(complaint_text)
    if not valid:
        raise HTTPException(status_code=422, detail=err)

    redacted_text, redactions = redact_pii(complaint_text.strip())
    lang = detect_language(redacted_text)
    sev = assess_priority(redacted_text)
    now = ensure_utc(created_at_override) or datetime.now(timezone.utc)
    ref_id = _next_complaint_ref(db)
    triage_deadline = now + timedelta(hours=6)

    complaint = Complaint(
        complaint_id=ref_id,
        complaint_uuid=str(uuid.uuid4()),
        tracking_token=secrets.token_urlsafe(12),
        complaint_text=redacted_text,
        pii_redacted_fields=json.dumps(redactions),
        area_or_ward=area_or_ward.strip() if area_or_ward else None,
        address_text=address_text.strip() if address_text else None,
        latitude=latitude,
        longitude=longitude,
        source_channel=source_channel or "Web Portal",
        detected_language=lang,
        status="Received",
        kanban_stage="Newly Assigned",
        route_status="Manual Review",
        priority=sev.priority,
        priority_reason="; ".join(sev.reasons),
        citizen_user_id=citizen_user_id,
        triage_deadline=triage_deadline,
        is_public=is_public,
        created_at=now,
        updated_at=now,
    )
    db.add(complaint)
    db.flush()

    db.add(
        StatusHistory(
            complaint_pk=complaint.id,
            old_status=None,
            new_status="Received",
            actor_role=actor_role,
            actor_name=actor_name,
            note="Complaint submitted and validated.",
            created_at=now,
        )
    )

    try:
        pred = classifier.predict(redacted_text)
        if pred.route_decision == "AUTO_ROUTED":
            dept = db.scalar(
                select(Department).where(
                    Department.name == pred.predicted_department, Department.active.is_(True)
                )
            )
            if dept is None:
                raise ModelUnavailableError(f"Predicted department '{pred.predicted_department}' not active.")

            sla = get_active_sla(db, dept.id)
            complaint.assigned_department_id = dept.id
            complaint.route_status = "Auto-Routed"
            complaint.status = "Routed"
            complaint.kanban_stage = "Newly Assigned"
            if sla:
                complaint.sla_config_version = sla.version
                complaint.sla_deadline = calculate_priority_deadline(now, sla, sev.priority)

            db.add(
                RoutingDecision(
                    complaint_pk=complaint.id,
                    model_version=pred.model_version,
                    predicted_department=pred.predicted_department,
                    assigned_department=dept.name,
                    confidence_score=pred.confidence_score,
                    class_scores_json=json.dumps(pred.class_scores),
                    top_terms_json=json.dumps(pred.top_terms),
                    threshold_used=pred.threshold_used,
                    decision="AUTO_ROUTED",
                    actor_role="model",
                    actor_name=pred.model_name,
                    reason=f"Confidence {pred.confidence_score:.1%} >= threshold {pred.threshold_used:.1%}.",
                    created_at=now,
                )
            )
            db.add(
                StatusHistory(
                    complaint_pk=complaint.id,
                    old_status="Received",
                    new_status="Routed",
                    actor_role="model",
                    actor_name=pred.model_name,
                    note=f"Auto-routed to {dept.name} (confidence {pred.confidence_score:.1%}).",
                    created_at=now + timedelta(seconds=1),
                )
            )
            create_notification(
                db,
                title=f"Complaint Routed: {ref_id}",
                message=f"Assigned to {dept.name} ({sev.priority} priority).",
                event_type="DEPARTMENT_ASSIGNED",
                complaint_id=ref_id,
                user_id=citizen_user_id,
                target_role="department_officer",
            )
        else:
            complaint.route_status = "Manual Review"
            db.add(
                RoutingDecision(
                    complaint_pk=complaint.id,
                    model_version=pred.model_version,
                    predicted_department=pred.predicted_department,
                    assigned_department=None,
                    confidence_score=pred.confidence_score,
                    class_scores_json=json.dumps(pred.class_scores),
                    top_terms_json=json.dumps(pred.top_terms),
                    threshold_used=pred.threshold_used,
                    decision="MANUAL_REVIEW",
                    actor_role="model",
                    actor_name=pred.model_name,
                    reason=f"Confidence {pred.confidence_score:.1%} < threshold {pred.threshold_used:.1%}; deferred to human review.",
                    created_at=now,
                )
            )
            create_notification(
                db,
                title=f"Manual Review Needed: {ref_id}",
                message=f"Low-confidence prediction ({pred.confidence_score:.0%}); triage SLA active.",
                event_type="PENDING_REVIEW",
                complaint_id=ref_id,
                target_role="operator",
            )
    except ModelUnavailableError as exc:
        complaint.route_status = "Manual Review"
        db.add(
            RoutingDecision(
                complaint_pk=complaint.id,
                model_version=classifier.model_version,
                predicted_department=None,
                assigned_department=None,
                confidence_score=None,
                class_scores_json="{}",
                top_terms_json="[]",
                threshold_used=classifier.default_threshold,
                decision="FALLBACK_UNAVAILABLE",
                actor_role="system",
                actor_name="fallback-guard",
                reason=str(exc),
                created_at=now,
            )
        )
        log_audit(
            db,
            event_type="MODEL_FALLBACK",
            actor_role="system",
            actor_name="classifier-guard",
            target_id=complaint.complaint_id,
            details={"reason": str(exc)},
        )
        create_notification(
            db,
            title=f"Classifier Fallback: {ref_id}",
            message="Classifier unavailable; complaint safely stored in Manual Review.",
            event_type="MODEL_UNAVAILABLE",
            complaint_id=ref_id,
            target_role="admin",
        )

    db.commit()
    db.expire_all()
    return load_complaint_or_404(db, complaint.complaint_id)


def review_complaint(
    db: Session,
    complaint_id: str,
    department_name: str,
    action: str,
    reason: str,
    actor_role: str,
    actor_name: str,
    override_category: Optional[str] = None,
) -> Complaint:
    complaint = load_complaint_or_404(db, complaint_id)
    dept = db.scalar(
        select(Department).where(Department.name == department_name, Department.active.is_(True))
    )
    if not dept:
        raise HTTPException(status_code=404, detail=f"Department '{department_name}' not found.")

    normalized_action = action.upper().strip()
    if normalized_action not in {"CONFIRM", "OVERRIDE"}:
        raise HTTPException(status_code=422, detail="Review action must be CONFIRM or OVERRIDE.")

    latest_ml = next(
        (d for d in reversed(complaint.routing_decisions) if d.predicted_department is not None),
        None,
    )
    is_override = normalized_action == "OVERRIDE" or (
        latest_ml is not None and latest_ml.predicted_department != dept.name
    )
    if is_override and not reason.strip():
        raise HTTPException(
            status_code=422,
            detail="A concise reason is required when overriding the model suggestion.",
        )

    now = datetime.now(timezone.utc)
    sla = get_active_sla(db, dept.id)

    complaint.assigned_department_id = dept.id
    complaint.route_status = "Human-Reviewed"
    complaint.review_lock_user_id = None
    complaint.review_lock_expires_at = None
    if sla:
        complaint.sla_config_version = sla.version
        # Preserve overall complaint age: measure from original created_at rather than resetting clock!
        base_start = ensure_utc(complaint.created_at) or now
        complaint.sla_deadline = calculate_priority_deadline(base_start, sla, complaint.priority)
    complaint.updated_at = now

    decision_label = "HUMAN_OVERRIDDEN" if is_override else "HUMAN_CONFIRMED"
    db.add(
        RoutingDecision(
            complaint_pk=complaint.id,
            model_version=latest_ml.model_version if latest_ml else "manual",
            predicted_department=latest_ml.predicted_department if latest_ml else None,
            assigned_department=dept.name,
            confidence_score=latest_ml.confidence_score if latest_ml else None,
            class_scores_json=latest_ml.class_scores_json if latest_ml else "{}",
            top_terms_json=latest_ml.top_terms_json if latest_ml else "[]",
            threshold_used=latest_ml.threshold_used if latest_ml else None,
            decision=decision_label,
            actor_role=actor_role,
            actor_name=actor_name,
            override_category=override_category,
            reason=reason.strip() or f"Confirmed assignment to {dept.name}.",
            created_at=now,
        )
    )

    if is_override:
        db.add(
            TrainingFeedback(
                complaint_pk=complaint.id,
                complaint_text=complaint.complaint_text,
                original_prediction=latest_ml.predicted_department if latest_ml else None,
                corrected_label=dept.name,
                review_status="PENDING",
                reviewed_by=actor_name,
                created_at=now,
            )
        )

    if complaint.status == "Received":
        complaint.status = "Routed"
        complaint.kanban_stage = "Newly Assigned"
        db.add(
            StatusHistory(
                complaint_pk=complaint.id,
                old_status="Received",
                new_status="Routed",
                actor_role=actor_role,
                actor_name=actor_name,
                note=f"Manual review assigned to {dept.name}. {reason.strip()}".strip(),
                created_at=now,
            )
        )
    else:
        db.add(
            StatusHistory(
                complaint_pk=complaint.id,
                old_status=complaint.status,
                new_status=complaint.status,
                actor_role=actor_role,
                actor_name=actor_name,
                note=f"Route updated to {dept.name}. {reason.strip()}".strip(),
                created_at=now,
            )
        )

    log_audit(
        db,
        event_type=decision_label,
        actor_role=actor_role,
        actor_name=actor_name,
        target_id=complaint.complaint_id,
        details={
            "previous_prediction": latest_ml.predicted_department if latest_ml else None,
            "assigned_department": dept.name,
            "override_category": override_category,
            "reason": reason.strip(),
        },
    )
    create_notification(
        db,
        title=f"Assigned to {dept.name}: {complaint.complaint_id}",
        message=f"Triage completed ({decision_label.replace('_', ' ').title()}).",
        event_type="DEPARTMENT_ASSIGNED",
        complaint_id=complaint.complaint_id,
        user_id=complaint.citizen_user_id,
        target_role="department_officer",
    )

    db.commit()
    db.expire_all()
    return load_complaint_or_404(db, complaint.complaint_id)


def update_complaint_status(
    db: Session,
    complaint_id: str,
    new_status: str,
    note: str,
    reassign_department: Optional[str],
    actor_role: str,
    actor_name: str,
    kanban_stage: Optional[str] = None,
) -> Complaint:
    complaint = load_complaint_or_404(db, complaint_id)
    if new_status not in VALID_STATUSES:
        raise HTTPException(status_code=422, detail=f"Invalid status '{new_status}'. Valid: {VALID_STATUSES}")

    old_status = complaint.status
    if new_status not in ALLOWED_TRANSITIONS.get(old_status, set()):
        raise HTTPException(
            status_code=422,
            detail=f"Transition from '{old_status}' to '{new_status}' is not allowed.",
        )

    now = datetime.now(timezone.utc)
    note_parts: list[str] = []
    if note.strip():
        note_parts.append(note.strip())

    if reassign_department:
        dept = db.scalar(
            select(Department).where(
                Department.name == reassign_department, Department.active.is_(True)
            )
        )
        if not dept:
            raise HTTPException(status_code=404, detail=f"Department '{reassign_department}' not found.")
        old_dept = complaint.assigned_department.name if complaint.assigned_department else "Unassigned"
        sla = get_active_sla(db, dept.id)
        complaint.assigned_department_id = dept.id
        complaint.route_status = "Human-Reviewed"
        if sla:
            complaint.sla_config_version = sla.version
            # Preserve overall complaint age from created_at (Section 11)
            base_start = ensure_utc(complaint.created_at) or now
            complaint.sla_deadline = calculate_priority_deadline(base_start, sla, complaint.priority)
        latest_ml = next((d for d in reversed(complaint.routing_decisions) if d.predicted_department), None)
        db.add(
            RoutingDecision(
                complaint_pk=complaint.id,
                model_version=latest_ml.model_version if latest_ml else "manual",
                predicted_department=latest_ml.predicted_department if latest_ml else None,
                assigned_department=dept.name,
                confidence_score=latest_ml.confidence_score if latest_ml else None,
                class_scores_json="{}",
                top_terms_json="[]",
                threshold_used=latest_ml.threshold_used if latest_ml else None,
                decision="HUMAN_OVERRIDDEN",
                actor_role=actor_role,
                actor_name=actor_name,
                override_category="Wrong jurisdiction",
                reason=f"Reassigned from {old_dept} to {dept.name}. {note.strip()}".strip(),
                created_at=now,
            )
        )
        note_parts.append(f"Reassigned from {old_dept} to {dept.name}.")

    complaint.status = new_status
    if kanban_stage and kanban_stage in VALID_KANBAN_STAGES:
        complaint.kanban_stage = kanban_stage
    else:
        complaint.kanban_stage = (
            "Resolved" if new_status == "Resolved"
            else "In Progress" if new_status == "In Progress"
            else "Newly Assigned"
        )
    complaint.updated_at = now
    if new_status == "Resolved":
        complaint.resolved_at = now
    elif old_status == "Resolved" and new_status != "Resolved":
        complaint.resolved_at = None

    db.add(
        StatusHistory(
            complaint_pk=complaint.id,
            old_status=old_status,
            new_status=new_status,
            actor_role=actor_role,
            actor_name=actor_name,
            note=" ".join(note_parts) if note_parts else f"Status updated to {new_status}.",
            created_at=now,
        )
    )

    log_audit(
        db,
        event_type="STATUS_UPDATED",
        actor_role=actor_role,
        actor_name=actor_name,
        target_id=complaint.complaint_id,
        details={
            "old_status": old_status,
            "new_status": new_status,
            "kanban_stage": complaint.kanban_stage,
            "reassign_department": reassign_department,
        },
    )
    create_notification(
        db,
        title=f"Status Update: {complaint.complaint_id}",
        message=f"Moved from {old_status} to {new_status}.",
        event_type="STATUS_UPDATED",
        complaint_id=complaint.complaint_id,
        user_id=complaint.citizen_user_id,
    )

    db.commit()
    db.expire_all()
    return load_complaint_or_404(db, complaint.complaint_id)


def run_sla_overdue_check(
    db: Session,
    now: Optional[datetime] = None,
    actor_role: str = "scheduler",
    actor_name: str = "apscheduler",
) -> dict[str, Any]:
    return run_multi_level_sla_check(db=db, now=now, actor_role=actor_role, actor_name=actor_name)
