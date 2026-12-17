"""Admin v2 routes: filtered KPI dashboard, geospatial Mumbai analytics, ML feedback/retraining, and Demo Mode."""

from __future__ import annotations

import json
import statistics
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Optional

import joblib
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sklearn.calibration import CalibratedClassifierCV
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics import accuracy_score, f1_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.svm import LinearSVC
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from backend.core.config import DEMO_MODE, ROOT_DIR
from backend.database import get_db
from backend.models import (
    AuditLog,
    CitizenFeedback,
    Complaint,
    ModelVersion,
    TrainingFeedback,
    User,
)
from backend.security.rbac import require_roles
from backend.services import (
    ensure_utc,
    log_audit,
    review_complaint,
    run_sla_overdue_check,
    serialize_complaint,
    submit_complaint,
    update_complaint_status,
)
from backend.services_v2.demo_seed_v2 import (
    MUMBAI_ZONES,
    reset_demo_operational_data,
    seed_operational_demo_dataset,
)
from ml.preprocess import preprocess_text

router = APIRouter(tags=["Admin Dashboard, ML Lab & Demo Mode"])

EVAL_V2_PATH = ROOT_DIR / "ml" / "artifacts" / "evaluation_report_v2.json"


class UserPatchRequest(BaseModel):
    role: Optional[str] = None
    is_active: Optional[bool] = None


class FeedbackModerationRequest(BaseModel):
    status: str  # APPROVED or REJECTED


class PlaygroundRequest(BaseModel):
    complaint_text: str = Field(..., min_length=3, max_length=2000)
    threshold: Optional[float] = Field(default=None, ge=0.0, le=1.0)


def _get_classifier():
    from backend.main import classifier_service
    return classifier_service


def _filter_complaints(
    items: list[Complaint],
    days: Optional[int],
    department: Optional[str],
    ward: Optional[str],
    priority: Optional[str],
    status: Optional[str],
    channel: Optional[str],
    route_status: Optional[str],
) -> list[Complaint]:
    now = datetime.now(timezone.utc)
    cutoff = (now - timedelta(days=days)) if days and days > 0 else None
    out = []
    for c in items:
        created = ensure_utc(c.created_at)
        if cutoff and created and created < cutoff:
            continue
        dept_name = c.assigned_department.name if c.assigned_department else None
        if department and dept_name != department:
            continue
        if ward and c.area_or_ward != ward:
            continue
        if priority and c.priority != priority:
            continue
        if status and c.status != status:
            continue
        if channel and c.source_channel != channel:
            continue
        if route_status and c.route_status != route_status:
            continue
        out.append(c)
    return out


