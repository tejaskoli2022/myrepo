"""Train, calibrate, and evaluate multi-class grievance routing models.

Implements Chapter 2 & 3 methodology and Appendix E.1 / E.4:
1. Stratified 70/15/15 train/validation/test split (fixed seed=42)
2. TF-IDF fitted strictly on training data (no leakage)
3. Model comparison: Majority Baseline, MultinomialNB, LogisticRegression, Calibrated LinearSVC
4. Validation-only threshold selection (Coverage vs Selective Risk trade-off)
5. Single frozen held-out test evaluation + confusion matrix + per-department metrics
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.calibration import CalibratedClassifierCV
from sklearn.dummy import DummyClassifier
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
    log_loss,
    precision_score,
    recall_score,
)
from sklearn.model_selection import train_test_split
from sklearn.naive_bayes import MultinomialNB
from sklearn.pipeline import Pipeline
from sklearn.svm import LinearSVC

from ml.build_dataset import DEPARTMENTS, generate_dataset
from ml.preprocess import preprocess_text

MODEL_VERSION = "grievance-tfidf-v1.0.0"
THRESHOLDS = [0.40, 0.45, 0.50, 0.55, 0.60, 0.65, 0.70, 0.75, 0.80, 0.85]


def compute_threshold_metrics(
    y_true: np.ndarray,
    probs: np.ndarray,
    classes: list[str],
    thresholds: list[float],
) -> list[dict[str, Any]]:
    """Compute Coverage, Review Share, and Selective Risk at candidate thresholds."""
    max_probs = probs.max(axis=1)
    pred_indices = probs.argmax(axis=1)
    pred_labels = np.array([classes[i] for i in pred_indices])

    rows: list[dict[str, Any]] = []
    n_total = len(y_true)
    for tau in thresholds:
        auto_mask = max_probs >= tau
        n_auto = int(auto_mask.sum())
        n_review = n_total - n_auto
        coverage = n_auto / n_total if n_total else 0.0
        review_share = n_review / n_total if n_total else 0.0

        if n_auto == 0:
            selective_risk: float | None = None
            auto_accuracy: float | None = None
            n_auto_errors = 0
        else:
            n_auto_errors = int((pred_labels[auto_mask] != y_true[auto_mask]).sum())
            selective_risk = n_auto_errors / n_auto
            auto_accuracy = 1.0 - selective_risk

        rows.append(
            {
                "threshold": round(tau, 2),
                "total_evaluated": n_total,
                "auto_routed_count": n_auto,
                "manual_review_count": n_review,
                "coverage": round(coverage, 4),
                "review_share": round(review_share, 4),
                "auto_routed_errors": n_auto_errors,
                "selective_risk": round(selective_risk, 4) if selective_risk is not None else None,
                "auto_accuracy": round(auto_accuracy, 4) if auto_accuracy is not None else None,
            }
        )
    return rows


def select_validation_threshold(val_sweep: list[dict[str, Any]]) -> tuple[float, str]:
    """Select confidence threshold from validation sweep only.

    Policy: Choose the lowest threshold with selective_risk <= 0.04 and coverage >= 0.75,
    or fallback to maximizing (coverage - 2 * selective_risk) among valid candidates.
    """
    eligible = [
        row for row in val_sweep
        if row["selective_risk"] is not None
        and row["coverage"] >= 0.80
        and row["selective_risk"] <= 0.01
    ]
    if eligible:
        # Pick highest coverage (lowest threshold) within strict selective-risk budget <= 1.0%
        chosen = max(eligible, key=lambda r: (r["coverage"], -r["threshold"]))
        return float(chosen["threshold"]), (
            "Lowest threshold achieving validation selective risk <= 1.0% "
            "while maintaining >= 80% automatic routing coverage."
        )

    valid = [r for r in val_sweep if r["selective_risk"] is not None and r["coverage"] >= 0.40]
    if valid:
        chosen = max(valid, key=lambda r: r["coverage"] - 2.0 * float(r["selective_risk"]))
        return float(chosen["threshold"]), "Validation utility maximization (coverage - 2 * selective_risk)."
    return 0.65, "Default safety threshold fallback."


def build_candidate_pipelines(seed: int = 42) -> dict[str, Pipeline]:
    """Construct baseline and calibrated candidate pipelines."""
    tfidf_params = {
        "ngram_range": (1, 2),
        "min_df": 2,
        "max_df": 0.95,
        "sublinear_tf": True,
    }

    return {
        "Majority-Label Baseline": Pipeline(
            [
                ("tfidf", TfidfVectorizer(**tfidf_params)),
                ("clf", DummyClassifier(strategy="most_frequent")),
            ]
        ),
        "TF-IDF + Multinomial Naive Bayes": Pipeline(
            [
                ("tfidf", TfidfVectorizer(**tfidf_params)),
                ("clf", MultinomialNB(alpha=0.5)),
            ]
        ),
        "TF-IDF + Logistic Regression": Pipeline(
            [
                ("tfidf", TfidfVectorizer(**tfidf_params)),
                (
                    "clf",
                    LogisticRegression(
                        max_iter=1000,
                        alpha=0.5,
                        class_weight="balanced",
                        random_state=seed,
                    ),
                ),
            ]
        ),
        "TF-IDF + Calibrated Linear SVM": Pipeline(
            [
                ("tfidf", TfidfVectorizer(**tfidf_params)),
                (
                    "clf",
                    CalibratedClassifierCV(
                        estimator=LinearSVC(C=1.0, class_weight="balanced", random_state=seed),
                        cv=5,
                        method="sigmoid",
                    ),
                ),
            ]
        ),
    }


def evaluate_split(
    pipeline: Pipeline,
    texts: pd.Series,
    y_true: np.ndarray,
    labels: list[str],
) -> dict[str, Any]:
    """Compute overall, macro, and per-department metrics on a split."""
    y_pred = pipeline.predict(texts)
    probs = pipeline.predict_proba(texts)
    classes = list(pipeline.classes_)

    # Reorder probabilities to match canonical DEPARTMENTS order if all classes exist
    if set(classes) == set(labels):
        col_idx = [classes.index(lbl) for lbl in labels]
        probs_ordered = probs[:, col_idx]
        ordered_classes = labels
    else:
        probs_ordered = probs
        ordered_classes = classes

    report_dict = classification_report(
        y_true,
        y_pred,
        labels=labels,
        output_dict=True,
        zero_division=0,
    )
    cm = confusion_matrix(y_true, y_pred, labels=labels)

    per_department = [
        {
            "department": dept,
            "precision": round(float(report_dict[dept]["precision"]), 4),
            "recall": round(float(report_dict[dept]["recall"]), 4),
            "f1": round(float(report_dict[dept]["f1-score"]), 4),
            "support": int(report_dict[dept]["support"]),
        }
        for dept in labels
    ]

    try:
        loss_val = round(float(log_loss(y_true, probs, labels=classes)), 4)
    except ValueError:
        loss_val = None

    return {
        "accuracy": round(float(accuracy_score(y_true, y_pred)), 4),
        "macro_precision": round(float(precision_score(y_true, y_pred, labels=labels, average="macro", zero_division=0)), 4),
        "macro_recall": round(float(recall_score(y_true, y_pred, labels=labels, average="macro", zero_division=0)), 4),
        "macro_f1": round(float(f1_score(y_true, y_pred, labels=labels, average="macro", zero_division=0)), 4),
        "weighted_f1": round(float(f1_score(y_true, y_pred, labels=labels, average="weighted", zero_division=0)), 4),
        "log_loss": loss_val,
        "support": int(len(y_true)),
        "per_department": per_department,
        "confusion_matrix": cm.tolist(),
        "probs": probs_ordered,
        "y_pred": y_pred,
        "classes": ordered_classes,
    }


def train_and_evaluate(root_dir: Path, seed: int = 42) -> dict[str, Any]:
    data_dir = root_dir / "data"
    artifacts_dir = root_dir / "ml" / "artifacts"
    artifacts_dir.mkdir(parents=True, exist_ok=True)

    csv_path = data_dir / "grievances_dataset.csv"
    card_path = data_dir / "dataset_card.json"
    if not csv_path.exists():
        generate_dataset(data_dir, seed=seed)

    df = pd.read_csv(csv_path)
    df["clean_text"] = df["complaint_text"].astype(str).map(preprocess_text)
    df = df[df["clean_text"].str.len() > 0].drop_duplicates(subset=["clean_text"]).reset_index(drop=True)

    # 70% train, 15% val, 15% test stratified
    train_df, temp_df = train_test_split(
        df,
        test_size=0.30,
        stratify=df["department_label"],
        random_state=seed,
    )
    val_df, test_df = train_test_split(
        temp_df,
        test_size=0.50,
        stratify=temp_df["department_label"],
        random_state=seed,
    )

    candidates = build_candidate_pipelines(seed=seed)
    val_results: dict[str, dict[str, Any]] = {}
    test_results: dict[str, dict[str, Any]] = {}

    for name, pipeline in candidates.items():
        pipeline.fit(train_df["clean_text"], train_df["department_label"].to_numpy())
        val_results[name] = evaluate_split(pipeline, val_df["clean_text"], val_df["department_label"].to_numpy(), DEPARTMENTS)
        test_results[name] = evaluate_split(pipeline, test_df["clean_text"], test_df["department_label"].to_numpy(), DEPARTMENTS)

    # Select best trainable model on validation Macro-F1 (excluding Majority Baseline)
    trainable_names = [n for n in candidates if n != "Majority-Label Baseline"]
    best_model_name = max(
        trainable_names,
        key=lambda n: (val_results[n]["macro_f1"], -(val_results[n]["log_loss"] or 999.0)),
    )
    best_pipeline = candidates[best_model_name]

    # Validation threshold sweep (never tune threshold on held-out test set)
    val_probs = val_results[best_model_name]["probs"]
    val_classes = val_results[best_model_name]["classes"]
    val_sweep = compute_threshold_metrics(
        val_df["department_label"].to_numpy(),
        val_probs,
        val_classes,
        THRESHOLDS,
    )
    selected_threshold, threshold_policy = select_validation_threshold(val_sweep)

    # Evaluate selected threshold once on held-out test set
    test_probs = test_results[best_model_name]["probs"]
    test_classes = test_results[best_model_name]["classes"]
    test_sweep = compute_threshold_metrics(
        test_df["department_label"].to_numpy(),
        test_probs,
        test_classes,
        THRESHOLDS,
    )
    selected_test_point = next(
        (r for r in test_sweep if r["threshold"] == round(selected_threshold, 2)),
        test_sweep[0],
    )

    # Collect illustrative held-out examples (auto-routed, low-confidence review, misclassified)
    max_probs = test_probs.max(axis=1)
    pred_idx = test_probs.argmax(axis=1)
    test_records = test_df.reset_index(drop=True)
    example_cases: list[dict[str, Any]] = []
    for i in range(len(test_records)):
        conf = float(max_probs[i])
        pred_lbl = test_classes[int(pred_idx[i])]
        true_lbl = str(test_records.loc[i, "department_label"])
        example_cases.append(
            {
                "complaint_id": str(test_records.loc[i, "complaint_id"]),
                "complaint_text": str(test_records.loc[i, "complaint_text"]),
                "true_department": true_lbl,
                "predicted_department": pred_lbl,
                "confidence": round(conf, 4),
                "routed_to": pred_lbl if conf >= selected_threshold else "Manual Review",
                "correct_prediction": pred_lbl == true_lbl,
            }
        )

    low_conf_examples = sorted(
        [e for e in example_cases if e["confidence"] < selected_threshold],
        key=lambda x: x["confidence"],
    )[:6]
    high_conf_examples = sorted(
        [e for e in example_cases if e["confidence"] >= selected_threshold and e["correct_prediction"]],
        key=lambda x: -x["confidence"],
    )[:5]

    model_comparison_table = []
    for name in candidates:
        tr = test_results[name]
        vr = val_results[name]
        model_comparison_table.append(
            {
                "model_name": name,
                "is_selected": name == best_model_name,
                "validation_macro_f1": vr["macro_f1"],
                "validation_accuracy": vr["accuracy"],
                "test_accuracy": tr["accuracy"],
                "test_macro_precision": tr["macro_precision"],
                "test_macro_recall": tr["macro_recall"],
                "test_macro_f1": tr["macro_f1"],
                "test_weighted_f1": tr["weighted_f1"],
                "test_log_loss": tr["log_loss"],
                "test_support": tr["support"],
            }
        )

    dataset_card = json.loads(card_path.read_text(encoding="utf-8")) if card_path.exists() else {}

    report: dict[str, Any] = {
        "model_version": MODEL_VERSION,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "random_seed": seed,
        "software_versions": {
            "scikit_learn": sklearn.__version__,
            "pandas": pd.__version__,
            "numpy": np.__version__,
        },
        "dataset_summary": {
            "total_records": int(len(df)),
            "train_count": int(len(train_df)),
            "validation_count": int(len(val_df)),
            "test_count": int(len(test_df)),
            "split_ratio": "70% Train / 15% Validation / 15% Test (Stratified)",
            "departments": DEPARTMENTS,
            "class_distribution": dataset_card.get("class_distribution", {}),
            "provenance_note": dataset_card.get("provenance_note", ""),
        },
        "selected_model": {
            "name": best_model_name,
            "calibration_note": (
                "Logistic Regression native multinomial probabilities"
                if "Logistic" in best_model_name
                else "5-fold sigmoid Platt scaling via CalibratedClassifierCV"
                if "SVM" in best_model_name
                else "Multinomial Naive Bayes posterior probabilities"
            ),
            "selected_threshold": selected_threshold,
            "threshold_selection_policy": threshold_policy,
            "selected_test_operating_point": selected_test_point,
        },
        "model_comparison": model_comparison_table,
        "selected_model_per_department": test_results[best_model_name]["per_department"],
        "selected_model_confusion_matrix": {
            "labels": DEPARTMENTS,
            "matrix": test_results[best_model_name]["confusion_matrix"],
        },
        "validation_threshold_sweep": val_sweep,
        "test_threshold_sweep": test_sweep,
        "sample_heldout_cases": {
            "low_confidence_review": low_conf_examples,
            "high_confidence_auto_routed": high_conf_examples,
        },
    }

    # Save frozen artifact bundle (pipeline + metadata + threshold)
    bundle = {
        "pipeline": best_pipeline,
        "model_name": best_model_name,
        "model_version": MODEL_VERSION,
        "departments": DEPARTMENTS,
        "selected_threshold": selected_threshold,
        "trained_at": report["generated_at"],
        "scikit_learn_version": sklearn.__version__,
    }
    joblib.dump(bundle, artifacts_dir / "grievance_router_pipeline.joblib")
    (artifacts_dir / "evaluation_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


if __name__ == "__main__":
    project_root = Path(__file__).resolve().parent.parent
    result = train_and_evaluate(project_root)
    print("Selected model:", result["selected_model"]["name"])
    print("Selected threshold:", result["selected_model"]["selected_threshold"])
    for row in result["model_comparison"]:
        print(
            f" - {row['model_name']}: "
            f"Test Acc={row['test_accuracy']:.4f}, Macro-F1={row['test_macro_f1']:.4f}"
        )
    op = result["selected_model"]["selected_test_operating_point"]
    print(
        f"Test Operating Point @ tau={op['threshold']}: "
        f"Coverage={op['coverage']:.4f}, ReviewShare={op['review_share']:.4f}, "
        f"SelectiveRisk={op['selective_risk']}"
    )
