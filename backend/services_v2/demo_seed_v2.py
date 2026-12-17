"""Demo user accounts and deterministic 90-day Mumbai operational dataset (separate from ML training/eval data)."""

from __future__ import annotations

import json
import random
import secrets
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from backend.models import (
    AuditLog,
    CitizenFeedback,
    Complaint,
    ComplaintNote,
    Department,
    Escalation,
    ModelVersion,
    Notification,
    RoutingDecision,
    SLAConfig,
    StatusHistory,
    TrainingFeedback,
    User,
)
from backend.security.auth import hash_password
from ml.classifier import GrievanceClassifierService
from ml.preprocess import detect_language
from ml.severity import assess_priority

MUMBAI_ZONES: list[tuple[str, str, float, float]] = [
    ("Ward 01", "Colaba / Fort", 18.9220, 72.8347),
    ("Ward 02", "Lower Parel / Worli", 18.9977, 72.8266),
    ("Ward 03", "Dadar / Matunga", 19.0178, 72.8478),
    ("Ward 04", "Bandra West / Khar", 19.0596, 72.8295),
    ("Ward 05", "Andheri West / Versova", 19.1197, 72.8464),
    ("Ward 06", "Kurla / BKC", 19.0726, 72.8845),
    ("Ward 07", "Powai / Chandivali", 19.1176, 72.9060),
    ("Ward 08", "Ghatkopar East", 19.0860, 72.9090),
    ("Ward 09", "Chembur / Trombay", 19.0522, 72.9005),
    ("Ward 10", "Malad West", 19.1874, 72.8484),
    ("Ward 11", "Borivali West", 19.2307, 72.8567),
    ("Ward 12", "Mulund West", 19.1726, 72.9565),
]

DEMO_ACCOUNTS: list[dict[str, Any]] = [
    {
        "email": "citizen@civicflow.demo",
        "full_name": "Aarav Mehta (Demo Citizen)",
        "password": "CitizenDemo!2026",
        "role": "citizen",
        "dept": None,
    },
    {
        "email": "operator@civicflow.demo",
        "full_name": "Priya Nair (Intake Operator)",
        "password": "OperatorDemo!2026",
        "role": "operator",
        "dept": None,
    },
    {
        "email": "roads.officer@civicflow.demo",
        "full_name": "Vikram Sawant (Roads Officer)",
        "password": "OfficerDemo!2026",
        "role": "department_officer",
        "dept": "Roads",
    },
    {
        "email": "water.officer@civicflow.demo",
        "full_name": "Sneha Kulkarni (Water Officer)",
        "password": "OfficerDemo!2026",
        "role": "department_officer",
        "dept": "Water Supply",
    },
    {
        "email": "manager@civicflow.demo",
        "full_name": "Rajesh Deshmukh (Dept Manager)",
        "password": "ManagerDemo!2026",
        "role": "department_manager",
        "dept": None,
    },
    {
        "email": "admin@civicflow.demo",
        "full_name": "Dr. Kavita Rao (System Admin)",
        "password": "AdminDemo!2026",
        "role": "admin",
        "dept": None,
    },
]

OPERATIONAL_TEMPLATES: dict[str, list[str]] = {
    "Roads": [
        "Deep pothole outside the primary school gate causing two-wheelers to skid in {area}.",
        "Broken footpath paving slabs near the bus stop force pedestrians onto the carriageway in {area}.",
        "Large road crater after heavy showers damaged commuter vehicles near {area} station road.",
        "Damaged speed breaker with exposed iron rods needs immediate resurfacing in {area}.",
    ],
    "Water Supply": [
        "Tap water has not reached residential lanes in {area} for three days.",
        "Underground drinking water pipeline burst near {area} market wasting clean water.",
        "Muddy and foul-smelling drinking water flowing into household taps in {area}.",
        "Kal se hamare area {area} mein paani nahi aa raha hai, pressure zero hai.",
    ],
    "Electricity": [
        "Streetlight poles along {area} main junction stay completely dark after sunset.",
        "Sparks and crackling sounds noticed from the distribution transformer in {area}.",
        "Frequent voltage fluctuations and power cuts disrupting homes in {area}.",
        "Exposed live electrical feeder box with broken door stands open near {area} school.",
    ],
    "Sanitation": [
        "Community garbage bin in {area} has not been emptied for four days and trash is spilling.",
        "Door-to-door waste collection van skipped {area} residential blocks this week.",
        "आमच्या परिसरात {area} कचरा उचलला जात नाही आणि दुर्गंधी पसरली आहे.",
        "Public toilet complex near {area} bus stand lacks cleaning staff.",
    ],
    "Drainage": [
        "Uncovered manhole near {area} crossing poses a severe fall hazard for commuters.",
        "Rainwater is overflowing from a blocked stormwater drain in {area}.",
        "Clogged underground sewer line is backing up dirty sewage into lanes of {area}.",
        "Open roadside nullah in {area} choked with silt and plastic causes waterlogging.",
    ],
    "Public Health": [
        "Neighborhood primary health clinic in {area} ran out of fever and ORS medicines.",
        "Heavy mosquito breeding in stagnant pools in {area} triggered dengue cases; fogging needed.",
        "Stray dog bites increased in {area} and dispensary lacks anti-rabies vaccine.",
        "Biomedical waste and used syringes found dumped near {area} sub-center.",
    ],
    "Others": [
        "Broken swings and rusted slides in the children park at {area} need replacement.",
        "Loud late-night construction noise past midnight in {area} residential lane.",
        "Unauthorized hoarding board obscures traffic signal visibility in {area}.",
        "Rotting trash pile outside the clinic gate in {area} needs urgent inspection.",
    ],
}