@router.get("/api/admin/dashboard")
def get_admin_dashboard(
    days: int = Query(default=90, ge=1, le=365),
    department: Optional[str] = Query(default=None),
    ward: Optional[str] = Query(default=None),
    priority: Optional[str] = Query(default=None),
    status: Optional[str] = Query(default=None),
    channel: Optional[str] = Query(default=None),
    route_status: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
    _auth=Depends(require_roles({"admin", "department_manager", "operator", "department_officer"})),
):
    """Compute real database KPIs, time series, ageing buckets, SLA compliance, and attention queues."""
    all_complaints = db.scalars(
        select(Complaint).options(
            joinedload(Complaint.assigned_department),
            joinedload(Complaint.escalations),
            joinedload(Complaint.feedbacks),
        )
    ).unique().all()

    now = datetime.now(timezone.utc)
    current = _filter_complaints(all_complaints, days, department, ward, priority, status, channel, route_status)

    # Previous equivalent period for real historical comparison
    prev_start = now - timedelta(days=days * 2)
    prev_end = now - timedelta(days=days)
    previous = [
        c
        for c in all_complaints
        if (dt := ensure_utc(c.created_at)) is not None and prev_start <= dt < prev_end
    ]

    total = len(current)
    resolved_list = [c for c in current if c.status == "Resolved"]
    open_list = [c for c in current if c.status != "Resolved"]
    pending_review = [c for c in current if c.route_status == "Manual Review"]
    escalated_list = [c for c in current if len(c.escalations) > 0]
    auto_routed_list = [c for c in current if c.route_status == "Auto-Routed"]

    # SLA compliance among resolved + overdue open cases
    sla_checked = 0
    sla_met = 0
    res_durations_h: list[float] = []
    for c in resolved_list:
        c_at = ensure_utc(c.created_at)
        r_at = ensure_utc(c.resolved_at)
        dl = ensure_utc(c.sla_deadline)
        if c_at and r_at and r_at >= c_at:
            res_durations_h.append((r_at - c_at).total_seconds() / 3600.0)
        if dl and r_at:
            sla_checked += 1
            if r_at <= dl:
                sla_met += 1
    for c in open_list:
        dl = ensure_utc(c.sla_deadline)
        if dl and now > dl:
            sla_checked += 1

    sla_compliance_rate = round((sla_met / sla_checked) * 100.0, 1) if sla_checked else None
    median_res_h = round(statistics.median(res_durations_h), 1) if res_durations_h else None
    avg_res_h = round(statistics.mean(res_durations_h), 1) if res_durations_h else None
    auto_route_rate = round((len(auto_routed_list) / total) * 100.0, 1) if total else 0.0

    # Daily received vs resolved series
    daily_map: dict[str, dict[str, int]] = {}
    for c in current:
        c_at = ensure_utc(c.created_at)
        if c_at:
            day_key = c_at.strftime("%Y-%m-%d")
            daily_map.setdefault(day_key, {"received": 0, "resolved": 0})
            daily_map[day_key]["received"] += 1
        r_at = ensure_utc(c.resolved_at)
        if r_at:
            r_key = r_at.strftime("%Y-%m-%d")
            daily_map.setdefault(r_key, {"received": 0, "resolved": 0})
            daily_map[r_key]["resolved"] += 1
    daily_series = [{"date": k, **daily_map[k]} for k in sorted(daily_map.keys())[-30:]]

    # Department breakdown & SLA compliance per department
    dept_stats: dict[str, dict[str, Any]] = {}
    for c in current:
        d = c.assigned_department.name if c.assigned_department else "Pending Review"
        entry = dept_stats.setdefault(d, {"department": d, "total": 0, "open": 0, "resolved": 0, "escalated": 0})
        entry["total"] += 1
        if c.status == "Resolved":
            entry["resolved"] += 1
        else:
            entry["open"] += 1
        if len(c.escalations) > 0:
            entry["escalated"] += 1

    # Priority distribution, Ward distribution, Hourly pattern, Ageing buckets
    priority_dist: dict[str, int] = {"Critical": 0, "High": 0, "Medium": 0, "Low": 0}
    ward_dist: dict[str, int] = {}
    hourly_dist: dict[int, int] = {h: 0 for h in range(24)}
    ageing = {"0-24h": 0, "1-3d": 0, "3-7d": 0, "7d+": 0}

    for c in current:
        priority_dist[c.priority] = priority_dist.get(c.priority, 0) + 1
        w = c.area_or_ward or "Unspecified"
        ward_dist[w] = ward_dist.get(w, 0) + 1
        c_at = ensure_utc(c.created_at)
        if c_at:
            hourly_dist[c_at.hour] = hourly_dist.get(c_at.hour, 0) + 1
            if c.status != "Resolved":
                age_h = (now - c_at).total_seconds() / 3600.0
                if age_h <= 24:
                    ageing["0-24h"] += 1
                elif age_h <= 72:
                    ageing["1-3d"] += 1
                elif age_h <= 168:
                    ageing["3-7d"] += 1
                else:
                    ageing["7d+"] += 1

    # Satisfaction & Reopening metrics (with sample size guard)
    all_fb = [fb for c in current for fb in (c.feedbacks or [])]
    ratings = [fb.rating for fb in all_fb if fb.rating is not None]
    reopen_cnt = sum(1 for fb in all_fb if fb.reopen_requested)
    satisfaction_avg = round(statistics.mean(ratings), 2) if len(ratings) >= 3 else None

    # Attention panel
    nearing_sla = []
    for c in open_list:
        dl = ensure_utc(c.sla_deadline)
        if dl and now < dl <= now + timedelta(hours=12):
            nearing_sla.append(
                {
                    "complaint_id": c.complaint_id,
                    "department": c.assigned_department.name if c.assigned_department else "Unassigned",
                    "priority": c.priority,
                    "hours_remaining": round((dl - now).total_seconds() / 3600.0, 1),
                }
            )

    critical_open = [
        {
            "complaint_id": c.complaint_id,
            "department": c.assigned_department.name if c.assigned_department else "Manual Review",
            "status": c.status,
            "summary": c.complaint_text[:90],
        }
        for c in open_list
        if c.priority == "Critical"
    ][:6]

    recent_audit = db.scalars(select(AuditLog).order_by(AuditLog.created_at.desc()).limit(15)).all()

    return {
        "kpis": {
            "total_complaints": total,
            "open_complaints": len(open_list),
            "resolved_complaints": len(resolved_list),
            "pending_manual_review": len(pending_review),
            "escalated_complaints": len(escalated_list),
            "sla_compliance_rate": sla_compliance_rate,
            "median_resolution_hours": median_res_h,
            "avg_resolution_hours": avg_res_h,
            "auto_routing_rate": auto_route_rate,
            "previous_period_total": len(previous) if len(previous) >= 5 else None,
            "satisfaction_avg": satisfaction_avg,
            "satisfaction_sample_size": len(ratings),
            "reopening_rate_pct": round((reopen_cnt / len(resolved_list)) * 100.0, 1) if len(resolved_list) >= 5 else None,
        },
        "daily_series": daily_series,
        "department_performance": list(dept_stats.values()),
        "priority_distribution": [{"name": k, "value": v} for k, v in priority_dist.items()],
        "routing_breakdown": [
            {"name": "Auto-Routed", "value": len(auto_routed_list)},
            {"name": "Manual Review", "value": len(pending_review)},
            {"name": "Human-Reviewed", "value": sum(1 for c in current if c.route_status == "Human-Reviewed")},
        ],
        "ageing_buckets": [{"bucket": k, "count": v} for k, v in ageing.items()],
        "ward_distribution": [{"ward": k, "count": v} for k, v in sorted(ward_dist.items())],
        "hourly_pattern": [{"hour": f"{h:02d}:00", "count": hourly_dist[h]} for h in range(24)],
        "attention_panel": {
            "critical_open": critical_open,
            "nearing_sla": nearing_sla[:6],
            "oldest_manual_reviews": [
                {
                    "complaint_id": c.complaint_id,
                    "created_at": ensure_utc(c.created_at),
                    "summary": c.complaint_text[:90],
                }
                for c in sorted(pending_review, key=lambda x: ensure_utc(x.created_at) or now)[:5]
            ],
        },
        "activity_feed": [
            {
                "id": a.id,
                "event_type": a.event_type,
                "actor_role": a.actor_role,
                "actor_name": a.actor_name,
                "target_id": a.target_id,
                "created_at": ensure_utc(a.created_at),
            }
            for a in recent_audit
        ],
    }


