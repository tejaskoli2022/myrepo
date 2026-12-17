"""Intelligent severity/priority assessment (Section 12.4).

Evaluates objective public-safety hazards, duration cues, vulnerable-site proximity,
and affected-resident counts rather than emotional punctuation or "URGENT" keywords.
"""

from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass
class SeverityAssessment:
    priority: str  # Critical, High, Medium, Low
    score: int
    reasons: list[str]
    is_safety_hazard: bool
    emergency_guidance: str | None


CRITICAL_HAZARD_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"\b(live wire|snapped wire|exposed.*cable|electric shock|electrocution)\b", re.I), "Exposed or snapped electrical conductor hazard"),
    (re.compile(r"\b(transformer.*spark|sparking.*transformer|emitting smoke|fire hazard|short circuit)\b", re.I), "Active electrical sparking or fire risk"),
    (re.compile(r"\b(open manhole|uncovered manhole|missing manhole|sinkhole)\b", re.I), "Open manhole or road collapse fall hazard"),
    (re.compile(r"\b(contaminated.*water|sewage.*drinking|foul[- ]smelling water|worms in water|sewage.*tap)\b", re.I), "Potential drinking-water contamination"),
    (re.compile(r"\b(dengue|malaria|rabies|dog bite|biomedical waste|used syringes|food poisoning|vomiting)\b", re.I), "Immediate public health / disease outbreak risk"),
    (re.compile(r"\b(flooding|knee[- ]deep|submerged|ambulance.*blocked)\b", re.I), "Severe flooding or emergency-access obstruction"),
]

HIGH_RISK_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"\b(no water|no drinking water|zero water|pipeline.*burst|burst.*pipe|water.*cut)\b", re.I), "Essential drinking-water service disruption"),
    (re.compile(r"\b(sewer backflow|sewage overflow|overflowing.*drain|blocked.*drain|clogged.*sewer)\b", re.I), "Active sewage or drainage overflow"),
    (re.compile(r"\b(streetlight.*off|pitch dark|power cut|voltage fluctuation|pole leaning)\b", re.I), "Public lighting or power infrastructure failure"),
    (re.compile(r"\b(deep pothole|craters?|washed away|damaged.*speed breaker|skid)\b", re.I), "Road surface hazard risking vehicle accidents"),
    (re.compile(r"\b(dead.*animal|carcass|no.*medicine|expired medicine)\b", re.I), "Sanitation biohazard or essential medicine shortage"),
]

VULNERABLE_SITE_RE = re.compile(
    r"\b(school|college|hospital|clinic|dispensary|primary health|children|elderly|senior citizens|anganwadi)\b",
    re.I,
)
CHRONIC_DURATION_RE = re.compile(
    r"\b(week|weeks|month|months|several days|many days|past (three|four|five|six|seven|\d+) days|dino se|mahine)\b",
    re.I,
)


def assess_priority(text: str, support_count: int = 1) -> SeverityAssessment:
    """Assess priority level objectively without weighting emotional exclamation or 'URGENT'."""
    reasons: list[str] = []
    score = 0
    is_safety_hazard = False

    for pat, desc in CRITICAL_HAZARD_PATTERNS:
        if pat.search(text):
            score += 4
            is_safety_hazard = True
            reasons.append(desc)

    for pat, desc in HIGH_RISK_PATTERNS:
        if pat.search(text):
            score += 2
            reasons.append(desc)

    if VULNERABLE_SITE_RE.search(text):
        score += 2
        reasons.append("Near sensitive site or vulnerable population (school/hospital/children)")

    if CHRONIC_DURATION_RE.search(text):
        score += 1
        reasons.append("Multi-day or prolonged service disruption")

    if support_count >= 5:
        score += 2
        reasons.append(f"Confirmed by {support_count} affected residents")
    elif support_count >= 3:
        score += 1
        reasons.append(f"Multiple affected residents ({support_count})")

    if score >= 4 or (is_safety_hazard and score >= 4):
        priority = "Critical"
    elif score >= 2:
        priority = "High"
    elif score >= 1:
        priority = "Medium"
    else:
        priority = "Low"
        if not reasons:
            reasons.append("Standard civic maintenance issue without acute safety indicators")

    emergency_guidance = None
    if priority == "Critical":
        emergency_guidance = (
            "Safety-sensitive indicators detected. Note: CivicFlow is an academic demonstration "
            "portal and not an emergency dispatch service. For immediate life/fire/medical emergencies, "
            "contact local emergency services (112)."
        )

    return SeverityAssessment(
        priority=priority,
        score=score,
        reasons=reasons[:4],
        is_safety_hazard=is_safety_hazard,
        emergency_guidance=emergency_guidance,
    )
