"""Citizen-facing, public statistics, community issues, attachments, PDF receipts, and feedback routes."""

from __future__ import annotations

import statistics
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Request, Response, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from backend.core.config import UPLOADS_DIR
from backend.database import get_db
from backend.models import (
    CitizenFeedback,
    Complaint,
    ComplaintAttachment,
    ComplaintSupport,
    StatusHistory,
    User,
)
from backend.security.auth import get_optional_user, get_required_user
from backend.services import ensure_utc, load_complaint_or_404, log_audit, serialize_complaint
from backend.services_v2.attachment_service import validate_and_store_image
from backend.services_v2.notification_service import create_notification
from backend.services_v2.pdf_service import generate_complaint_pdf, generate_qr_png_bytes
from ml.duplicates import find_similar_complaints
from ml.multi_issue import detect_multi_issues
from ml.preprocess import detect_language, redact_pii
from ml.severity import assess_priority

router = APIRouter(tags=["Citizen & Public"])


class PreviewRequest(BaseModel):
    complaint_text: str = Field(..., min_length=3, max_length=2000)


class DuplicateCheckRequest(BaseModel):
    complaint_text: str = Field(..., min_length=5, max_length=2000)
    area_or_ward: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    department_hint: Optional[str] = None


class FeedbackSubmitRequest(BaseModel):
    rating: Optional[int] = Field(default=None, ge=1, le=5)
    comment: Optional[str] = Field(default=None, max_length=1000)
    confirmed_resolved: bool = True
    reopen_requested: bool = False
    reopen_reason: Optional[str] = Field(default=None, max_length=500)


class SupportRequest(BaseModel):
    support_type: str = Field(default="AFFECTED")


def _get_classifier():
    from backend.main import classifier_service
    return classifier_service


@router.get("/api/public/stats")
def get_public_service_stats(db: Session = Depends(get_db)):
    """Calculate live public service statistics directly from database records."""
    rows = db.scalars(select(Complaint)).all()
    total = len(rows)
    resolved = [c for c in rows if c.status == "Resolved"]
    resolved_count = len(resolved)
    active_count = total - resolved_count
    resolution_rate = round((resolved_count / total) * 100.0, 1) if total else 0.0

    durations_hours: list[float] = []
    for c in resolved:
        c_at = ensure_utc(c.created_at)
        r_at = ensure_utc(c.resolved_at)
        if c_at and r_at and r_at >= c_at:
            durations_hours.append((r_at - c_at).total_seconds() / 3600.0)

    median_hours = round(statistics.median(durations_hours), 1) if durations_hours else None
    return {
        "complaints_received": total,
        "complaints_resolved": resolved_count,
        "resolution_rate_pct": resolution_rate,
        "median_resolution_hours": median_hours,
        "active_cases": active_count,
    }


@router.get("/api/public/community")
def list_community_issues(
    ward: Optional[str] = Query(default=None),
    department: Optional[str] = Query(default=None),
    status: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    limit: int = Query(default=60, ge=1, le=200),
    db: Session = Depends(get_db),
):
    """Privacy-safe public community issues feed (sanitized text + approximate coords only)."""
    stmt = (
        select(Complaint)
        .options(joinedload(Complaint.assigned_department))
        .where(Complaint.is_public.is_(True), Complaint.parent_complaint_id.is_(None))
        .order_by(Complaint.support_count.desc(), Complaint.created_at.desc())
    )
    items = db.scalars(stmt).unique().all()

    results = []
    for c in items:
        dept_name = c.assigned_department.name if c.assigned_department else "Pending Review"
        if ward and c.area_or_ward != ward:
            continue
        if department and dept_name != department:
            continue
        if status and c.status != status:
            continue
        if search and search.lower() not in c.complaint_text.lower() and search.lower() not in c.complaint_id.lower():
            continue

        # Approximate coordinates to ~200m precision for public privacy
        approx_lat = round(c.latitude, 3) if c.latitude is not None else None
        approx_lon = round(c.longitude, 3) if c.longitude is not None else None

        results.append(
            {
                "complaint_id": c.complaint_id,
                "summary": c.complaint_text[:220] + ("..." if len(c.complaint_text) > 220 else ""),
                "area_or_ward": c.area_or_ward or "Mumbai",
                "department": dept_name,
                "status": c.status,
                "priority": c.priority,
                "support_count": c.support_count,
                "approx_lat": approx_lat,
                "approx_lon": approx_lon,
                "created_at": ensure_utc(c.created_at),
            }
        )
        if len(results) >= limit:
            break
    return results


