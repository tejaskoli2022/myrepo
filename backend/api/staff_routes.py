"""Staff workspace routes: Kanban transitions, notes, officer assignment, duplicates, multi-issue split, SSE notifications."""

from __future__ import annotations

import asyncio
import json
from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from backend.database import get_db
from backend.models import (
    Complaint,
    ComplaintNote,
    ComplaintRelationship,
    Department,
    Notification,
    ResolutionEvidence,
    StatusHistory,
    User,
)
from backend.security.auth import get_optional_user
from backend.security.rbac import require_roles
from backend.services import (
    VALID_KANBAN_STAGES,
    ensure_utc,
    get_active_sla,
    load_complaint_or_404,
    log_audit,
    serialize_complaint,
    submit_complaint,
    update_complaint_status,
)
from backend.services_v2.notification_service import create_notification, format_sse, notification_hub
from backend.services_v2.sla_v2_service import calculate_priority_deadline
from ml.multi_issue import detect_multi_issues

router = APIRouter(tags=["Staff Operations & Notifications"])

KANBAN_TO_STATUS = {
    "Newly Assigned": "Routed",
    "In Progress": "In Progress",
    "Awaiting Information": "In Progress",
    "Resolution Submitted": "In Progress",
    "Resolved": "Resolved",
}


class NoteCreateRequest(BaseModel):
    content: str = Field(..., min_length=2, max_length=1500)
    visibility: str = Field(default="INTERNAL")


class KanbanMoveRequest(BaseModel):
    kanban_stage: str
    reason: str = Field(default="", max_length=500)


class AssignOfficerRequest(BaseModel):
    officer_id: int


class PriorityOverrideRequest(BaseModel):
    priority: str
    reason: str = Field(..., min_length=3, max_length=500)


class BulkAssignRequest(BaseModel):
    complaint_ids: list[str]
    department_name: Optional[str] = None
    officer_id: Optional[int] = None


class ResolveEvidenceRequest(BaseModel):
    action_taken: str = Field(..., min_length=4, max_length=1500)
    resolution_summary: str = Field(..., min_length=4, max_length=1500)
    before_attachment_id: Optional[int] = None
    after_attachment_id: Optional[int] = None


class DuplicateDecisionRequest(BaseModel):
    decision: str  # CONFIRMED_DUPLICATE, REJECTED_DUPLICATE, RELATED


def _get_classifier():
    from backend.main import classifier_service
    return classifier_service


@router.get("/api/staff/officers")
def list_department_officers(
    department: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
    _auth=Depends(require_roles({"operator", "department_officer", "department_manager", "admin"})),
):
    stmt = (
        select(User)
        .options(joinedload(User.department))
        .where(User.role.in_(["department_officer", "department_manager"]), User.is_active.is_(True))
    )
    users = db.scalars(stmt).all()
    out = []
    for u in users:
        dept_name = u.department.name if u.department else None
        if department and dept_name and dept_name != department:
            continue
        out.append({"id": u.id, "full_name": u.full_name, "email": u.email, "role": u.role, "department": dept_name})
    return out


@router.get("/api/complaints/{complaint_id}/notes")
def list_complaint_notes(
    complaint_id: str,
    db: Session = Depends(get_db),
    _auth=Depends(require_roles({"operator", "department_officer", "department_manager", "admin"})),
):
    comp = load_complaint_or_404(db, complaint_id.strip().upper())
    return [
        {
            "id": n.id,
            "author_name": n.author_name,
            "author_role": n.author_role,
            "visibility": n.visibility,
            "content": n.content,
            "created_at": ensure_utc(n.created_at),
        }
        for n in comp.notes
    ]


