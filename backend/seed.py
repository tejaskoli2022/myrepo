"""Database initialization and realistic academic demonstration seeding."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.models import Complaint, Department, SLAConfig
from backend.services import review_complaint, run_sla_overdue_check, submit_complaint, update_complaint_status
from ml.classifier import GrievanceClassifierService

DEPARTMENT_DEFAULTS: list[tuple[str, str, int, int]] = [
    ("Roads", "Potholes, footpaths, resurfacing, speed breakers, road signage", 6, 72),
    ("Water Supply", "Drinking water outages, low pressure, pipeline bursts, contamination", 4, 24),
    ("Electricity", "Streetlights, transformers, power cuts, exposed cables", 4, 24),
    ("Sanitation", "Garbage collection, community bins, street sweeping, public toilets", 4, 48),
    ("Drainage", "Blocked storm drains, sewer backflow, open manholes, waterlogging", 4, 36),
    ("Public Health", "Clinics, medicine stock, mosquito fogging, food safety, rabies care", 4, 24),
    ("Others", "Parks, noise, encroachments, civic records, general municipal queries", 8, 96),
]


def ensure_departments_and_slas(db: Session) -> None:
    """Ensure all 7 departments and initial SLA configs exist."""
    existing = {d.name: d for d in db.scalars(select(Department)).all()}
    for name, desc, ack_h, res_h in DEPARTMENT_DEFAULTS:
        dept = existing.get(name)
        if not dept:
            dept = Department(name=name, description=desc, active=True)
            db.add(dept)
            db.flush()
            db.add(
                SLAConfig(
                    department_id=dept.id,
                    acknowledgment_hours=ack_h,
                    resolution_hours=res_h,
                    version=1,
                    is_active=True,
                    updated_by="system-init",
                )
            )
    db.commit()


def seed_demo_complaints_if_empty(db: Session, classifier: GrievanceClassifierService) -> None:
    """Populate initial realistic demonstrator cases through the real ML + SLA pipeline."""
    ensure_departments_and_slas(db)
    count = db.scalar(select(func.count(Complaint.id))) or 0
    if count > 0:
        return

    now = datetime.now(timezone.utc)
    demo_submissions = [
        # 1. Clear high-confidence Roads (In Progress)
        (
            "There is a deep pothole near the primary school entrance on MG Road causing scooters to skid.",
            "Ward 03",
            "Web Portal",
            now - timedelta(hours=18),
        ),
        # 2. Clear high-confidence Water Supply (Overdue -> will trigger escalation)
        (
            "Tap water has not reached Patel Colony lane 4 for three days and pressure is completely zero.",
            "Ward 05",
            "Helpline Transcript",
            now - timedelta(hours=32),
        ),
        # 3. Clear high-confidence Electricity (Routed)
        (
            "The streetlight poles beside the central bus stand stay off all night creating a dark hazard.",
            "Ward 01",
            "Mobile App",
            now - timedelta(hours=6),
        ),
        # 4. Clear high-confidence Sanitation (Resolved)
        (
            "Community garbage bin behind the vegetable market has not been emptied for five days.",
            "Ward 07",
            "Web Portal",
            now - timedelta(hours=40),
        ),
        # 5. Clear high-confidence Drainage (In Progress)
        (
            "Rainwater is overflowing from a blocked stormwater drain and uncovered manhole near Station Road.",
            "Ward 02",
            "Kiosk",
            now - timedelta(hours=12),
        ),
        # 6. Clear high-confidence Public Health (Routed)
        (
            "The neighborhood primary health clinic has run out of basic fever and ORS medicines since Friday.",
            "Ward 09",
            "Web Portal",
            now - timedelta(hours=4),
        ),
        # 7. Ambiguous / Low-confidence case -> stays in Manual Review Queue!
        (
            "Rotting trash pile outside the clinic gate needs urgent removal.",
            "Ward 04",
            "Web Portal",
            now - timedelta(hours=3),
        ),
        # 8. Another borderline multi-signal case -> Manual Review or low confidence
        (
            "Urgent municipal help needed near Ward 4 junction due to dark wet road and broken bench.",
            "Ward 04",
            "Mobile App",
            now - timedelta(hours=2),
        ),
        # 9. PII redaction demonstration case (phone number automatically masked!)
        (
            "Burst drinking water pipeline outside Sector 7 market; call 9876543210 for exact spot.",
            "Ward 11",
            "Helpline Transcript",
            now - timedelta(hours=8),
        ),
    ]

    created_ids: list[str] = []
    for text, ward, channel, ts in demo_submissions:
        c = submit_complaint(
            db=db,
            classifier=classifier,
            complaint_text=text,
            area_or_ward=ward,
            source_channel=channel,
            actor_role="citizen",
            actor_name="demo-seed",
            created_at_override=ts,
        )
        created_ids.append(c.complaint_id)

    # Progress a few seeded cases so every workflow state is represented authentically
    if len(created_ids) >= 5:
        # Case 1 -> In Progress
        if db.scalar(select(Complaint.route_status).where(Complaint.complaint_id == created_ids[0])) != "Manual Review":
            update_complaint_status(
                db, created_ids[0], "In Progress", "Road repair crew dispatched with cold mix patch.", None,
                "department_staff", "roads-eng-01",
            )
        # Case 4 -> In Progress -> Resolved
        if db.scalar(select(Complaint.route_status).where(Complaint.complaint_id == created_ids[3])) == "Manual Review":
            review_complaint(db, created_ids[3], "Sanitation", "CONFIRM", "Confirmed sanitation waste bin pickup.", "operator", "intake-op-01")
        update_complaint_status(
            db, created_ids[3], "In Progress", "Compactor truck scheduled for Sector market.", None,
            "department_staff", "sanitation-sup-02",
        )
        update_complaint_status(
            db, created_ids[3], "Resolved", "Overflowing bin cleared and area disinfected.", None,
            "department_staff", "sanitation-sup-02",
        )
        # Case 5 -> In Progress
        if db.scalar(select(Complaint.route_status).where(Complaint.complaint_id == created_ids[4])) != "Manual Review":
            update_complaint_status(
                db, created_ids[4], "In Progress", "Desilting jetting machine deployed to Station Road.", None,
                "department_staff", "drainage-eng-03",
            )

    # Run SLA overdue check once so Case 2 (32h > 24h SLA) demonstrates an active escalation!
    run_sla_overdue_check(db, now=now, actor_role="scheduler", actor_name="system-init")