@router.post("/api/public/community/{complaint_id}/support")
def support_community_issue(
    complaint_id: str,
    payload: SupportRequest,
    request: Request,
    db: Session = Depends(get_db),
    user: Optional[User] = Depends(get_optional_user),
):
    comp = load_complaint_or_404(db, complaint_id.strip().upper())
    voter_key = f"user:{user.id}" if user else f"ip:{request.client.host if request.client else 'anon'}"

    existing = db.scalar(
        select(ComplaintSupport).where(
            ComplaintSupport.complaint_pk == comp.id,
            ComplaintSupport.voter_key == voter_key,
        )
    )
    if existing:
        return {"complaint_id": comp.complaint_id, "support_count": comp.support_count, "already_supported": True}

    db.add(
        ComplaintSupport(
            complaint_pk=comp.id,
            user_id=user.id if user else None,
            voter_key=voter_key,
            support_type=payload.support_type if payload.support_type in {"FOLLOW", "AFFECTED"} else "AFFECTED",
        )
    )
    comp.support_count += 1
    db.commit()
    return {"complaint_id": comp.complaint_id, "support_count": comp.support_count, "already_supported": False}


@router.post("/api/complaints/preview")
def preview_complaint_intelligence(payload: PreviewRequest):
    """Live debounced Step-1 assistant: completeness hints, PII detection, ML routing & severity."""
    text = payload.complaint_text.strip()
    redacted, pii_fields = redact_pii(text)
    lang = detect_language(text)
    sev = assess_priority(redacted)

    # Helpful citizen completeness checks
    suggestions: list[str] = []
    lower = text.lower()
    if len(text.split()) < 6:
        suggestions.append("Add a few more details so the department understands the issue.")
    if not any(w in lower for w in ["near", "road", "lane", "ward", "school", "market", "gate", "chowk", "station", "sector", "colony", "nagar", "street", "जवळ", "पास"]):
        suggestions.append("Please mention where the issue is located (landmark or street).")
    if not any(w in lower for w in ["day", "days", "week", "yesterday", "today", "since", "morning", "night", "kal", "तीन", "दोन"]):
        suggestions.append("Can you describe how long the issue has existed?")

    classifier = _get_classifier()
    ml_preview = None
    multi_issues: list[dict] = []
    if len(text) >= 10:
        try:
            pred = classifier.predict(redacted)
            sub_issues = detect_multi_issues(redacted, classifier)
            multi_issues = [
                {"department": s.department, "confidence": s.confidence, "clause": s.clause_text}
                for s in sub_issues
            ]
            ml_preview = {
                "available": True,
                "suggested_department": pred.predicted_department,
                "confidence": pred.confidence_score,
                "threshold": pred.threshold_used,
                "automatic_routing": pred.route_decision == "AUTO_ROUTED",
                "relevant_terms": [t["term"] for t in pred.top_terms[:4]],
                "class_scores": pred.class_scores,
                "guidance_message": (
                    f"Suggested department: {pred.predicted_department}"
                    if pred.route_decision == "AUTO_ROUTED"
                    else "Your report will be reviewed by an officer to identify the appropriate department."
                ),
            }
        except Exception:
            ml_preview = {
                "available": False,
                "guidance_message": "Automated routing is temporarily offline; an officer will assign your report manually.",
            }

    return {
        "detected_language": lang,
        "pii_detected": pii_fields,
        "redacted_preview": redacted,
        "completeness_suggestions": suggestions,
        "priority": sev.priority,
        "priority_reasons": sev.reasons,
        "emergency_guidance": sev.emergency_guidance,
        "ml_preview": ml_preview,
        "multi_issue_candidates": multi_issues,
    }