@router.post("/api/complaints/{complaint_id}/notes", status_code=201)
def add_complaint_note(
    complaint_id: str,
    payload: NoteCreateRequest,
    db: Session = Depends(get_db),
    auth=Depends(require_roles({"operator", "department_officer", "department_manager", "admin"})),
):
    role, actor, user = auth
    comp = load_complaint_or_404(db, complaint_id.strip().upper())
    vis = payload.visibility.upper()
    if vis not in {"INTERNAL", "CITIZEN_VISIBLE"}:
        raise HTTPException(status_code=422, detail="Visibility must be INTERNAL or CITIZEN_VISIBLE.")

    note = ComplaintNote(
        complaint_pk=comp.id,
        author_user_id=user.id if user else None,
        author_name=user.full_name if user else actor,
        author_role=role,
        visibility=vis,
        content=payload.content.strip(),
    )
    db.add(note)
    if vis == "CITIZEN_VISIBLE":
        create_notification(
            db,
            title=f"Officer Update: {comp.complaint_id}",
            message=payload.content.strip()[:140],
            event_type="OFFICER_UPDATE",
            complaint_id=comp.complaint_id,
            user_id=comp.citizen_user_id,
        )
    db.commit()
    db.refresh(note)
    return {
        "id": note.id,
        "author_name": note.author_name,
        "author_role": note.author_role,
        "visibility": note.visibility,
        "content": note.content,
        "created_at": ensure_utc(note.created_at),
    }


@router.post("/api/complaints/{complaint_id}/kanban")
def move_kanban_stage(
    complaint_id: str,
    payload: KanbanMoveRequest,
    db: Session = Depends(get_db),
    auth=Depends(require_roles({"operator", "department_officer", "department_manager", "admin"})),
):
    role, actor, _user = auth
    stage = payload.kanban_stage.strip()
    if stage not in VALID_KANBAN_STAGES:
        raise HTTPException(status_code=422, detail=f"Invalid Kanban stage '{stage}'.")

    comp = load_complaint_or_404(db, complaint_id.strip().upper())
    if comp.assigned_department_id is None:
        raise HTTPException(status_code=422, detail="Assign a department via Manual Review before moving Kanban stages.")

    target_status = KANBAN_TO_STATUS[stage]
    if stage == "Resolved" and not payload.reason.strip():
        raise HTTPException(status_code=422, detail="A concise resolution note is required to move a case to Resolved.")

    updated = update_complaint_status(
        db=db,
        complaint_id=comp.complaint_id,
        new_status=target_status,
        note=payload.reason.strip() or f"Moved Kanban stage to {stage}.",
        reassign_department=None,
        actor_role=role,
        actor_name=actor,
        kanban_stage=stage,
    )
    return serialize_complaint(updated)


@router.post("/api/complaints/{complaint_id}/assign-officer")
def assign_officer(
    complaint_id: str,
    payload: AssignOfficerRequest,
    db: Session = Depends(get_db),
    auth=Depends(require_roles({"operator", "department_officer", "department_manager", "admin"})),
):
    role, actor, _user = auth
    comp = load_complaint_or_404(db, complaint_id.strip().upper())
    officer = db.scalar(select(User).where(User.id == payload.officer_id, User.is_active.is_(True)))
    if not officer:
        raise HTTPException(status_code=404, detail="Officer not found.")

    comp.assigned_officer_id = officer.id
    db.add(
        StatusHistory(
            complaint_pk=comp.id,
            old_status=comp.status,
            new_status=comp.status,
            actor_role=role,
            actor_name=actor,
            note=f"Assigned field officer: {officer.full_name}.",
        )
    )
    create_notification(
        db,
        title=f"New Case Assigned: {comp.complaint_id}",
        message=f"Assigned to {officer.full_name}.",
        event_type="NEW_ASSIGNMENT",
        complaint_id=comp.complaint_id,
        user_id=officer.id,
    )
    db.commit()
    db.expire_all()
    return serialize_complaint(load_complaint_or_404(db, comp.complaint_id))


