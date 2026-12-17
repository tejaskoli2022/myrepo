"""Multi-issue civic complaint detection (Section 12.5).

Splits compound citizen grievances into clauses and evaluates whether distinct
departments are reliably implicated so parent/child sub-cases can be created.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ml.classifier import GrievanceClassifierService

CLAUSE_SPLIT_RE = re.compile(r"(?:\band\b|\balso\b|[.;\n]|,|अथवा|आणि|और)", re.IGNORECASE)


@dataclass
class SubIssueCandidate:
    clause_text: str
    department: str
    confidence: float


def detect_multi_issues(
    text: str,
    classifier: "GrievanceClassifierService",
    min_clause_confidence: float = 0.58,
) -> list[SubIssueCandidate]:
    """Identify distinct civic issues across clauses when confidence is strong."""
    raw_clauses = [c.strip() for c in CLAUSE_SPLIT_RE.split(text) if len(c.strip()) >= 14]
    if len(raw_clauses) < 2:
        return []

    by_dept: dict[str, SubIssueCandidate] = {}
    for clause in raw_clauses[:5]:
        try:
            pred = classifier.predict(clause)
        except Exception:
            continue
        if pred.confidence_score >= min_clause_confidence and pred.predicted_department != "Others":
            existing = by_dept.get(pred.predicted_department)
            if existing is None or pred.confidence_score > existing.confidence:
                by_dept[pred.predicted_department] = SubIssueCandidate(
                    clause_text=clause,
                    department=pred.predicted_department,
                    confidence=pred.confidence_score,
                )

    if len(by_dept) < 2:
        return []

    return sorted(by_dept.values(), key=lambda c: c.confidence, reverse=True)