@router.post("/api/complaints/check-duplicates")
def check_duplicate_complaints(payload: DuplicateCheckRequest, db: Session = Depends(get_db)):
    """Step-3 semantic + geospatial similarity check against recent public grievances."""
    recent = db.scalars(
        select(Complaint)
        .options(joinedload(Complaint.assigned_department))
        .where(Complaint.is_public.is_(True))
        .order_by(Complaint.created_at.desc())
        .limit(200)
    ).unique().all()

    cand_dicts = [
        {
            "id": c.id,
            "complaint_id": c.complaint_id,
            "complaint_text": c.complaint_text,
            "department": c.assigned_department.name if c.assigned_department else None,
            "area_or_ward": c.area_or_ward,
            "latitude": c.latitude,
            "longitude": c.longitude,
            "status": c.status,
            "created_at": ensure_utc(c.created_at) or datetime.now(timezone.utc),
            "support_count": c.support_count,
        }
        for c in recent
    ]

    matches = find_similar_complaints(
        query_text=payload.complaint_text,
        candidates=cand_dicts,
        query_lat=payload.latitude,
        query_lon=payload.longitude,
        query_ward=payload.area_or_ward,
        query_department=payload.department_hint,
    )
    return [
        {
            "complaint_id": m.complaint_id,
            "summary": m.summary,
            "department": m.department,
            "area_or_ward": m.area_or_ward,
            "status": m.status,
            "created_at": m.created_at,
            "support_count": m.support_count,
            "similarity_score": m.similarity_score,
            "distance_meters": m.distance_meters,
            "matching_reasons": m.matching_reasons,
        }
        for m in matches
    ]


@router.get("/api/citizen/my-complaints")
def get_my_complaints(
    user: User = Depends(get_required_user),
    db: Session = Depends(get_db),
):
    """Object-level authorized list of complaints submitted by the authenticated citizen."""
    items = db.scalars(
        select(Complaint)
        .options(
            joinedload(Complaint.assigned_department),
            joinedload(Complaint.assigned_officer),
            joinedload(Complaint.routing_decisions),
            joinedload(Complaint.status_history),
            joinedload(Complaint.escalations),
            joinedload(Complaint.attachments),
        )
        .where(Complaint.citizen_user_id == user.id)
        .order_by(Complaint.created_at.desc())
    ).unique().all()
    return [serialize_complaint(c) for c in items]


@router.post("/api/complaints/{complaint_id}/attachments", status_code=201)
async def upload_complaint_attachment(
    complaint_id: str,
    file: UploadFile = File(...),
    attachment_kind: str = Form(default="evidence"),
    description: Optional[str] = Form(default=None),
    db: Session = Depends(get_db),
    user: Optional[User] = Depends(get_optional_user),
):
    comp = load_complaint_or_404(db, complaint_id.strip().upper())
    if attachment_kind not in {"evidence", "before_photo", "after_photo", "resolution_doc"}:
        attachment_kind = "evidence"

    orig_name, stored_name, mime, size = await validate_and_store_image(file)
    att = ComplaintAttachment(
        complaint_pk=comp.id,
        file_name=orig_name,
        stored_name=stored_name,
        content_type=mime,
        file_size=size,
        attachment_kind=attachment_kind,
        description=description.strip() if description else None,
        uploaded_by_user_id=user.id if user else None,
    )
    db.add(att)
    db.commit()
    db.refresh(att)
    return {
        "id": att.id,
        "file_name": att.file_name,
        "stored_name": att.stored_name,
        "url": f"/api/attachments/{att.stored_name}",
        "content_type": att.content_type,
        "file_size": att.file_size,
        "attachment_kind": att.attachment_kind,
        "description": att.description,
    }