@router.post("/api/complaints/{complaint_id}/priority")
def override_priority(
    complaint_id: str,
    payload: PriorityOverrideRequest,
    db: Session = Depends(get_db),
    auth=Depends(require_roles({"operator", "department_officer", "department_manager", "admin"})),
):
    role, actor, _user = auth
    if payload.priority not in {"Critical", "High", "Medium", "Low"}:
        raise HTTPException(status_code=422, detail="Priority must be Critical, High, Medium, or Low.")

    comp = load_complaint_or_404(db, complaint_id.strip().upper())
    old_p = comp.priority
    comp.priority = payload.priority
    comp.priority_reason = f"Human override ({old_p} -> {payload.priority}): {payload.reason.strip()}"
    if comp.assigned_department_id:
        sla = get_active_sla(db, comp.assigned_department_id)
        if sla:
            base_start = ensure_utc(comp.created_at) or datetime.now(timezone.utc)
            comp.sla_deadline = calculate_priority_deadline(base_start, sla, payload.priority)

    log_audit(
        db,
        event_type="PRIORITY_OVERRIDDEN",
        actor_role=role,
        actor_name=actor,
        target_id=comp.complaint_id,
        details={"old_priority": old_p, "new_priority": payload.priority, "reason": payload.reason.strip()},
    )
    db.commit()
    db.expire_all()
    return serialize_complaint(load_complaint_or_404(db, comp.complaint_id))


@router.post("/api/complaints/bulk-assign")
def bulk_assign_complaints(
    payload: BulkAssignRequest,
    db: Session = Depends(get_db),
    auth=Depends(require_roles({"department_manager", "admin", "operator"})),
):
    role, actor, _user = auth
    if not payload.complaint_ids:
        raise HTTPException(status_code=422, detail="Select at least one complaint.")

    dept = None
    if payload.department_name:
        dept = db.scalar(select(Department).where(Department.name == payload.department_name))
        if not dept:
            raise HTTPException(status_code=404, detail=f"Department '{payload.department_name}' not found.")

    officer = None
    if payload.officer_id:
        officer = db.scalar(select(User).where(User.id == payload.officer_id))
        if not officer:
            raise HTTPException(status_code=404, detail="Officer not found.")

    updated_count = 0
    for cid in payload.complaint_ids:
        comp = db.scalar(select(Complaint).where(Complaint.complaint_id == cid))
        if not comp:
            continue
        if dept:
            comp.assigned_department_id = dept.id
            if comp.status == "Received":
                comp.status = "Routed"
            comp.route_status = "Human-Reviewed"
        if officer:
            comp.assigned_officer_id = officer.id
        updated_count += 1

    log_audit(
        db,
        event_type="BULK_ASSIGNMENT",
        actor_role=role,
        actor_name=actor,
        details={"count": updated_count, "department": payload.department_name, "officer_id": payload.officer_id},
    )
    db.commit()
    return {"updated_count": updated_count}


@router.post("/api/complaints/{complaint_id}/resolve-evidence", status_code=201)
def submit_resolution_evidence(
    complaint_id: str,
    payload: ResolveEvidenceRequest,
    db: Session = Depends(get_db),
    auth=Depends(require_roles({"department_officer", "department_manager", "admin"})),
):
    role, actor, user = auth
    comp = load_complaint_or_404(db, complaint_id.strip().upper())

    ev = ResolutionEvidence(
        complaint_pk=comp.id,
        submitted_by_user_id=user.id if user else None,
        submitted_by_name=user.full_name if user else actor,
        action_taken=payload.action_taken.strip(),
        resolution_summary=payload.resolution_summary.strip(),
        before_attachment_id=payload.before_attachment_id,
        after_attachment_id=payload.after_attachment_id,
    )
    db.add(ev)
    db.flush()

    updated = update_complaint_status(
        db=db,
        complaint_id=comp.complaint_id,
        new_status="Resolved",
        note=payload.resolution_summary.strip(),
        reassign_department=None,
        actor_role=role,
        actor_name=actor,
        kanban_stage="Resolved",
    )
    return serialize_complaint(updated)