@router.get("/api/admin/geospatial")
def get_geospatial_insights(
    department: Optional[str] = Query(default=None),
    priority: Optional[str] = Query(default=None),
    status: Optional[str] = Query(default=None),
    ward: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
    _auth=Depends(require_roles({"admin", "department_manager", "operator", "department_officer"})),
):
    """Return Mumbai markers, ward clusters, and hotspot summaries."""
    items = db.scalars(
        select(Complaint).options(joinedload(Complaint.assigned_department), joinedload(Complaint.escalations))
    ).unique().all()

    ward_centers = {w: (lat, lon, area) for w, area, lat, lon in MUMBAI_ZONES}
    markers = []
    clusters: dict[str, dict[str, Any]] = {}

    for c in items:
        dept_name = c.assigned_department.name if c.assigned_department else "Manual Review"
        if department and dept_name != department:
            continue
        if priority and c.priority != priority:
            continue
        if status and c.status != status:
            continue
        if ward and c.area_or_ward != ward:
            continue

        lat = c.latitude
        lon = c.longitude
        if lat is None or lon is None:
            fallback = ward_centers.get(c.area_or_ward or "Ward 01", (19.0760, 72.8777, "Mumbai"))
            lat, lon = fallback[0], fallback[1]

        markers.append(
            {
                "complaint_id": c.complaint_id,
                "lat": lat,
                "lon": lon,
                "department": dept_name,
                "priority": c.priority,
                "status": c.status,
                "ward": c.area_or_ward or "Unspecified",
                "is_escalated": len(c.escalations) > 0,
                "summary": c.complaint_text[:130],
                "is_synthetic_location": c.is_demo or (c.latitude is None),
            }
        )

        w_key = c.area_or_ward or "Unspecified"
        cl = clusters.setdefault(
            w_key,
            {"ward": w_key, "total": 0, "open": 0, "escalated": 0, "lat": lat, "lon": lon},
        )
        cl["total"] += 1
        if c.status != "Resolved":
            cl["open"] += 1
        if len(c.escalations) > 0:
            cl["escalated"] += 1

    return {
        "center": [19.0760, 72.8777],
        "markers": markers[:350],
        "ward_clusters": sorted(clusters.values(), key=lambda x: x["total"], reverse=True),
        "synthetic_disclosure": "Demonstration markers use privacy-safe jittered Mumbai ward coordinates.",
    }