@router.get("/api/attachments/{stored_name}")
def get_attachment_file(stored_name: str):
    if "/" in stored_name or "\\" in stored_name or ".." in stored_name:
        raise HTTPException(status_code=400, detail="Invalid filename.")
    target = UPLOADS_DIR / stored_name
    if not target.is_file():
        raise HTTPException(status_code=404, detail="Attachment not found.")
    return FileResponse(target)


@router.get("/api/complaints/{complaint_id}/qr")
def get_tracking_qr(complaint_id: str, request: Request, db: Session = Depends(get_db)):
    comp = load_complaint_or_404(db, complaint_id.strip().upper())
    base_url = str(request.base_url).rstrip("/")
    track_url = f"{base_url}/track?id={comp.complaint_id}&token={comp.tracking_token or ''}"
    png_bytes = generate_qr_png_bytes(track_url)
    return Response(content=png_bytes, media_type="image/png")


@router.get("/api/complaints/{complaint_id}/receipt.pdf")
def download_complaint_pdf(complaint_id: str, request: Request, db: Session = Depends(get_db)):
    comp = load_complaint_or_404(db, complaint_id.strip().upper())
    data = serialize_complaint(comp)
    base_url = str(request.base_url).rstrip("/")
    track_url = f"{base_url}/track?id={comp.complaint_id}&token={comp.tracking_token or ''}"
    pdf_bytes = generate_complaint_pdf(data, track_url)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{comp.complaint_id}_receipt.pdf"'},
    )


@router.post("/api/complaints/{complaint_id}/feedback", status_code=201)
def submit_citizen_feedback(
    complaint_id: str,
    payload: FeedbackSubmitRequest,
    db: Session = Depends(get_db),
    user: Optional[User] = Depends(get_optional_user),
):
    comp = load_complaint_or_404(db, complaint_id.strip().upper())
    if payload.reopen_requested and not (payload.reopen_reason and payload.reopen_reason.strip()):
        raise HTTPException(status_code=422, detail="Please provide a reason when requesting reopening.")

    fb = CitizenFeedback(
        complaint_pk=comp.id,
        rating=payload.rating,
        comment=payload.comment.strip() if payload.comment else None,
        confirmed_resolved=payload.confirmed_resolved and not payload.reopen_requested,
        reopen_requested=payload.reopen_requested,
        reopen_reason=payload.reopen_reason.strip() if payload.reopen_reason else None,
    )
    db.add(fb)

    if payload.reopen_requested and comp.status == "Resolved":
        comp.status = "In Progress"
        comp.kanban_stage = "In Progress"
        comp.resolved_at = None
        db.add(
            StatusHistory(
                complaint_pk=comp.id,
                old_status="Resolved",
                new_status="In Progress",
                actor_role=user.role if user else "citizen",
                actor_name=user.email if user else "citizen-portal",
                note=f"Reopened by citizen: {payload.reopen_reason}",
            )
        )
        log_audit(
            db,
            event_type="COMPLAINT_REOPENED",
            actor_role=user.role if user else "citizen",
            actor_name=user.email if user else "citizen-portal",
            target_id=comp.complaint_id,
            details={"reason": payload.reopen_reason},
        )
        create_notification(
            db,
            title=f"Reopened: {comp.complaint_id}",
            message=f"Citizen requested reopening: {payload.reopen_reason}",
            event_type="COMPLAINT_REOPENED",
            complaint_id=comp.complaint_id,
            target_role="department_officer",
        )

    db.commit()
    return {"status": "recorded", "complaint_status": comp.status, "reopened": payload.reopen_requested}