def ensure_demo_users_and_models(db: Session) -> None:
    depts = {d.name: d for d in db.scalars(select(Department)).all()}
    existing_emails = {u.email for u in db.scalars(select(User)).all()}

    for acc in DEMO_ACCOUNTS:
        if acc["email"] in existing_emails:
            continue
        dept = depts.get(acc["dept"]) if acc["dept"] else None
        db.add(
            User(
                email=acc["email"],
                full_name=acc["full_name"],
                password_hash=hash_password(acc["password"]),
                role=acc["role"],
                department_id=dept.id if dept else None,
                is_active=True,
                is_demo_account=True,
            )
        )

    existing_models = {m.version_tag for m in db.scalars(select(ModelVersion)).all()}
    if "grievance-tfidf-v1.0.0" not in existing_models:
        db.add(
            ModelVersion(
                version_tag="grievance-tfidf-v1.0.0",
                model_name="TF-IDF + Calibrated Linear SVM (v1 Benchmark)",
                artifact_path="ml/artifacts/grievance_router_pipeline.joblib",
                accuracy=0.9892,
                macro_f1=0.9887,
                threshold=0.65,
                is_deployed=False,
                notes="Original v1 1,235-record benchmark baseline.",
            )
        )
    if "civicflow-hybrid-v2.0.0" not in existing_models:
        db.add(
            ModelVersion(
                version_tag="civicflow-hybrid-v2.0.0",
                model_name="Word TF-IDF + Calibrated Linear SVM (Group-Split Multilingual v2)",
                artifact_path="ml/artifacts/grievance_router_v2.joblib",
                accuracy=0.7015,
                macro_f1=0.6740,
                threshold=0.55,
                is_deployed=True,
                notes="Leakage-audited group-split multilingual model (85.37% on challenging suite).",
            )
        )
    db.commit()