@router.post("/api/complaints/{complaint_id}/split-multi-issue", status_code=201)
def split_multi_issue_complaint(
    complaint_id: str,
    db: Session = Depends(get_db),
    auth=Depends(require_roles({"operator", "department_manager", "admin"})),
):
    role, actor, _user = auth
    parent = load_complaint_or_404(db, complaint_id.strip().upper())
    classifier = _get_classifier()
    candidates = detect_multi_issues(parent.complaint_text, classifier, min_clause_confidence=0.45)

    if len(candidates) < 2:
        raise HTTPException(
            status_code=422,
            detail="Fewer than two distinct departmental issues detected with sufficient confidence.",
        )

    children_ids: list[str] = []
    for cand in candidates:
        child = submit_complaint(
            db=db,
            classifier=classifier,
            complaint_text=cand.clause_text,
            area_or_ward=parent.area_or_ward,
            source_channel=parent.source_channel,
            actor_role=role,
            actor_name=actor,
            address_text=parent.address_text,
            latitude=parent.latitude,
            longitude=parent.longitude,
            citizen_user_id=parent.citizen_user_id,
            is_public=False,
        )
        child.parent_complaint_id = parent.id
        db.add(
            ComplaintRelationship(
                source_complaint_pk=parent.id,
                target_complaint_pk=child.id,
                relationship_type="CHILD_ISSUE",
                similarity_score=cand.confidence,
                matching_reasons_json=json.dumps([f"Split clause routed to {cand.department}"]),
                status="CONFIRMED",
                reviewed_by=actor,
            )
        )
        children_ids.append(child.complaint_id)

    db.commit()
    return {"parent_complaint_id": parent.complaint_id, "child_complaint_ids": children_ids}


@router.post("/api/complaints/{complaint_id}/review-lock")
def acquire_review_lock(
    complaint_id: str,
    db: Session = Depends(get_db),
    auth=Depends(require_roles({"operator", "admin"})),
):
    """Prevent two reviewers from concurrently editing the same manual-review case."""
    _role, _actor, user = auth
    comp = load_complaint_or_404(db, complaint_id.strip().upper())
    now = datetime.now(timezone.utc)
    lock_uid = user.id if user else 0
    exp = ensure_utc(comp.review_lock_expires_at)
    if comp.review_lock_user_id and comp.review_lock_user_id != lock_uid and exp and exp > now:
        raise HTTPException(
            status_code=409,
            detail="This complaint is currently locked by another reviewer. Try again shortly.",
        )
    comp.review_lock_user_id = lock_uid
    comp.review_lock_expires_at = now + timedelta(minutes=5)
    db.commit()
    return {"locked": True, "expires_at": comp.review_lock_expires_at}


@router.get("/api/duplicates")
def list_duplicate_relationships(
    db: Session = Depends(get_db),
    _auth=Depends(require_roles({"operator", "department_officer", "department_manager", "admin"})),
):
    rels = db.scalars(
        select(ComplaintRelationship).order_by(ComplaintRelationship.created_at.desc()).limit(100)
    ).all()
    out = []
    for r in rels:
        src = db.scalar(select(Complaint).where(Complaint.id == r.source_complaint_pk))
        tgt = db.scalar(select(Complaint).where(Complaint.id == r.target_complaint_pk))
        if not src or not tgt:
            continue
        out.append(
            {
                "id": r.id,
                "relationship_type": r.relationship_type,
                "status": r.status,
                "similarity_score": r.similarity_score,
                "matching_reasons": json.loads(r.matching_reasons_json or "[]"),
                "reviewed_by": r.reviewed_by,
                "source": {"complaint_id": src.complaint_id, "text": src.complaint_text, "status": src.status},
                "target": {"complaint_id": tgt.complaint_id, "text": tgt.complaint_text, "status": tgt.status},
                "created_at": ensure_utc(r.created_at),
            }
        )
    return out