@router.get("/api/admin/users")
def list_users(
    db: Session = Depends(get_db),
    _auth=Depends(require_roles({"admin"})),
):
    users = db.scalars(select(User).options(joinedload(User.department)).order_by(User.id)).all()
    return [
        {
            "id": u.id,
            "email": u.email,
            "full_name": u.full_name,
            "role": u.role,
            "department": u.department.name if u.department else None,
            "is_active": u.is_active,
            "is_demo_account": u.is_demo_account,
            "created_at": ensure_utc(u.created_at),
        }
        for u in users
    ]


@router.patch("/api/admin/users/{user_id}")
def update_user_account(
    user_id: int,
    payload: UserPatchRequest,
    db: Session = Depends(get_db),
    auth=Depends(require_roles({"admin"})),
):
    role, actor, _admin = auth
    u = db.scalar(select(User).where(User.id == user_id))
    if not u:
        raise HTTPException(status_code=404, detail="User not found.")
    if payload.role is not None:
        if payload.role not in {"citizen", "operator", "department_officer", "department_manager", "admin"}:
            raise HTTPException(status_code=422, detail="Invalid role.")
        u.role = payload.role
    if payload.is_active is not None:
        u.is_active = payload.is_active
    log_audit(db, "USER_UPDATED", role, actor, str(u.id), {"role": u.role, "is_active": u.is_active})
    db.commit()
    return {"id": u.id, "role": u.role, "is_active": u.is_active}


# --- Human-in-the-Loop Feedback & Model Versioning ---

@router.get("/api/admin/feedback-queue")
def list_training_feedback(
    db: Session = Depends(get_db),
    _auth=Depends(require_roles({"admin", "operator"})),
):
    rows = db.scalars(select(TrainingFeedback).order_by(TrainingFeedback.created_at.desc()).limit(100)).all()
    return [
        {
            "id": r.id,
            "complaint_text": r.complaint_text,
            "original_prediction": r.original_prediction,
            "corrected_label": r.corrected_label,
            "review_status": r.review_status,
            "reviewed_by": r.reviewed_by,
            "created_at": ensure_utc(r.created_at),
        }
        for r in rows
    ]


@router.post("/api/admin/feedback-queue/{fb_id}/moderate")
def moderate_training_feedback(
    fb_id: int,
    payload: FeedbackModerationRequest,
    db: Session = Depends(get_db),
    auth=Depends(require_roles({"admin"})),
):
    role, actor, _user = auth
    fb = db.scalar(select(TrainingFeedback).where(TrainingFeedback.id == fb_id))
    if not fb:
        raise HTTPException(status_code=404, detail="Training feedback item not found.")
    st = payload.status.upper()
    if st not in {"APPROVED", "REJECTED"}:
        raise HTTPException(status_code=422, detail="Status must be APPROVED or REJECTED.")
    fb.review_status = st
    fb.reviewed_by = actor
    log_audit(db, "TRAINING_FEEDBACK_MODERATED", role, actor, str(fb_id), {"status": st})
    db.commit()
    return {"id": fb.id, "review_status": fb.review_status}