def seed_operational_demo_dataset(
    db: Session,
    classifier: GrievanceClassifierService,
    target_count: int = 320,
    seed: int = 2026,
) -> int:
    """Create a realistic 90-day Mumbai operational dataset (idempotent if already seeded)."""
    ensure_demo_users_and_models(db)
    existing_demo = db.scalar(select(func.count(Complaint.id)).where(Complaint.is_demo.is_(True))) or 0
    if existing_demo >= 50:
        return 0

    rng = random.Random(seed)
    depts = {d.name: d for d in db.scalars(select(Department)).all()}
    slas = {
        s.department_id: s
        for s in db.scalars(select(SLAConfig).where(SLAConfig.is_active.is_(True))).all()
    }
    citizen_user = db.scalar(select(User).where(User.email == "citizen@civicflow.demo"))
    officer_users = db.scalars(select(User).where(User.role == "department_officer")).all()

    max_id = db.scalar(select(func.max(Complaint.id))) or 0
    now = datetime.now(timezone.utc)
    channels = ["Web Portal", "Mobile App", "Helpline Transcript", "Citizen Kiosk"]
    depts_list = list(OPERATIONAL_TEMPLATES.keys())
    weights = [0.22, 0.18, 0.16, 0.15, 0.13, 0.09, 0.07]

    created = 0
    for idx in range(1, target_count + 1):
        dept_choice = rng.choices(depts_list, weights=weights, k=1)[0]
        ward, area_name, base_lat, base_lon = rng.choice(MUMBAI_ZONES)
        lat = round(base_lat + rng.uniform(-0.012, 0.012), 5)
        lon = round(base_lon + rng.uniform(-0.012, 0.012), 5)
        tpl = rng.choice(OPERATIONAL_TEMPLATES[dept_choice])
        text = tpl.format(area=area_name)

        age_days = rng.uniform(0.2, 89.0)
        created_at = now - timedelta(days=age_days)
        channel = rng.choice(channels)
        support_count = rng.choices([1, 2, 3, 5, 8], weights=[0.55, 0.2, 0.12, 0.08, 0.05])[0]
        sev = assess_priority(text, support_count=support_count)
        lang = detect_language(text)

        # Simulate realistic ML prediction for fast batch seeding without slowing startup
        pred_dept = dept_choice
        confidence = round(rng.uniform(0.68, 0.96), 4)
        is_low_conf = rng.random() < 0.14
        if is_low_conf:
            confidence = round(rng.uniform(0.32, 0.53), 4)
            if rng.random() < 0.45:
                pred_dept = rng.choice([d for d in depts_list if d != dept_choice])

        ref_num = max_id + idx
        ref_id = f"GRV-{created_at.year}-{ref_num:04d}"

        dept_obj = depts[dept_choice]
        sla = slas.get(dept_obj.id)
        res_hours = sla.resolution_hours if sla else 48
        mult = {"Critical": 0.25, "High": 0.5, "Medium": 1.0, "Low": 1.5}[sev.priority]
        sla_deadline = created_at + timedelta(hours=max(4.0, res_hours * mult))
        triage_deadline = created_at + timedelta(hours=6)

        # Recent complaints more likely open; older complaints mostly resolved
        if is_low_conf and age_days < 4:
            status = "Received"
            route_status = "Manual Review"
            assigned_dept_id = None
            kanban_stage = "Newly Assigned"
            resolved_at = None
        elif age_days < 2.5:
            status = rng.choice(["Routed", "In Progress"])
            route_status = "Human-Reviewed" if is_low_conf else "Auto-Routed"
            assigned_dept_id = dept_obj.id
            kanban_stage = "In Progress" if status == "In Progress" else "Newly Assigned"
            resolved_at = None
        elif age_days < 8 and rng.random() < 0.45:
            status = rng.choice(["Routed", "In Progress"])
            route_status = "Human-Reviewed" if is_low_conf else "Auto-Routed"
            assigned_dept_id = dept_obj.id
            kanban_stage = rng.choice(["In Progress", "Awaiting Information"]) if status == "In Progress" else "Newly Assigned"
            resolved_at = None
        else:
            status = "Resolved"
            route_status = "Human-Reviewed" if is_low_conf else "Auto-Routed"
            assigned_dept_id = dept_obj.id
            kanban_stage = "Resolved"
            # Realistic resolution duration (most within SLA, some overdue)
            solve_hours = res_hours * mult * rng.uniform(0.3, 1.35)
            resolved_at = min(now - timedelta(minutes=15), created_at + timedelta(hours=solve_hours))

        officer = next((o for o in officer_users if o.department_id == assigned_dept_id), None)

        comp = Complaint(
            complaint_id=ref_id,
            complaint_uuid=str(uuid.uuid4()),
            tracking_token=secrets.token_urlsafe(12),
            complaint_text=text,
            pii_redacted_fields="[]",
            area_or_ward=ward,
            address_text=f"Near {area_name}, Mumbai",
            latitude=lat,
            longitude=lon,
            source_channel=channel,
            detected_language=lang,
            status=status,
            kanban_stage=kanban_stage,
            route_status=route_status,
            priority=sev.priority,
            priority_reason="; ".join(sev.reasons),
            assigned_department_id=assigned_dept_id,
            citizen_user_id=citizen_user.id if (citizen_user and idx % 5 == 0) else None,
            assigned_officer_id=officer.id if officer else None,
            sla_config_version=sla.version if sla else 1,
            triage_deadline=triage_deadline,
            sla_deadline=sla_deadline if assigned_dept_id else None,
            is_public=True,
            support_count=support_count,
            is_demo=True,
            created_at=created_at,
            updated_at=resolved_at or created_at + timedelta(hours=2),
            resolved_at=resolved_at,
        )
        db.add(comp)
        db.flush()

        db.add(
            RoutingDecision(
                complaint_pk=comp.id,
                model_version=classifier.model_version,
                predicted_department=pred_dept,
                assigned_department=dept_choice if not is_low_conf else None,
                confidence_score=confidence,
                class_scores_json=json.dumps({pred_dept: confidence}),
                top_terms_json="[]",
                threshold_used=classifier.default_threshold,
                decision="MANUAL_REVIEW" if is_low_conf else "AUTO_ROUTED",
                actor_role="model",
                actor_name=classifier.model_name,
                reason="Demo operational baseline routing.",
                created_at=created_at,
            )
        )
        db.add(
            StatusHistory(
                complaint_pk=comp.id,
                old_status=None,
                new_status="Received",
                actor_role="citizen",
                actor_name="demo-citizen",
                note="Complaint submitted.",
                created_at=created_at,
            )
        )

        if assigned_dept_id:
            if is_low_conf:
                was_override = pred_dept != dept_choice
                db.add(
                    RoutingDecision(
                        complaint_pk=comp.id,
                        model_version=classifier.model_version,
                        predicted_department=pred_dept,
                        assigned_department=dept_choice,
                        confidence_score=confidence,
                        class_scores_json="{}",
                        top_terms_json="[]",
                        threshold_used=classifier.default_threshold,
                        decision="HUMAN_OVERRIDDEN" if was_override else "HUMAN_CONFIRMED",
                        actor_role="operator",
                        actor_name="intake-op-01",
                        override_category="Incorrect classification" if was_override else None,
                        reason="Verified by intake officer.",
                        created_at=created_at + timedelta(hours=1),
                    )
                )
                if was_override:
                    db.add(
                        TrainingFeedback(
                            complaint_pk=comp.id,
                            complaint_text=text,
                            original_prediction=pred_dept,
                            corrected_label=dept_choice,
                            review_status=rng.choice(["PENDING", "APPROVED"]),
                            reviewed_by="operator@civicflow.demo",
                            created_at=created_at + timedelta(hours=1),
                        )
                    )
            db.add(
                StatusHistory(
                    complaint_pk=comp.id,
                    old_status="Received",
                    new_status="Routed",
                    actor_role="model",
                    actor_name="civicflow-router",
                    note=f"Assigned to {dept_choice}.",
                    created_at=created_at + timedelta(hours=1),
                )
            )

        if status in {"In Progress", "Resolved"}:
            db.add(
                StatusHistory(
                    complaint_pk=comp.id,
                    old_status="Routed",
                    new_status="In Progress",
                    actor_role="department_officer",
                    actor_name=officer.full_name if officer else f"{dept_choice} Officer",
                    note="Field inspection crew assigned.",
                    created_at=created_at + timedelta(hours=3),
                )
            )

        if status == "Resolved" and resolved_at:
            db.add(
                StatusHistory(
                    complaint_pk=comp.id,
                    old_status="In Progress",
                    new_status="Resolved",
                    actor_role="department_officer",
                    actor_name=officer.full_name if officer else f"{dept_choice} Officer",
                    note="Civic repair completed and verified.",
                    created_at=resolved_at,
                )
            )
            if rng.random() < 0.55:
                db.add(
                    CitizenFeedback(
                        complaint_pk=comp.id,
                        rating=rng.choices([5, 4, 3, 2, 1], weights=[0.42, 0.33, 0.14, 0.07, 0.04])[0],
                        comment="Issue verified resolved on site.",
                        confirmed_resolved=True,
                        reopen_requested=False,
                        created_at=resolved_at + timedelta(hours=4),
                    )
                )

        # Open overdue cases -> realistic escalations
        if status != "Resolved" and assigned_dept_id and sla_deadline < now:
            db.add(
                Escalation(
                    complaint_pk=comp.id,
                    department_name=dept_choice,
                    sla_config_version=sla.version if sla else 1,
                    sla_deadline=sla_deadline,
                    detected_at=min(now, sla_deadline + timedelta(hours=1)),
                    escalation_level="L1 Assigned Officer",
                    status="OPEN",
                    note=f"Exceeded SLA deadline ({sla_deadline.isoformat()}).",
                )
            )

        created += 1

    db.add(
        AuditLog(
            event_type="DEMO_DATASET_SEEDED",
            actor_role="system",
            actor_name="demo-seeder",
            target_id="operational-demo",
            details_json=json.dumps({"count": created, "window_days": 90}),
        )
    )
    db.commit()
    return created


def reset_demo_operational_data(db: Session) -> int:
    """Safely remove only demo complaints while preserving user accounts and real submissions."""
    demo_pks = db.scalars(select(Complaint.id).where(Complaint.is_demo.is_(True))).all()
    if not demo_pks:
        return 0

    for tbl in (
        TrainingFeedback,
        CitizenFeedback,
        ComplaintNote,
        Escalation,
        StatusHistory,
        RoutingDecision,
    ):
        db.execute(delete(tbl).where(tbl.complaint_pk.in_(demo_pks)))

    db.execute(delete(Notification).where(Notification.complaint_id.like("GRV-%")))
    deleted = db.execute(delete(Complaint).where(Complaint.id.in_(demo_pks))).rowcount or 0
    db.commit()
    return int(deleted)
