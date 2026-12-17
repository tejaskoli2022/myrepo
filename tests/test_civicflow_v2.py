"""Comprehensive v2 backend + ML test suite for CivicFlow."""

from __future__ import annotations

import io
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.database import Base, get_db
from backend.main import app, classifier_service
from backend.seed import ensure_departments_and_slas
from backend.services import run_sla_overdue_check
from backend.services_v2.demo_seed_v2 import ensure_demo_users_and_models
from ml.duplicates import find_similar_complaints
from ml.multi_issue import detect_multi_issues
from ml.preprocess import detect_language, redact_pii
from ml.severity import assess_priority


@pytest.fixture()
def v2_client(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("CIVICFLOW_SKIP_STARTUP_SEED", "1")
    monkeypatch.delenv("CIVICFLOW_TEST_LEGACY_HEADERS", raising=False)

    db_file = tmp_path / "civicflow_v2_test.db"
    test_engine = create_engine(f"sqlite:///{db_file}", connect_args={"check_same_thread": False}, future=True)
    TestingSessionLocal = sessionmaker(bind=test_engine, autoflush=False, autocommit=False, expire_on_commit=False)
    Base.metadata.create_all(bind=test_engine)

    with TestingSessionLocal() as db:
        ensure_departments_and_slas(db)
        ensure_demo_users_and_models(db)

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


def test_real_auth_csrf_and_zero_trust_rbac(v2_client):
    client, _ = v2_client

    # Sending X-Role: admin without a real session cookie MUST be rejected (401)!
    spoof = client.get("/api/admin/dashboard", headers={"X-Role": "admin"})
    assert spoof.status_code == 401

    # Citizen registration sets HttpOnly cookie + returns CSRF token
    reg = client.post(
        "/api/auth/register",
        json={"email": "new.citizen@test.local", "full_name": "Rohan Joshi", "password": "StrongPassword!123"},
    )
    assert reg.status_code == 201
    reg_data = reg.json()
    assert reg_data["user"]["role"] == "citizen"
    csrf = reg_data["csrf_token"]

    # Citizen cannot access admin dashboard (403 Forbidden)
    denied = client.get("/api/admin/dashboard")
    assert denied.status_code == 403

    # Cookie-authenticated POST without CSRF token is rejected (403)
    no_csrf = client.post(
        "/api/complaints",
        json={"complaint_text": "Deep pothole near Dadar railway station causing traffic jam."},
    )
    assert no_csrf.status_code == 403

    # Cookie-authenticated POST with valid CSRF succeeds
    ok_submit = client.post(
        "/api/complaints",
        json={"complaint_text": "Deep pothole near Dadar railway station causing traffic jam."},
        headers={"X-CSRF-Token": csrf},
    )
    assert ok_submit.status_code == 201
    assert ok_submit.json()["complaint_id"].startswith("GRV-")

    # Citizen's own complaint appears in /api/citizen/my-complaints
    mine = client.get("/api/citizen/my-complaints")
    assert mine.status_code == 200
    assert len(mine.json()) == 1

    # Logout revokes session
    out = client.post("/api/auth/logout", headers={"X-CSRF-Token": csrf})
    assert out.status_code == 200
    assert client.get("/api/auth/me").json()["authenticated"] is False


def test_admin_login_kanban_pdf_attachments_and_reopen(v2_client):
    client, SessionMaker = v2_client

    # Login as seeded admin
    login = client.post(
        "/api/auth/login",
        json={"email": "admin@civicflow.demo", "password": "AdminDemo!2026"},
    )
    assert login.status_code == 200
    csrf = login.json()["csrf_token"]

    # Submit a complaint with coordinates
    comp = client.post(
        "/api/complaints",
        json={
            "complaint_text": "Uncovered manhole outside Bandra station creating serious hazard.",
            "area_or_ward": "Ward 04",
            "latitude": 19.0596,
            "longitude": 72.8295,
        },
        headers={"X-CSRF-Token": csrf},
    )
    assert comp.status_code == 201
    cid = comp.json()["complaint_id"]
    assert comp.json()["priority"] == "Critical"

    # Upload a valid PNG image (verified + EXIF stripped)
    buf = io.BytesIO()
    Image.new("RGB", (64, 64), color=(20, 80, 140)).save(buf, format="PNG")
    buf.seek(0)
    att = client.post(
        f"/api/complaints/{cid}/attachments",
        files={"file": ("site.png", buf, "image/png")},
        data={"attachment_kind": "evidence", "description": "Open manhole photo"},
        headers={"X-CSRF-Token": csrf},
    )
    assert att.status_code == 201
    stored_url = att.json()["url"]
    assert client.get(stored_url).status_code == 200

    # Invalid file extension rejected
    bad_att = client.post(
        f"/api/complaints/{cid}/attachments",
        files={"file": ("malware.exe", io.BytesIO(b"notanimage"), "application/octet-stream")},
        headers={"X-CSRF-Token": csrf},
    )
    assert bad_att.status_code == 422

    # Move Kanban stage -> In Progress -> Resolved
    mv1 = client.post(
        f"/api/complaints/{cid}/kanban",
        json={"kanban_stage": "In Progress", "reason": "Crew dispatched."},
        headers={"X-CSRF-Token": csrf},
    )
    assert mv1.status_code == 200
    assert mv1.json()["kanban_stage"] == "In Progress"

    res_ev = client.post(
        f"/api/complaints/{cid}/resolve-evidence",
        json={"action_taken": "Installed heavy-duty RCC manhole cover.", "resolution_summary": "Hazard sealed."},
        headers={"X-CSRF-Token": csrf},
    )
    assert res_ev.status_code == 201
    assert res_ev.json()["status"] == "Resolved"

    # Download PDF receipt & QR PNG
    pdf = client.get(f"/api/complaints/{cid}/receipt.pdf")
    assert pdf.status_code == 200 and pdf.content[:4] == b"%PDF"
    qr = client.get(f"/api/complaints/{cid}/qr")
    assert qr.status_code == 200 and qr.headers["content-type"] == "image/png"

    # Citizen reopens resolved complaint with reason
    reopen = client.post(
        f"/api/complaints/{cid}/feedback",
        json={"rating": 2, "confirmed_resolved": False, "reopen_requested": True, "reopen_reason": "Cover is loose again."},
        headers={"X-CSRF-Token": csrf},
    )
    assert reopen.status_code == 201
    assert reopen.json()["reopened"] is True
    assert reopen.json()["complaint_status"] == "In Progress"

    # Dashboard & geospatial endpoints return live data
    dash = client.get("/api/admin/dashboard?days=90")
    assert dash.status_code == 200
    assert dash.json()["kpis"]["total_complaints"] >= 1
    geo = client.get("/api/admin/geospatial")
    assert geo.status_code == 200
    assert len(geo.json()["markers"]) >= 1

    # Multi-level SLA check runs cleanly
    with SessionMaker() as db:
        sla_res = run_sla_overdue_check(db, now=datetime.now(timezone.utc) + timedelta(hours=120))
        assert sla_res["new_escalations_created"] >= 1


def test_ml_v2_multilingual_severity_duplicates_and_pii():
    # PII false-positive & true-positive guards
    redacted, fields = redact_pii("Ward 04 case GRV-2026-0001 call 9876543210 PAN ABCDE1234F")
    assert "Ward 04" in redacted
    assert "GRV-2026-0001" in redacted
    assert "9876543210" not in redacted
    assert "ABCDE1234F" not in redacted
    assert "phone" in fields and "pan_id" in fields

    # Language detection
    assert detect_language("Kal se hamare area mein paani nahi aa raha hai.") == "hinglish"
    assert detect_language("आमच्या परिसरात कचरा उचलला जात नाही.") == "mr"
    assert detect_language("हमारे मोहल्ले में कल से पीने का पानी नहीं आ रहा है।") == "hi"
    assert detect_language("Deep pothole near primary school gate.") == "en"

    # Severity must NOT inflate just from "URGENT" / ALL CAPS
    noisy_low = assess_priority("URGENT PLEASE HELP!!! Broken bench in garden!!!")
    assert noisy_low.priority in {"Low", "Medium"}
    safety_crit = assess_priority("Exposed live wire and sparking transformer near school gate.")
    assert safety_crit.priority == "Critical"

    # Multi-issue detection
    if not classifier_service.is_loaded:
        classifier_service.load()
    subs = detect_multi_issues(
        "The streetlight pole is completely dark at night and sewage water is overflowing from the blocked drain.",
        classifier_service,
        min_clause_confidence=0.45,
    )
    assert len(subs) >= 2

    # Duplicate detection with geospatial proximity
    cands = [
        {
            "id": 1,
            "complaint_id": "GRV-2026-0001",
            "complaint_text": "There is a large pothole near the railway station road.",
            "department": "Roads",
            "area_or_ward": "Ward 03",
            "latitude": 19.0178,
            "longitude": 72.8478,
            "status": "Routed",
            "created_at": datetime.now(timezone.utc) - timedelta(days=2),
            "support_count": 3,
        }
    ]
    dups = find_similar_complaints(
        "The road outside the railway station has a deep pothole.",
        cands,
        query_lat=19.0185,
        query_lon=72.8482,
        query_ward="Ward 03",
        query_department="Roads",
    )
    assert len(dups) == 1
    assert dups[0].similarity_score >= 0.45