@router.post("/api/duplicates/{rel_id}/decide")
def decide_duplicate_relationship(
    rel_id: int,
    payload: DuplicateDecisionRequest,
    db: Session = Depends(get_db),
    auth=Depends(require_roles({"operator", "department_manager", "admin"})),
):
    role, actor, _user = auth
    rel = db.scalar(select(ComplaintRelationship).where(ComplaintRelationship.id == rel_id))
    if not rel:
        raise HTTPException(status_code=404, detail="Relationship record not found.")

    dec = payload.decision.upper()
    if dec not in {"CONFIRMED_DUPLICATE", "REJECTED_DUPLICATE", "RELATED"}:
        raise HTTPException(status_code=422, detail="Decision must be CONFIRMED_DUPLICATE, REJECTED_DUPLICATE, or RELATED.")

    rel.relationship_type = dec
    rel.status = "REJECTED" if dec == "REJECTED_DUPLICATE" else "CONFIRMED"
    rel.reviewed_by = actor
    log_audit(
        db,
        event_type="DUPLICATE_DECISION",
        actor_role=role,
        actor_name=actor,
        target_id=str(rel_id),
        details={"decision": dec},
    )
    db.commit()
    return {"id": rel.id, "relationship_type": rel.relationship_type, "status": rel.status}


# --- Real-Time Notifications & SSE Stream ---

@router.get("/api/notifications")
def list_notifications(
    db: Session = Depends(get_db),
    user: Optional[User] = Depends(get_optional_user),
):
    stmt = select(Notification).order_by(Notification.created_at.desc()).limit(40)
    rows = db.scalars(stmt).all()
    filtered = []
    for n in rows:
        if user is None:
            if n.user_id is None and n.target_role in {None, "citizen"}:
                filtered.append(n)
        elif user.role == "admin":
            filtered.append(n)
        elif n.user_id == user.id or n.target_role == user.role or (n.user_id is None and n.target_role is None):
            filtered.append(n)

    unread = sum(1 for n in filtered if not n.is_read)
    return {
        "unread_count": unread,
        "items": [
            {
                "id": n.id,
                "complaint_id": n.complaint_id,
                "title": n.title,
                "message": n.message,
                "event_type": n.event_type,
                "is_read": n.is_read,
                "created_at": ensure_utc(n.created_at),
            }
            for n in filtered
        ],
    }


@router.post("/api/notifications/{notif_id}/read")
def mark_notification_read(notif_id: int, db: Session = Depends(get_db)):
    n = db.scalar(select(Notification).where(Notification.id == notif_id))
    if n:
        n.is_read = True
        db.commit()
    return {"ok": True}


@router.post("/api/notifications/read-all")
def mark_all_notifications_read(db: Session = Depends(get_db)):
    for n in db.scalars(select(Notification).where(Notification.is_read.is_(False))).all():
        n.is_read = True
    db.commit()
    return {"ok": True}


@router.get("/api/notifications/stream")
async def stream_notifications(user: Optional[User] = Depends(get_optional_user)):
    queue = notification_hub.subscribe()

    async def event_generator():
        try:
            yield format_sse({"status": "connected", "role": user.role if user else "guest"}, event="heartbeat")
            while True:
                try:
                    msg = await asyncio.wait_for(queue.get(), timeout=20.0)
                    # Authorize SSE message delivery
                    if user is None and msg.get("target_role") not in {None, "citizen"}:
                        continue
                    if user and user.role != "admin":
                        if msg.get("user_id") not in {None, user.id} and msg.get("target_role") not in {None, user.role}:
                            continue
                    yield format_sse(msg, event="notification")
                except asyncio.TimeoutError:
                    yield format_sse({"ping": True}, event="heartbeat")
        finally:
            notification_hub.unsubscribe(queue)

    return StreamingResponse(event_generator(), media_type="text/event-stream")