@router.get("/api/admin/models/versions")
def list_model_versions(
    db: Session = Depends(get_db),
    _auth=Depends(require_roles({"admin", "operator"})),
):
    rows = db.scalars(select(ModelVersion).order_by(ModelVersion.trained_at.desc())).all()
    return [
        {
            "id": m.id,
            "version_tag": m.version_tag,
            "model_name": m.model_name,
            "artifact_path": m.artifact_path,
            "accuracy": m.accuracy,
            "macro_f1": m.macro_f1,
            "threshold": m.threshold,
            "is_deployed": m.is_deployed,
            "trained_at": ensure_utc(m.trained_at),
            "notes": m.notes,
        }
        for m in rows
    ]


@router.post("/api/admin/models/train-candidate")
def train_candidate_model(
    db: Session = Depends(get_db),
    auth=Depends(require_roles({"admin"})),
):
    """Train a candidate model combining v2 training data with admin-approved human feedback."""
    import pandas as pd

    role, actor, _user = auth
    approved = db.scalars(
        select(TrainingFeedback).where(TrainingFeedback.review_status == "APPROVED")
    ).all()
    v2_path = ROOT_DIR / "data" / "grievances_v2_dataset.csv"
    df = pd.read_csv(v2_path)
    df["clean_text"] = df["complaint_text"].astype(str).map(preprocess_text)

    if approved:
        fb_rows = pd.DataFrame(
            [
                {
                    "complaint_text": r.complaint_text,
                    "clean_text": preprocess_text(r.complaint_text),
                    "department_label": r.corrected_label,
                }
                for r in approved
            ]
        )
        df = pd.concat([df[["complaint_text", "clean_text", "department_label"]], fb_rows], ignore_index=True)

    train_df, test_df = train_test_split(df, test_size=0.2, stratify=df["department_label"], random_state=42)
    pipe = Pipeline(
        [
            ("tfidf", TfidfVectorizer(ngram_range=(1, 2), min_df=1, max_df=0.95, sublinear_tf=True)),
            ("clf", CalibratedClassifierCV(LinearSVC(C=1.0, class_weight="balanced", random_state=42), cv=5, method="sigmoid")),
        ]
    )
    pipe.fit(train_df["clean_text"], train_df["department_label"])
    preds = pipe.predict(test_df["clean_text"])
    acc = round(float(accuracy_score(test_df["department_label"], preds)), 4)
    mf1 = round(float(f1_score(test_df["department_label"], preds, average="macro", zero_division=0)), 4)

    ts_tag = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
    version_tag = f"civicflow-candidate-{ts_tag}"
    rel_artifact = f"ml/artifacts/{version_tag}.joblib"
    abs_artifact = ROOT_DIR / rel_artifact

    classifier = _get_classifier()
    bundle = {
        "pipeline": pipe,
        "model_name": "Word TF-IDF + Calibrated SVM (Candidate w/ Approved Feedback)",
        "model_version": version_tag,
        "departments": sorted(df["department_label"].unique().tolist()),
        "selected_threshold": classifier.default_threshold,
        "trained_at": datetime.now(timezone.utc).isoformat(),
    }
    joblib.dump(bundle, abs_artifact, compress=3)

    mv = ModelVersion(
        version_tag=version_tag,
        model_name=bundle["model_name"],
        artifact_path=rel_artifact,
        accuracy=acc,
        macro_f1=mf1,
        threshold=classifier.default_threshold,
        is_deployed=False,
        notes=f"Trained with {len(approved)} admin-approved human correction examples.",
    )
    db.add(mv)
    log_audit(db, "CANDIDATE_MODEL_TRAINED", role, actor, version_tag, {"accuracy": acc, "macro_f1": mf1, "approved_feedback": len(approved)})
    db.commit()
    return {
        "version_tag": version_tag,
        "accuracy": acc,
        "macro_f1": mf1,
        "approved_feedback_used": len(approved),
    }


