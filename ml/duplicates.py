"""Semantic + geospatial duplicate complaint detection (Section 12.3).

Combines TF-IDF + LSA semantic cosine similarity, Haversine geographic distance,
department compatibility, and temporal proximity without requiring external paid APIs.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

import numpy as np
from sklearn.decomposition import TruncatedSVD
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from ml.preprocess import preprocess_text


@dataclass
class DuplicateCandidate:
    complaint_id: str
    complaint_pk: int
    summary: str
    department: Optional[str]
    area_or_ward: Optional[str]
    status: str
    created_at: datetime
    support_count: int
    similarity_score: float
    distance_meters: Optional[float]
    matching_reasons: list[str]


def haversine_meters(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371000.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    return 2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def find_similar_complaints(
    query_text: str,
    candidates: list[dict[str, Any]],
    query_lat: Optional[float] = None,
    query_lon: Optional[float] = None,
    query_ward: Optional[str] = None,
    query_department: Optional[str] = None,
    similarity_threshold: float = 0.42,
    max_distance_meters: float = 1200.0,
    window_days: int = 45,
    top_k: int = 5,
) -> list[DuplicateCandidate]:
    """Rank potentially duplicate or nearby related complaints."""
    clean_query = preprocess_text(query_text)
    if not clean_query or not candidates:
        return []

    now = datetime.now(timezone.utc)
    filtered: list[dict[str, Any]] = []
    for c in candidates:
        created = c["created_at"]
        if created.tzinfo is None:
            created = created.replace(tzinfo=timezone.utc)
        if now - created > timedelta(days=window_days):
            continue
        filtered.append(c)

    if not filtered:
        return []

    corpus = [clean_query] + [preprocess_text(c["complaint_text"]) for c in filtered]
    vec = TfidfVectorizer(ngram_range=(1, 2), analyzer="word", sublinear_tf=True)
    tfidf_mat = vec.fit_transform(corpus)

    # Lightweight LSA semantic projection when corpus has enough features/rows
    word_sim = cosine_similarity(tfidf_mat[0:1], tfidf_mat[1:])[0]
    char_vec = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), sublinear_tf=True)
    char_mat = char_vec.fit_transform(corpus)
    char_sim = cosine_similarity(char_mat[0:1], char_mat[1:])[0]

    if tfidf_mat.shape[0] >= 6 and tfidf_mat.shape[1] >= 12:
        n_comp = min(24, tfidf_mat.shape[0] - 1, tfidf_mat.shape[1] - 1)
        if n_comp >= 2:
            svd = TruncatedSVD(n_components=n_comp, random_state=42)
            lsa = svd.fit_transform(tfidf_mat)
            lsa_sim = cosine_similarity(lsa[0:1], lsa[1:])[0]
            text_sim = 0.45 * word_sim + 0.25 * char_sim + 0.30 * np.clip(lsa_sim, 0.0, 1.0)
        else:
            text_sim = 0.60 * word_sim + 0.40 * char_sim
    else:
        text_sim = 0.60 * word_sim + 0.40 * char_sim

    results: list[DuplicateCandidate] = []
    for idx, cand in enumerate(filtered):
        sem_score = float(text_sim[idx])
        reasons: list[str] = []
        bonus = 0.0
        dist_m: Optional[float] = None

        if (
            query_lat is not None
            and query_lon is not None
            and cand.get("latitude") is not None
            and cand.get("longitude") is not None
        ):
            dist_m = haversine_meters(query_lat, query_lon, cand["latitude"], cand["longitude"])
            if dist_m <= 250:
                bonus += 0.14
                reasons.append(f"Reported ~{int(round(dist_m))} metres away")
            elif dist_m <= max_distance_meters:
                bonus += 0.07
                reasons.append(f"Reported ~{int(round(dist_m))} metres away")
            elif dist_m > 3500 and sem_score < 0.72:
                continue

        if query_ward and cand.get("area_or_ward") and query_ward == cand["area_or_ward"]:
            bonus += 0.06
            reasons.append(f"Same area ({query_ward})")

        if query_department and cand.get("department") and query_department == cand["department"]:
            bonus += 0.06
            reasons.append(f"Same department ({query_department})")

        combined_score = min(0.99, round(sem_score + bonus, 4))
        if combined_score < similarity_threshold or sem_score < 0.22:
            continue

        reasons.insert(0, f"{int(round(sem_score * 100))}% text & semantic match")
        summary = cand["complaint_text"]
        if len(summary) > 130:
            summary = summary[:127].rstrip() + "..."

        results.append(
            DuplicateCandidate(
                complaint_id=cand["complaint_id"],
                complaint_pk=cand["id"],
                summary=summary,
                department=cand.get("department"),
                area_or_ward=cand.get("area_or_ward"),
                status=cand["status"],
                created_at=cand["created_at"],
                support_count=cand.get("support_count", 1),
                similarity_score=combined_score,
                distance_meters=round(dist_m, 1) if dist_m is not None else None,
                matching_reasons=reasons,
            )
        )

    results.sort(key=lambda r: r.similarity_score, reverse=True)
    return results[:top_k]
