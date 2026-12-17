"""Pydantic request and response schemas for CivicFlow API."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, Field


class ComplaintSubmitRequest(BaseModel):
    complaint_text: str = Field(..., description="Free-text civic grievance description")
    area_or_ward: Optional[str] = Field(default=None, max_length=64)
    address_text: Optional[str] = Field(default=None, max_length=255)
    latitude: Optional[float] = Field(default=None)
    longitude: Optional[float] = Field(default=None)
    source_channel: str = Field(default="Web Portal", max_length=40)
    is_public: bool = Field(default=True)


class ReviewDecisionRequest(BaseModel):
    department_name: str = Field(..., description="Confirmed or corrected department name")
    action: str = Field(default="CONFIRM", description="CONFIRM or OVERRIDE")
    reason: str = Field(default="", max_length=500)
    override_category: Optional[str] = Field(default=None, max_length=64)


class StatusUpdateRequest(BaseModel):
    new_status: str = Field(..., description="Target status: Received, Routed, In Progress, Resolved")
    note: str = Field(default="", max_length=500)
    reassign_department: Optional[str] = Field(default=None)
    kanban_stage: Optional[str] = Field(default=None)


class SLAUpdateRequest(BaseModel):
    department_name: str
    acknowledgment_hours: int = Field(..., ge=1, le=720)
    resolution_hours: int = Field(..., ge=1, le=2160)
    triage_hours: int = Field(default=6, ge=1, le=72)
    working_hours_only: bool = Field(default=False)


class SLACheckRequest(BaseModel):
    offset_hours: float = Field(default=0.0, ge=0.0, le=2160.0)


class ModelOutageToggleRequest(BaseModel):
    unavailable: bool


class RegisterRequest(BaseModel):
    email: str = Field(..., min_length=5, max_length=160)
    full_name: str = Field(..., min_length=2, max_length=120)
    password: str = Field(..., min_length=8, max_length=128)


class LoginRequest(BaseModel):
    email: str
    password: str


class DemoLoginRequest(BaseModel):
    email: str


class RoutingDecisionOut(BaseModel):
    id: int
    model_version: str
    predicted_department: Optional[str]
    assigned_department: Optional[str]
    confidence_score: Optional[float]
    class_scores: dict[str, float]
    top_terms: list[dict[str, Any]]
    threshold_used: Optional[float]
    decision: str
    actor_role: str
    actor_name: str
    reason: Optional[str]
    override_category: Optional[str] = None
    created_at: datetime


class StatusHistoryOut(BaseModel):
    id: int
    old_status: Optional[str]
    new_status: str
    actor_role: str
    actor_name: str
    note: Optional[str]
    created_at: datetime


class EscalationOut(BaseModel):
    id: int
    complaint_id: str
    department_name: str
    sla_config_version: int
    sla_deadline: datetime
    detected_at: datetime
    escalation_level: str
    status: str
    note: Optional[str]


class ComplaintDetailOut(BaseModel):
    complaint_id: str
    tracking_token: Optional[str] = None
    complaint_text: str
    pii_redacted_fields: list[str]
    area_or_ward: Optional[str]
    address_text: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    source_channel: str
    detected_language: str = "en"
    status: str
    kanban_stage: str = "Newly Assigned"
    route_status: str
    priority: str = "Medium"
    priority_reason: Optional[str] = None
    assigned_department: Optional[str]
    assigned_officer: Optional[str] = None
    assigned_officer_id: Optional[int] = None
    parent_complaint_id: Optional[int] = None
    sla_config_version: Optional[int]
    triage_deadline: Optional[datetime] = None
    sla_deadline: Optional[datetime]
    sla_summary: dict[str, Any] = {}
    support_count: int = 1
    is_escalated: bool
    is_demo: bool = False
    created_at: datetime
    updated_at: datetime
    resolved_at: Optional[datetime]
    latest_routing: Optional[RoutingDecisionOut]
    routing_decisions: list[RoutingDecisionOut]
    status_history: list[StatusHistoryOut]
    escalations: list[EscalationOut]
    attachments: list[dict[str, Any]] = []


class CitizenTrackingOut(BaseModel):
    complaint_id: str
    tracking_token: Optional[str] = None
    complaint_text: str
    area_or_ward: Optional[str]
    address_text: Optional[str] = None
    detected_language: str = "en"
    status: str
    kanban_stage: str = "Newly Assigned"
    route_status: str
    priority: str = "Medium"
    assigned_department: Optional[str]
    assigned_officer: Optional[str] = None
    triage_deadline: Optional[datetime] = None
    sla_deadline: Optional[datetime]
    sla_summary: dict[str, Any] = {}
    is_escalated: bool
    support_count: int = 1
    created_at: datetime
    updated_at: datetime
    resolved_at: Optional[datetime]
    status_meanings: dict[str, str]
    status_timeline: list[dict[str, Any]]
    public_updates: list[dict[str, Any]] = []
    attachments: list[dict[str, Any]] = []
    resolution_evidences: list[dict[str, Any]] = []
    feedbacks: list[dict[str, Any]] = []
