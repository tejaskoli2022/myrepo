"""End-to-end verification tests covering Appendix F (TC-01 through TC-10) and ML pipeline invariants."""

from __future__ import annotations

import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from backend.database import Base, get_db
from backend.main import app, classifier_service
from backend.models import AuditLog, Complaint, Escalation
from backend.seed import ensure_departments_and_slas
from backend.services import run_sla_overdue_check
from ml.preprocess import preprocess_text, redact_pii, validate_complaint_text

ROOT_DIR = Path(__file__).resolve().parent.parent


@pytest.fixture()
def test_client(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("CIVICFLOW_TEST_LEGACY_HEADERS", "1")
    monkeypatch.setenv("CIVICFLOW_SKIP_STARTUP_SEED", "1")
    db_file = tmp_path / "test_grievance.db"
    test_engine = create_engine(f"sqlite:///{db_file}", connect_args={"check_same_thread": False}, future=True)
    TestingSessionLocal = sessionmaker(bind=test_engine, autoflush=False, autocommit=False, expire_on_commit=False)
    Base.metadata.create_all(bind=test_engine)

    with TestingSessionLocal() as db:
        ensure_departments_and_slas(db)

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    classifier_service.simulated_unavailable = False
    if not classifier_service.is_loaded:
        classifier_service.load()

    with TestClient(app) as client:
        yield client, TestingSessionLocal

    app.dependency_overrides.clear()
    classifier_service.simulated_unavailable = False


def test_preprocessing_and_pii_redaction():
    raw = "Burst pipe near market! Contact 9876543210 or citizen@example.com ASAP."
    redacted, fields = redact_pii(raw)
    assert "9876543210" not in redacted
    assert "citizen@example.com" not in redacted
    assert "phone" in fields and "email" in fields

    clean = preprocess_text("No water supply near bus stop since yesterday!")
    assert "no" in clean.split()
    assert "water" in clean.split()

    ok, msg = validate_complaint_text("   ")
    assert not ok and msg is not None


def test_tc01_high_confidence_auto_routing(test_client):
    client, _ = test_client
    resp = client.post(
        "/api/complaints",
        json={
            "complaint_text": "There is a deep pothole near the primary school entrance causing scooters to skid.",
            "area_or_ward": "Ward 03",
        },
        headers={"X-Role": "citizen", "X-Actor": "citizen-1"},
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["complaint_id"].startswith("GRV-")
    assert data["route_status"] == "Auto-Routed"
    assert data["assigned_department"] == "Roads"
    assert data["status"] == "Routed"
    assert data["latest_routing"]["confidence_score"] >= data["latest_routing"]["threshold_used"]
    assert data["sla_deadline"] is not None


def test_tc02_low_confidence_manual_review(test_client):
    client, _ = test_client
    resp = client.post(
        "/api/complaints",
        json={
            "complaint_text": "Rotting trash pile outside the clinic gate needs urgent removal.",
            "area_or_ward": "Ward 04",
        },
        headers={"X-Role": "citizen"},
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["route_status"] == "Manual Review"
    assert data["assigned_department"] is None
    assert data["status"] == "Received"
    assert data["latest_routing"]["decision"] == "MANUAL_REVIEW"
    assert data["latest_routing"]["confidence_score"] < data["latest_routing"]["threshold_used"]


def test_tc03_empty_and_invalid_text_rejected(test_client):
    client, _ = test_client
    resp_blank = client.post("/api/complaints", json={"complaint_text": "   "})
    assert resp_blank.status_code == 422

    resp_short = client.post("/api/complaints", json={"complaint_text": "12345"})
    assert resp_short.status_code == 422


def test_tc04_model_unavailable_fallback_preserves_complaint(test_client):
    client, _ = test_client
    # Admin toggles simulated outage
    toggle = client.post("/api/admin/model/outage", json={"unavailable": True}, headers={"X-Role": "admin"})
    assert toggle.status_code == 200

    resp = client.post(
        "/api/complaints",
        json={"complaint_text": "Streetlight near bus stand is broken and completely dark."},
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["route_status"] == "Manual Review"
    assert data["status"] == "Received"
    assert data["latest_routing"]["decision"] == "FALLBACK_UNAVAILABLE"

    # Restore model
    client.post("/api/admin/model/outage", json={"unavailable": False}, headers={"X-Role": "admin"})


def test_tc05_human_correction_preserves_both_decisions(test_client):
    client, _ = test_client
    create_resp = client.post(
        "/api/complaints",
        json={"complaint_text": "Rotting trash pile outside the clinic gate needs urgent removal."},
    )
    cid = create_resp.json()["complaint_id"]
    initial_pred = create_resp.json()["latest_routing"]["predicted_department"]

    # Override without reason -> 422
    bad_override = client.post(
        f"/api/complaints/{cid}/review",
        json={"department_name": "Public Health", "action": "OVERRIDE", "reason": ""},
        headers={"X-Role": "operator", "X-Actor": "op-1"},
    )
    assert bad_override.status_code == 422

    # Valid override to Public Health
    review_resp = client.post(
        f"/api/complaints/{cid}/review",
        json={
            "department_name": "Public Health",
            "action": "OVERRIDE",
            "reason": "Bio-waste outside primary clinic falls under Public Health.",
        },
        headers={"X-Role": "operator", "X-Actor": "op-1"},
    )
    assert review_resp.status_code == 200
    reviewed = review_resp.json()
    assert reviewed["assigned_department"] == "Public Health"
    assert reviewed["route_status"] == "Human-Reviewed"
    assert reviewed["status"] == "Routed"
    assert len(reviewed["routing_decisions"]) == 2
    assert reviewed["routing_decisions"][0]["predicted_department"] == initial_pred
    assert reviewed["routing_decisions"][1]["decision"] == "HUMAN_OVERRIDDEN"
    assert reviewed["routing_decisions"][1]["assigned_department"] == "Public Health"


def test_tc06_tc07_tc08_tc10_sla_escalation_and_idempotency(test_client):
    client, SessionMaker = test_client
    create_resp = client.post(
        "/api/complaints",
        json={"complaint_text": "Tap water has not reached our lane since yesterday morning."},
    )
    cid = create_resp.json()["complaint_id"]
    assert create_resp.json()["assigned_department"] == "Water Supply"

    # TC-06: Before deadline -> no escalation
    with SessionMaker() as db:
        before = run_sla_overdue_check(db, now=datetime.now(timezone.utc) + timedelta(hours=2))
        assert before["new_escalations_created"] == 0

    # TC-07: Past deadline (+48h > 24h Water Supply SLA) -> exactly one escalation
    with SessionMaker() as db:
        after = run_sla_overdue_check(db, now=datetime.now(timezone.utc) + timedelta(hours=48))
        assert after["new_escalations_created"] == 1
        assert cid in after["escalated_complaint_ids"]

    # TC-08: Scheduler retry -> idempotent, zero duplicate events
    with SessionMaker() as db:
        retry = run_sla_overdue_check(db, now=datetime.now(timezone.utc) + timedelta(hours=50))
        assert retry["new_escalations_created"] == 0
        assert retry["already_escalated_skipped"] == 1
        comp = db.scalar(select(Complaint).where(Complaint.complaint_id == cid))
        esc_count = len(db.scalars(select(Escalation).where(Escalation.complaint_pk == comp.id)).all())
        assert esc_count == 1

    # TC-10: Resolved case -> scheduler scans closed case and creates no new escalation
    create_closed = client.post(
        "/api/complaints",
        json={"complaint_text": "Transformer sparks near bus stand creating danger."},
    )
    closed_cid = create_closed.json()["complaint_id"]
    client.post(
        f"/api/complaints/{closed_cid}/status",
        json={"new_status": "In Progress", "note": "Team dispatched."},
        headers={"X-Role": "department_staff", "X-Actor": "elec-1"},
    )
    client.post(
        f"/api/complaints/{closed_cid}/status",
        json={"new_status": "Resolved", "note": "Fuse and transformer repaired."},
        headers={"X-Role": "department_staff", "X-Actor": "elec-1"},
    )
    with SessionMaker() as db:
        closed_check = run_sla_overdue_check(db, now=datetime.now(timezone.utc) + timedelta(hours=200))
        assert closed_cid not in closed_check["escalated_complaint_ids"]


def test_tc09_unauthorized_action_denied_and_logged(test_client):
    client, SessionMaker = test_client
    resp = client.post(
        "/api/admin/sla/run-check",
        json={"offset_hours": 10},
        headers={"X-Role": "citizen", "X-Actor": "malicious-citizen"},
    )
    assert resp.status_code == 403

    with SessionMaker() as db:
        denied = db.scalar(select(AuditLog).where(AuditLog.event_type == "ACCESS_DENIED"))
        assert denied is not None
        assert denied.actor_role == "citizen"
        assert denied.actor_name == "malicious-citizen"


def test_citizen_tracking_and_evaluation_endpoints(test_client):
    client, _ = test_client
    created = client.post(
        "/api/complaints",
        json={"complaint_text": "Community garbage bin overflowing beside Ward 07 market."},
    ).json()
    cid = created["complaint_id"]

    track = client.get(f"/api/complaints/{cid}/track")
    assert track.status_code == 200
    t_data = track.json()
    assert t_data["complaint_id"] == cid
    assert t_data["status"] == "Routed"
    assert len(t_data["status_timeline"]) >= 2

    eval_resp = client.get("/api/evaluation/report")
    assert eval_resp.status_code == 200
    report = eval_resp.json()
    assert len(report["model_comparison"]) == 4
    assert len(report["selected_model_per_department"]) == 7