@router.post("/api/admin/models/{version_tag}/deploy")
def deploy_or_rollback_model(
    version_tag: str,
    db: Session = Depends(get_db),
    auth=Depends(require_roles({"admin"})),
):
    role, actor, _user = auth
    target = db.scalar(select(ModelVersion).where(ModelVersion.version_tag == version_tag))
    if not target:
        raise HTTPException(status_code=404, detail="Model version not found.")
    abs_path = ROOT_DIR / target.artifact_path
    if not abs_path.exists():
        raise HTTPException(status_code=404, detail="Model artifact file missing on disk.")

    classifier = _get_classifier()
    classifier.load(abs_path)

    for m in db.scalars(select(ModelVersion)).all():
        m.is_deployed = m.id == target.id
    log_audit(db, "MODEL_VERSION_DEPLOYED", role, actor, version_tag, {"artifact": target.artifact_path})
    db.commit()
    return {"deployed_version": version_tag, "model_name": classifier.model_name}


# --- Evaluation Report v2 & Live Playground ---

@router.get("/api/evaluation/report-v2")
def get_evaluation_report_v2():
    if not EVAL_V2_PATH.exists():
        raise HTTPException(status_code=404, detail="v2 evaluation report not found.")
    return json.loads(EVAL_V2_PATH.read_text(encoding="utf-8"))


@router.post("/api/evaluation/playground")
def run_live_model_playground(payload: PlaygroundRequest):
    classifier = _get_classifier()
    return classifier.predict_playground(payload.complaint_text, threshold_override=payload.threshold)


# --- Isolated Demonstration Mode Endpoints ---

def _require_demo_mode():
    if not DEMO_MODE:
        raise HTTPException(status_code=403, detail="Demonstration endpoints are disabled outside DEMO_MODE.")


@router.post("/api/demo/seed-operational")
def api_seed_operational_demo(
    db: Session = Depends(get_db),
    auth=Depends(require_roles({"admin"})),
):
    _require_demo_mode()
    role, actor, _u = auth
    created = seed_operational_demo_dataset(db, _get_classifier(), target_count=320)
    log_audit(db, "DEMO_OPERATIONAL_SEEDED", role, actor, details={"created": created})
    db.commit()
    return {"seeded_complaints": created}


@router.post("/api/demo/reset")
def api_reset_demo_data(
    db: Session = Depends(get_db),
    auth=Depends(require_roles({"admin"})),
):
    _require_demo_mode()
    role, actor, _u = auth
    deleted = reset_demo_operational_data(db)
    log_audit(db, "DEMO_DATA_RESET", role, actor, details={"deleted": deleted})
    db.commit()
    return {"deleted_demo_complaints": deleted}


