"""Upgraded multi-level SLA engine, triage deadlines, and rule-based SLA risk scoring."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from backend.models import AuditLog, Complaint, Escalation, SLAConfig
from backend.services_v2.notification_service import create_notification

PRIORITY_MULTIPLIERS = {"Critical": 0.25, "High": 0.5, "Medium": 1.0, "Low": 1.5}


def _utc(dt: Optional[datetime]) -> Optional[datetime]:
    if dt is None:
        return None
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)


def calculate_priority_deadline(
    start_time: datetime,
    sla: SLAConfig,
    priority: str,
) -> datetime:
    multipliers = PRIORITY_MULTIPLIERS
    try:
        loaded = json.loads(sla.priority_multipliers_json or "{}")
        if isinstance(loaded, dict) and loaded:
            multipliers = {str(k): float(v) for k, v in loaded.items()}
    except Exception:
        pass
    factor = multipliers.get(priority, 1.0)
    hours = max(2.0, sla.resolution_hours * factor)
    return _utc(start_time) + timedelta(hours=hours)  # type: ignore[operator]


def compute_sla_status_summary(complaint: Complaint, now: Optional[datetime] = None) -> dict[str, Any]:
    """Compute remaining time, warning tier (50/75/90/breached), and transparent rule-based risk score."""
    ref_now = _utc(now) or datetime.now(timezone.utc)
    created = _utc(complaint.created_at) or ref_now
    deadline = _utc(complaint.sla_deadline) or _utc(complaint.triage_deadline)

    if complaint.status == "Resolved":
        return {
            "sla_badge": "Resolved",
            "percent_elapsed": 100.0,
            "remaining_hours": 0.0,
            "rule_based_risk_score": 0,
            "risk_label": "Resolved (rule-based)",
        }

    if deadline is None:
        return {
            "sla_badge": "Within deadline",
            "percent_elapsed": 0.0,
            "remaining_hours": None,
            "rule_based_risk_score": 20,
            "risk_label": "Low (rule-based)",
        }

    total_sec = max(60.0, (deadline - created).total_seconds())
    elapsed_sec = max(0.0, (ref_now - created).total_seconds())
    remaining_sec = (deadline - ref_now).total_seconds()
    pct = round(min(200.0, (elapsed_sec / total_sec) * 100.0), 1)
    rem_hours = round(remaining_sec / 3600.0, 1)

    has_esc = len(complaint.escalations) > 0
    if has_esc:
        badge = "Escalated"
    elif remaining_sec <= 0:
        badge = "Overdue"
    elif pct >= 75.0:
        badge = "Approaching deadline"
    else:
        badge = "Within deadline"

    # Transparent rule-based risk score (0-100): time pressure + priority weight + open status penalty
    risk = min(65.0, pct * 0.65)
    if complaint.priority == "Critical":
        risk += 25
    elif complaint.priority == "High":
        risk += 15
    elif complaint.priority == "Medium":
        risk += 5
    if complaint.status in {"Received", "Routed"}:
        risk += 10
    risk_score = int(min(100, round(risk)))

    return {
        "sla_badge": badge,
        "percent_elapsed": pct,
        "remaining_hours": rem_hours,
        "rule_based_risk_score": risk_score,
        "risk_label": (
            "Critical (rule-based)" if risk_score >= 80
            else "High (rule-based)" if risk_score >= 60
            else "Moderate (rule-based)" if risk_score >= 35
            else "Low (rule-based)"
        ),
    }


def run_multi_level_sla_check(
    db: Session,
    now: Optional[datetime] = None,
    actor_role: str = "scheduler",
    actor_name: str = "apscheduler",
) -> dict[str, Any]:
    """Idempotent multi-level SLA check covering triage deadlines + L1/L2/L3 escalations."""
    check_time = _utc(now) or datetime.now(timezone.utc)
    open_complaints = db.scalars(
        select(Complaint)
        .options(joinedload(Complaint.assigned_department), joinedload(Complaint.escalations))
        .where(Complaint.status != "Resolved")
    ).unique().all()

    created_ids: list[str] = []
    skipped_existing = 0

    for comp in open_complaints:
        deadline = _utc(comp.sla_deadline)
        triage_dl = _utc(comp.triage_deadline)
        created = _utc(comp.created_at) or check_time

        # 1. Check independent Manual Review triage deadline for unassigned cases
        if comp.route_status == "Manual Review" and comp.assigned_department_id is None and triage_dl and check_time > triage_dl:
            level = "L1 Intake Triage"
            exists = any(e.escalation_level == level and e.sla_config_version == 1 for e in comp.escalations)
            if exists:
                skipped_existing += 1
            else:
                db.add(
                    Escalation(
                        complaint_pk=comp.id,
                        department_name="Intake Review Queue",
                        sla_config_version=1,
                        sla_deadline=triage_dl,
                        detected_at=check_time,
                        escalation_level=level,
                        status="OPEN",
                        note=f"Manual review triage deadline ({triage_dl.isoformat()}) breached.",
                    )
                )
                created_ids.append(comp.complaint_id)
                create_notification(
                    db,
                    title=f"Triage Overdue: {comp.complaint_id}",
                    message="Pending manual review exceeded triage deadline.",
                    event_type="SLA_BREACH",
                    complaint_id=comp.complaint_id,
                    target_role="operator",
                )
            continue

        if deadline is None or comp.assigned_department_id is None or check_time <= deadline:
            continue

        sla_ver = comp.sla_config_version or 1
        dept_name = comp.assigned_department.name if comp.assigned_department else "Unknown"
        total_window = max(timedelta(hours=1), deadline - created)
        overdue_by = check_time - deadline

        # Determine highest applicable escalation level(s)
        levels_to_check: list[tuple[str, str]] = [
            ("L1 Assigned Officer", f"Exceeded SLA deadline ({deadline.isoformat()}) under rule v{sla_ver}.")
        ]
        if overdue_by >= total_window * 0.5:
            levels_to_check.append(
                ("L2 Department Manager", f"Remained unresolved 50%+ past SLA deadline ({deadline.isoformat()}).")
            )
        if overdue_by >= total_window:
            levels_to_check.append(
                ("L3 Administrative Escalation", f"Severe SLA breach: unresolved 100%+ past deadline ({deadline.isoformat()}).")
            )

        for level_name, note_txt in levels_to_check:
            already = any(
                e.sla_config_version == sla_ver and e.escalation_level == level_name
                for e in comp.escalations
            )
            if already:
                skipped_existing += 1
                continue

            db.add(
                Escalation(
                    complaint_pk=comp.id,
                    department_name=dept_name,
                    sla_config_version=sla_ver,
                    sla_deadline=deadline,
                    detected_at=check_time,
                    escalation_level=level_name,
                    status="OPEN",
                    note=note_txt,
                )
            )
            if comp.complaint_id not in created_ids:
                created_ids.append(comp.complaint_id)

            db.add(
                AuditLog(
                    event_type="SLA_ESCALATED",
                    actor_role=actor_role,
                    actor_name=actor_name,
                    target_id=comp.complaint_id,
                    details_json=json.dumps(
                        {
                            "department": dept_name,
                            "escalation_level": level_name,
                            "sla_config_version": sla_ver,
                            "sla_deadline": deadline.isoformat(),
                            "detected_at": check_time.isoformat(),
                        }
                    ),
                )
            )
            target_r = "admin" if "L3" in level_name else ("department_manager" if "L2" in level_name else "department_officer")
            create_notification(
                db,
                title=f"{level_name}: {comp.complaint_id}",
                message=f"{dept_name} grievance exceeded deadline.",
                event_type="SLA_ESCALATED",
                complaint_id=comp.complaint_id,
                target_role=target_r,
            )

    db.commit()
    return {
        "checked_at": check_time.isoformat(),
        "evaluated_open_cases": len(open_complaints),
        "new_escalations_created": len(created_ids),
        "already_escalated_skipped": skipped_existing,
        "escalated_complaint_ids": created_ids,
    }
