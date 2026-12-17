"""Inference service wrapper with confidence routing, keyword attribution, playground trace, and outage simulation."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional

import joblib
import numpy as np

from ml.preprocess import detect_language, preprocess_text, redact_pii


class ModelUnavailableError(RuntimeError):
    """Raised when classifier model is unavailable or simulated offline."""


@dataclass
class PredictionResult:
    model_version: str
    model_name: str
    predicted_department: str
    confidence_score: float
    threshold_used: float
    route_decision: str  # "AUTO_ROUTED" or "MANUAL_REVIEW"
    class_scores: dict[str, float]
    top_terms: list[dict[str, Any]]
    detected_language: str = "en"
    matched_spans: list[str] = field(default_factory=list)


class GrievanceClassifierService:
    """Loads the frozen scikit-learn pipeline and executes reproducible routing inference."""

    def __init__(self, artifact_path: Path, fallback_v1_path: Optional[Path] = None) -> None:
        self.artifact_path = artifact_path
        self.fallback_v1_path = fallback_v1_path
        self.simulated_unavailable = False
        self._bundle: dict[str, Any] | None = None
        if artifact_path.exists() or (fallback_v1_path and fallback_v1_path.exists()):
            self.load()

    def load(self, custom_path: Optional[Path] = None) -> None:
        target = custom_path or self.artifact_path
        if not target.exists() and self.fallback_v1_path and self.fallback_v1_path.exists():
            target = self.fallback_v1_path
        if not target.exists():
            raise ModelUnavailableError(f"Model artifact not found at {target}")
        self._bundle = joblib.load(target)
        self.artifact_path = target

    @property
    def is_loaded(self) -> bool:
        return self._bundle is not None

    @property
    def default_threshold(self) -> float:
        if not self._bundle:
            return 0.65
        return float(self._bundle["selected_threshold"])

    @property
    def model_version(self) -> str:
        if not self._bundle:
            return "unavailable"
        return str(self._bundle["model_version"])

    @property
    def model_name(self) -> str:
        if not self._bundle:
            return "unavailable"
        return str(self._bundle["model_name"])

    def _get_word_vectorizer_and_weights(self, pipeline: Any, dept_idx: int) -> tuple[Any, Optional[np.ndarray]]:
        tfidf = pipeline.named_steps.get("tfidf")
        if tfidf is None and "features" in pipeline.named_steps:
            fu = pipeline.named_steps["features"]
            for name, trans in fu.transformer_list:
                if name == "word":
                    tfidf = trans
                    break

        clf = pipeline.named_steps.get("clf")
        if tfidf is None or clf is None:
            return None, None

        weights: Optional[np.ndarray] = None
        if hasattr(clf, "coef_"):
            weights = clf.coef_[dept_idx]
        elif hasattr(clf, "calibrated_classifiers_") and clf.calibrated_classifiers_:
            base_estimators = [
                cc.estimator for cc in clf.calibrated_classifiers_ if hasattr(cc.estimator, "coef_")
            ]
            if base_estimators:
                weights = np.mean([est.coef_[dept_idx] for est in base_estimators], axis=0)

        return tfidf, weights

    def _extract_top_terms(self, clean_text: str, predicted_dept: str, top_k: int = 6) -> list[dict[str, Any]]:
        """Extract mathematically valid word TF-IDF feature contributions for operator transparency."""
        if not self._bundle:
            return []
        pipeline = self._bundle["pipeline"]
        classes = list(pipeline.classes_)
        dept_idx = classes.index(predicted_dept) if predicted_dept in classes else 0
        tfidf, weights = self._get_word_vectorizer_and_weights(pipeline, dept_idx)
        if tfidf is None:
            return []

        vec = tfidf.transform([clean_text])
        feature_names = tfidf.get_feature_names_out()
        nonzero_indices = vec.nonzero()[1]
        if len(nonzero_indices) == 0:
            return []

        scored_terms: list[dict[str, Any]] = []
        for idx in nonzero_indices:
            tfidf_val = float(vec[0, idx])
            # Slice weights strictly to word vectorizer dimensionality
            weight_val = (
                float(weights[idx]) if (weights is not None and idx < len(weights)) else 1.0
            )
            contribution = tfidf_val * weight_val
            scored_terms.append(
                {
                    "term": str(feature_names[idx]),
                    "tfidf": round(tfidf_val, 4),
                    "impact": round(contribution, 4),
                }
            )

        scored_terms.sort(key=lambda item: item["impact"], reverse=True)
        return scored_terms[:top_k]

    def predict(self, raw_text: str, threshold_override: Optional[float] = None) -> PredictionResult:
        if self.simulated_unavailable:
            raise ModelUnavailableError("Classifier service is currently simulated offline.")
        if not self._bundle:
            raise ModelUnavailableError("Classifier model artifact is not loaded.")

        lang = detect_language(raw_text)
        clean = preprocess_text(raw_text)
        if not clean:
            raise ModelUnavailableError("Preprocessed complaint text is empty.")

        pipeline = self._bundle["pipeline"]
        probs = pipeline.predict_proba([clean])[0]
        classes = list(pipeline.classes_)

        class_scores = {
            str(dept): round(float(prob), 4)
            for dept, prob in sorted(zip(classes, probs), key=lambda pair: pair[1], reverse=True)
        }
        best_idx = int(np.argmax(probs))
        predicted_dept = str(classes[best_idx])
        confidence = round(float(probs[best_idx]), 4)

        threshold = float(threshold_override if threshold_override is not None else self.default_threshold)
        route_decision = "AUTO_ROUTED" if confidence >= threshold else "MANUAL_REVIEW"
        top_terms = self._extract_top_terms(clean, predicted_dept)

        raw_lower = raw_text.lower()
        matched_spans = [t["term"] for t in top_terms if t["term"] in raw_lower][:6]

        return PredictionResult(
            model_version=self.model_version,
            model_name=self.model_name,
            predicted_department=predicted_dept,
            confidence_score=confidence,
            threshold_used=round(threshold, 4),
            route_decision=route_decision,
            class_scores=class_scores,
            top_terms=top_terms,
            detected_language=lang,
            matched_spans=matched_spans,
        )

    def predict_playground(self, raw_text: str, threshold_override: Optional[float] = None) -> dict[str, Any]:
        """Return interactive preprocessing pipeline stages + side-by-side predictions from all trained models."""
        redacted, redactions = redact_pii(raw_text)
        lang = detect_language(raw_text)
        clean = preprocess_text(raw_text)
        tokens = clean.split() if clean else []

        primary = self.predict(raw_text, threshold_override=threshold_override)

        comparisons: list[dict[str, Any]] = []
        playground_models: dict[str, Any] = (self._bundle or {}).get("playground_models", {})
        if not playground_models and self._bundle:
            playground_models = {self.model_name: self._bundle["pipeline"]}

        threshold = float(threshold_override if threshold_override is not None else self.default_threshold)
        for m_name, m_pipe in playground_models.items():
            probs = m_pipe.predict_proba([clean])[0]
            classes = list(m_pipe.classes_)
            best_i = int(np.argmax(probs))
            conf = round(float(probs[best_i]), 4)
            comparisons.append(
                {
                    "model_name": m_name,
                    "is_deployed": m_name == self.model_name,
                    "predicted_department": str(classes[best_i]),
                    "confidence": conf,
                    "route_decision": "AUTO_ROUTED" if conf >= threshold else "MANUAL_REVIEW",
                    "top_3": [
                        {"department": str(d), "score": round(float(p), 4)}
                        for d, p in sorted(zip(classes, probs), key=lambda x: x[1], reverse=True)[:3]
                    ],
                }
            )

        return {
            "stages": {
                "original_input": raw_text,
                "pii_redacted": redacted,
                "pii_fields_detected": redactions,
                "detected_language": lang,
                "normalized_text": clean,
                "tokens": tokens[:30],
                "token_count": len(tokens),
            },
            "deployed_prediction": {
                "model_name": primary.model_name,
                "model_version": primary.model_version,
                "predicted_department": primary.predicted_department,
                "confidence_score": primary.confidence_score,
                "threshold_used": primary.threshold_used,
                "route_decision": primary.route_decision,
                "class_scores": primary.class_scores,
                "top_terms": primary.top_terms,
            },
            "model_comparisons": comparisons,
        }