@router.post("/api/demo/scenario/{scenario_key}")
def run_presentation_scenario(
    scenario_key: str,
    db: Session = Depends(get_db),
    auth=Depends(require_roles({"admin", "operator"})),
):
    """Execute one of the 15 live presentation scenarios against real backend services."""
    _require_demo_mode()
    role, actor, _u = auth
    classifier = _get_classifier()

    if scenario_key == "high_confidence":
        c = submit_complaint(db, classifier, "There is a deep pothole outside the primary school gate on MG Road causing scooters to skid.", "Ward 03", "Web Portal", "citizen", "demo-presenter")
        return {"scenario": scenario_key, "summary": f"{c.complaint_id} auto-routed to {c.assigned_department}", "complaint": serialize_complaint(c)}

    if scenario_key == "low_confidence":
        c = submit_complaint(db, classifier, "Rotting trash pile outside the clinic gate needs urgent removal.", "Ward 04", "Web Portal", "citizen", "demo-presenter")
        return {"scenario": scenario_key, "summary": f"{c.complaint_id} routed to Manual Review (confidence below τ)", "complaint": serialize_complaint(c)}

    if scenario_key == "human_override":
        c = submit_complaint(db, classifier, "Rotting trash pile outside the clinic gate needs urgent removal.", "Ward 04", "Web Portal", "citizen", "demo-presenter")
        c = review_complaint(db, c.complaint_id, "Public Health", "OVERRIDE", "Bio-waste outside primary clinic requires Public Health inspection.", role, actor, override_category="Incorrect classification")
        return {"scenario": scenario_key, "summary": f"{c.complaint_id} overridden to Public Health while preserving original ML score", "complaint": serialize_complaint(c)}

    if scenario_key == "pii_redaction":
        c = submit_complaint(db, classifier, "Burst drinking water pipeline near Dadar market; call 9876543210 or email citizen@example.com, PAN ABCDE1234F.", "Ward 03", "Helpline Transcript", "citizen", "demo-presenter")
        return {"scenario": scenario_key, "summary": f"{c.complaint_id} redacted fields: {c.pii_redacted_fields}", "complaint": serialize_complaint(c)}

    if scenario_key == "multilingual":
        c = submit_complaint(db, classifier, "Kal se hamare area mein paani nahi aa raha hai aur nal band hai.", "Ward 05", "Mobile App", "citizen", "demo-presenter")
        return {"scenario": scenario_key, "summary": f"{c.complaint_id} detected '{c.detected_language}' → {c.assigned_department or 'Manual Review'}", "complaint": serialize_complaint(c)}

    if scenario_key == "critical_safety":
        c = submit_complaint(db, classifier, "Exposed live electric wire and sparking transformer near primary school gate causing danger.", "Ward 02", "Web Portal", "citizen", "demo-presenter")
        return {"scenario": scenario_key, "summary": f"{c.complaint_id} flagged {c.priority} priority ({c.priority_reason})", "complaint": serialize_complaint(c)}

    if scenario_key == "multi_department":
        c = submit_complaint(db, classifier, "The streetlight is broken near Bandra junction and sewage water is overflowing onto the road.", "Ward 04", "Web Portal", "citizen", "demo-presenter")
        return {"scenario": scenario_key, "summary": f"{c.complaint_id} recorded for multi-issue split review", "complaint": serialize_complaint(c)}

    if scenario_key == "model_outage":
        classifier.simulated_unavailable = True
        try:
            c = submit_complaint(db, classifier, "Streetlights off along Station Road creating dark stretch.", "Ward 01", "Web Portal", "citizen", "demo-presenter")
        finally:
            classifier.simulated_unavailable = False
        return {"scenario": scenario_key, "summary": f"{c.complaint_id} safely preserved in Manual Review during simulated model outage", "complaint": serialize_complaint(c)}

    if scenario_key == "sla_breach":
        past = datetime.now(timezone.utc) - timedelta(hours=36)
        c = submit_complaint(db, classifier, "Tap water outage in Kurla lane since three days.", "Ward 06", "Web Portal", "citizen", "demo-presenter", created_at_override=past)
        res = run_sla_overdue_check(db, now=datetime.now(timezone.utc), actor_role=role, actor_name=actor)
        return {"scenario": scenario_key, "summary": f"{c.complaint_id} triggered SLA escalation ({res['new_escalations_created']} created)", "complaint": serialize_complaint(c)}

    if scenario_key == "resolution":
        c = submit_complaint(db, classifier, "Community garbage bin overflowing beside Dadar market.", "Ward 03", "Web Portal", "citizen", "demo-presenter")
        if c.assigned_department is None:
            c = review_complaint(db, c.complaint_id, "Sanitation", "CONFIRM", "Confirmed Sanitation.", role, actor)
        c = update_complaint_status(db, c.complaint_id, "In Progress", "Sanitation van dispatched.", None, role, actor)
        c = update_complaint_status(db, c.complaint_id, "Resolved", "Bin cleared and disinfected.", None, role, actor)
        return {"scenario": scenario_key, "summary": f"{c.complaint_id} progressed through full lifecycle to Resolved", "complaint": serialize_complaint(c)}

    raise HTTPException(status_code=404, detail=f"Unknown scenario '{scenario_key}'.")
