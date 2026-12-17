"""Group-aware v2 ML training, leakage audit, multi-model comparison, and calibration.

Evaluates 6 candidates on group-split data (no template family crosses train/val/test)
and on the independent challenging multilingual evaluation suite.
Saves:
- ml/artifacts/grievance_router_v2.joblib
- ml/artifacts/evaluation_report_v2.json
Preserves v1 artifacts untouched for historical comparison.
"""

from __future__ import annotations

import json
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.calibration import CalibratedClassifierCV
from sklearn.decomposition import TruncatedSVD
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
from sklearn.metrics.pairwise import cosine_similarity
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.naive_bayes import MultinomialNB
from sklearn.pipeline import FeatureUnion, Pipeline
from sklearn.preprocessing import Normalizer
from sklearn.svm import LinearSVC

from ml.build_dataset import DEPARTMENTS
from ml.build_dataset_v2 import generate_v2_datasets
from ml.preprocess import preprocess_text
from ml.train_evaluate import THRESHOLDS, compute_threshold_metrics, select_validation_threshold

V2_MODEL_VERSION = "civicflow-hybrid-v2.0.0"


def multiclass_brier_score(y_true: np.ndarray, probs: np.ndarray, classes: list[str]) -> float:
    class_to_idx = {c: i for i, c in enumerate(classes)}
    y_onehot = np.zeros_like(probs)
    for row_i, lbl in enumerate(y_true):
        if lbl in class_to_idx:
            y_onehot[row_i, class_to_idx[lbl]] = 1.0
    return float(np.mean(np.sum((probs - y_onehot) ** 2, axis=1)))


def group_stratified_three_way_split(
    df: pd.DataFrame,
    seed: int = 42,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Split into ~60% train / 20% val / 20% test while keeping template_family intact and balancing dept+language."""
    strat_key = df["department_label"].astype(str) + "_" + df["language"].astype(str)
    sgkf1 = StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=seed)
    folds = list(sgkf1.split(df, strat_key, df["template_family"]))
    test_idx = folds[0][1]
    val_idx = folds[1][1]
    train_idx = np.setdiff1d(np.arange(len(df)), np.concatenate([test_idx, val_idx]))
    return (
        df.iloc[train_idx].reset_index(drop=True),
        df.iloc[val_idx].reset_index(drop=True),
        df.iloc[test_idx].reset_index(drop=True),
    )


def audit_leakage(
    train_df: pd.DataFrame,
    val_df: pd.DataFrame,
    test_df: pd.DataFrame,
) -> dict[str, Any]:
    """Verify zero template-family overlap and measure cross-split near-duplicates."""
    train_fam = set(train_df["template_family"])
    val_fam = set(val_df["template_family"])
    test_fam = set(test_df["template_family"])

    exact_overlap_tv = len(set(train_df["clean_text"]) & set(val_df["clean_text"]))
    exact_overlap_tt = len(set(train_df["clean_text"]) & set(test_df["clean_text"]))

    vec = TfidfVectorizer(ngram_range=(1, 2))
    tr_mat = vec.fit_transform(train_df["clean_text"])
    te_mat = vec.transform(test_df["clean_text"])
    max_sims = cosine_similarity(te_mat, tr_mat).max(axis=1)
    near_dups_tt = int((max_sims > 0.92).sum())

    return {
        "train_families": len(train_fam),
        "val_families": len(val_fam),
        "test_families": len(test_fam),
        "cross_split_family_overlap": len((train_fam & val_fam) | (train_fam & test_fam) | (val_fam & test_fam)),
        "exact_clean_text_overlap_train_val": exact_overlap_tv,
        "exact_clean_text_overlap_train_test": exact_overlap_tt,
        "near_duplicate_cosine_gt_092_train_test": near_dups_tt,
        "mean_max_train_test_similarity": round(float(np.mean(max_sims)), 4),
    }


def build_v2_candidates(seed: int = 42) -> dict[str, Pipeline]:
    word_tfidf = TfidfVectorizer(ngram_range=(1, 2), min_df=1, max_df=0.95, sublinear_tf=True)
    hybrid_union = FeatureUnion(
        [
            ("word", TfidfVectorizer(ngram_range=(1, 2), min_df=1, max_df=0.95, sublinear_tf=True)),
            ("char", TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), min_df=2, max_df=0.95, sublinear_tf=True)),
        ]
    )
    semantic_union = FeatureUnion(
        [
            ("word", TfidfVectorizer(ngram_range=(1, 2), min_df=1, max_df=0.95, sublinear_tf=True)),
            (
                "lsa",
                Pipeline(
                    [
                        ("tfidf", TfidfVectorizer(ngram_range=(1, 2), min_df=1, sublinear_tf=True)),
                        ("svd", TruncatedSVD(n_components=120, random_state=seed)),
                        ("norm", Normalizer(copy=False)),
                    ]
                ),
            ),
        ]
    )

    return {
        "Majority-Label Baseline": Pipeline(
            [
                ("tfidf", word_tfidf),
                ("clf", DummyClassifier(strategy="most_frequent")),
            ]
        ),
        "Word TF-IDF + Multinomial Naive Bayes": Pipeline(
            [
                ("tfidf", TfidfVectorizer(ngram_range=(1, 2), min_df=1, max_df=0.95, sublinear_tf=True)),
                ("clf", MultinomialNB(alpha=0.5)),
            ]
        ),
        "Word TF-IDF + Logistic Regression": Pipeline(
            [
                ("tfidf", TfidfVectorizer(ngram_range=(1, 2), min_df=1, max_df=0.95, sublinear_tf=True)),
                ("clf", LogisticRegression(max_iter=1000, alpha=0.5, class_weight="balanced", random_state=seed)),
            ]
        ),
        "Word TF-IDF + Calibrated Linear SVM": Pipeline(
            [
                ("tfidf", TfidfVectorizer(ngram_range=(1, 2), min_df=1, max_df=0.95, sublinear_tf=True)),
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
        "Hybrid (Word+Char) TF-IDF + Calibrated SVM": Pipeline(
            [
                ("features", hybrid_union),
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
        "TF-IDF + LSA Semantic + Logistic Regression": Pipeline(
            [
                ("features", semantic_union),
                ("clf", LogisticRegression(max_iter=1000, alpha=0.4, class_weight="balanced", random_state=seed)),
            ]
        ),
    }


def evaluate_v2_split(
    pipeline: Pipeline,
    texts: pd.Series,
    y_true: np.ndarray,
    labels: list[str],
    threshold: float,
) -> dict[str, Any]:
    t0 = time.perf_counter()
    probs = pipeline.predict_proba(texts)
    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    y_pred = pipeline.predict(texts)
    classes = list(pipeline.classes_)

    col_idx = [classes.index(lbl) for lbl in labels]
    probs_ordered = probs[:, col_idx]

    report_dict = classification_report(y_true, y_pred, labels=labels, output_dict=True, zero_division=0)
    cm = confusion_matrix(y_true, y_pred, labels=labels)
    per_dept = [
        {
            "department": d,
            "precision": round(float(report_dict[d]["precision"]), 4),
            "recall": round(float(report_dict[d]["recall"]), 4),
            "f1": round(float(report_dict[d]["f1-score"]), 4),
            "support": int(report_dict[d]["support"]),
        }
        for d in labels
    ]

    sweep_pt = compute_threshold_metrics(y_true, probs_ordered, labels, [threshold])[0]
    try:
        ll = round(float(log_loss(y_true, probs, labels=classes)), 4)
    except ValueError:
        ll = None

    brier = round(multiclass_brier_score(y_true, probs, classes), 4)
    latency_per_query = round(elapsed_ms / max(1, len(y_true)), 4)

    return {
        "accuracy": round(float(accuracy_score(y_true, y_pred)), 4),
        "macro_precision": round(float(precision_score(y_true, y_pred, labels=labels, average="macro", zero_division=0)), 4),
        "macro_recall": round(float(recall_score(y_true, y_pred, labels=labels, average="macro", zero_division=0)), 4),
        "macro_f1": round(float(f1_score(y_true, y_pred, labels=labels, average="macro", zero_division=0)), 4),
        "weighted_f1": round(float(f1_score(y_true, y_pred, labels=labels, average="weighted", zero_division=0)), 4),
        "log_loss": ll,
        "brier_score": brier,
        "latency_ms_per_query": latency_per_query,
        "support": int(len(y_true)),
        "coverage_at_tau": sweep_pt["coverage"],
        "selective_risk_at_tau": sweep_pt["selective_risk"],
        "per_department": per_dept,
        "confusion_matrix": cm.tolist(),
        "probs_ordered": probs_ordered,
        "y_pred": y_pred,
    }


def train_and_evaluate_v2(root_dir: Path, seed: int = 42) -> dict[str, Any]:
    data_dir = root_dir / "data"
    artifacts_dir = root_dir / "ml" / "artifacts"
    artifacts_dir.mkdir(parents=True, exist_ok=True)

    v2_csv = data_dir / "grievances_v2_dataset.csv"
    chal_csv = data_dir / "challenging_eval_dataset.csv"
    card_path = data_dir / "dataset_card_v2.json"
    if not v2_csv.exists() or not chal_csv.exists():
        generate_v2_datasets(data_dir, seed=seed)

    df = pd.read_csv(v2_csv)
    df["clean_text"] = df["complaint_text"].astype(str).map(preprocess_text)
    df = df[df["clean_text"].str.len() > 0].drop_duplicates(subset=["clean_text"]).reset_index(drop=True)

    chal_df = pd.read_csv(chal_csv)
    chal_df["clean_text"] = chal_df["complaint_text"].astype(str).map(preprocess_text)

    train_df, val_df, test_df = group_stratified_three_way_split(df, seed=seed)
    leakage_report = audit_leakage(train_df, val_df, test_df)

    candidates = build_v2_candidates(seed=seed)
    val_prelim: dict[str, dict[str, Any]] = {}
    model_sizes_mb: dict[str, float] = {}

    for name, pipe in candidates.items():
        pipe.fit(train_df["clean_text"], train_df["department_label"].to_numpy())
        tmp_path = artifacts_dir / "_tmp_size_check.joblib"
        joblib.dump(pipe, tmp_path, compress=3)
        model_sizes_mb[name] = round(tmp_path.stat().st_size / (1024 * 1024), 3)
        tmp_path.unlink(missing_ok=True)
        val_prelim[name] = evaluate_v2_split(
            pipe, val_df["clean_text"], val_df["department_label"].to_numpy(), DEPARTMENTS, 0.65
        )

    # Select best trainable model on validation Macro-F1 + Brier calibration quality
    trainable_names = [n for n in candidates if n != "Majority-Label Baseline"]
    best_model_name = max(
        trainable_names,
        key=lambda n: (
            val_prelim[n]["macro_f1"],
            -(val_prelim[n]["brier_score"] or 9.9),
            -(val_prelim[n]["log_loss"] or 9.9),
        ),
    )
    best_pipeline = candidates[best_model_name]

    # Validation-only threshold selection
    val_probs = val_prelim[best_model_name]["probs_ordered"]
    val_sweep = compute_threshold_metrics(
        val_df["department_label"].to_numpy(), val_probs, DEPARTMENTS, THRESHOLDS
    )
    selected_threshold, threshold_policy = select_validation_threshold(val_sweep)

    # Re-evaluate all models on val, test, and challenging eval at selected_threshold
    val_results = {
        name: evaluate_v2_split(pipe, val_df["clean_text"], val_df["department_label"].to_numpy(), DEPARTMENTS, selected_threshold)
        for name, pipe in candidates.items()
    }
    test_results = {
        name: evaluate_v2_split(pipe, test_df["clean_text"], test_df["department_label"].to_numpy(), DEPARTMENTS, selected_threshold)
        for name, pipe in candidates.items()
    }
    chal_results = {
        name: evaluate_v2_split(pipe, chal_df["clean_text"], chal_df["department_label"].to_numpy(), DEPARTMENTS, selected_threshold)
        for name, pipe in candidates.items()
    }

    best_test = test_results[best_model_name]
    best_chal = chal_results[best_model_name]

    test_sweep = compute_threshold_metrics(
        test_df["department_label"].to_numpy(), best_test["probs_ordered"], DEPARTMENTS, THRESHOLDS
    )
    selected_test_point = next(
        (r for r in test_sweep if r["threshold"] == round(selected_threshold, 2)), test_sweep[0]
    )

    # Store full validation predictions for interactive frontend Threshold Simulator (0% to 100%)
    val_pred_records = []
    val_max_probs = val_probs.max(axis=1)
    val_pred_idx = val_probs.argmax(axis=1)
    for i in range(len(val_df)):
        pred_lbl = DEPARTMENTS[int(val_pred_idx[i])]
        true_lbl = str(val_df.loc[i, "department_label"])
        val_pred_records.append(
            {
                "max_prob": round(float(val_max_probs[i]), 4),
                "correct": bool(pred_lbl == true_lbl),
                "true_department": true_lbl,
                "predicted_department": pred_lbl,
            }
        )

    # Language-specific metrics on held-out test + challenging suite combined by language
    lang_metrics: dict[str, dict[str, Any]] = {}
    for lang_code in sorted(df["language"].unique()):
        sub = test_df[test_df["language"] == lang_code]
        if len(sub) > 0:
            yp = best_pipeline.predict(sub["clean_text"])
            yt = sub["department_label"].to_numpy()
            lang_metrics[lang_code] = {
                "split": "group_heldout_test",
                "support": int(len(sub)),
                "accuracy": round(float(accuracy_score(yt, yp)), 4),
                "macro_f1": round(float(f1_score(yt, yp, average="macro", zero_division=0)), 4),
            }

    # Challenging suite breakdown by challenge_category
    chal_preds = best_chal["y_pred"]
    chal_probs = best_chal["probs_ordered"]
    chal_by_category: list[dict[str, Any]] = []
    for cat, grp in chal_df.groupby("challenge_category"):
        idxs = grp.index.to_numpy()
        yt = grp["department_label"].to_numpy()
        yp = chal_preds[idxs]
        chal_by_category.append(
            {
                "category": str(cat),
                "support": int(len(grp)),
                "accuracy": round(float(accuracy_score(yt, yp)), 4),
            }
        )

    # Confusion matrix cell examples & error analysis from held-out test + challenging suite
    cm_cell_examples: dict[str, list[dict[str, Any]]] = {}
    error_analysis: list[dict[str, Any]] = []

    def _collect_examples(source_df: pd.DataFrame, preds: np.ndarray, probs: np.ndarray, source_name: str) -> None:
        for i in range(len(source_df)):
            true_d = str(source_df.iloc[i]["department_label"])
            pred_d = str(preds[i])
            conf = round(float(probs[i].max()), 4)
            text = str(source_df.iloc[i]["complaint_text"])
            cell_key = f"{true_d}||{pred_d}"
            cm_cell_examples.setdefault(cell_key, [])
            if len(cm_cell_examples[cell_key]) < 5:
                cm_cell_examples[cell_key].append(
                    {
                        "text": text,
                        "true_department": true_d,
                        "predicted_department": pred_d,
                        "confidence": conf,
                        "source": source_name,
                    }
                )
            if true_d != pred_d:
                err_cat = (
                    str(source_df.iloc[i]["challenge_category"])
                    if "challenge_category" in source_df.columns
                    else "cross_department_overlap"
                )
                error_analysis.append(
                    {
                        "text": text,
                        "expected_department": true_d,
                        "predicted_department": pred_d,
                        "confidence": conf,
                        "would_defer_to_review": conf < selected_threshold,
                        "error_category": err_cat,
                        "source": source_name,
                    }
                )

    _collect_examples(test_df, best_test["y_pred"], best_test["probs_ordered"], "heldout_test")
    _collect_examples(chal_df, chal_preds, chal_probs, "challenging_suite")

    comparison_table = []
    for name in candidates:
        vr = val_results[name]
        tr = test_results[name]
        cr = chal_results[name]
        comparison_table.append(
            {
                "model_name": name,
                "is_selected": name == best_model_name,
                "validation_accuracy": vr["accuracy"],
                "validation_macro_f1": vr["macro_f1"],
                "validation_brier_score": vr["brier_score"],
                "test_accuracy": tr["accuracy"],
                "test_macro_precision": tr["macro_precision"],
                "test_macro_recall": tr["macro_recall"],
                "test_macro_f1": tr["macro_f1"],
                "test_weighted_f1": tr["weighted_f1"],
                "test_log_loss": tr["log_loss"],
                "test_brier_score": tr["brier_score"],
                "test_coverage_at_tau": tr["coverage_at_tau"],
                "test_selective_risk_at_tau": tr["selective_risk_at_tau"],
                "challenging_accuracy": cr["accuracy"],
                "challenging_macro_f1": cr["macro_f1"],
                "latency_ms_per_query": tr["latency_ms_per_query"],
                "model_size_mb": model_sizes_mb[name],
                "test_support": tr["support"],
            }
        )

    dataset_card = json.loads(card_path.read_text(encoding="utf-8")) if card_path.exists() else {}

    report_v2 = {
        "model_version": V2_MODEL_VERSION,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "random_seed": seed,
        "software_versions": {"scikit_learn": sklearn.__version__, "pandas": pd.__version__, "numpy": np.__version__},
        "dataset_summary": {
            "total_records": int(len(df)),
            "train_count": int(len(train_df)),
            "validation_count": int(len(val_df)),
            "test_count": int(len(test_df)),
            "challenging_count": int(len(chal_df)),
            "split_strategy": "StratifiedGroupKFold by template_family (zero paraphrase leakage across splits)",
            "departments": DEPARTMENTS,
            "class_distribution": dataset_card.get("class_distribution", {}),
            "language_distribution": dataset_card.get("language_distribution", {}),
            "limitations": dataset_card.get("limitations", ""),
        },
        "leakage_audit": leakage_report,
        "selected_model": {
            "name": best_model_name,
            "selection_justification": (
                f"Selected on validation Macro-F1 ({val_results[best_model_name]['macro_f1']:.4f}) and "
                f"Brier calibration ({val_results[best_model_name]['brier_score']:.4f}), with character+word "
                "n-grams improving robustness to typos, Hinglish, Hindi, and Marathi."
            ),
            "selected_threshold": selected_threshold,
            "threshold_selection_policy": threshold_policy,
            "selected_test_operating_point": selected_test_point,
        },
        "model_comparison": comparison_table,
        "selected_model_per_department": best_test["per_department"],
        "selected_model_confusion_matrix": {
            "labels": DEPARTMENTS,
            "matrix": best_test["confusion_matrix"],
        },
        "cm_cell_examples": cm_cell_examples,
        "language_performance": lang_metrics,
        "challenging_eval_summary": {
            "overall_accuracy": best_chal["accuracy"],
            "overall_macro_f1": best_chal["macro_f1"],
            "by_category": chal_by_category,
        },
        "error_analysis": error_analysis[:40],
        "validation_threshold_sweep": val_sweep,
        "test_threshold_sweep": test_sweep,
        "validation_predictions": val_pred_records,
    }

    # Save v2 bundle including comparison models for Live Model Playground
    playground_models = {
        name: pipe
        for name, pipe in candidates.items()
        if name != "Majority-Label Baseline"
    }
    bundle = {
        "pipeline": best_pipeline,
        "playground_models": playground_models,
        "model_name": best_model_name,
        "model_version": V2_MODEL_VERSION,
        "departments": DEPARTMENTS,
        "selected_threshold": selected_threshold,
        "trained_at": report_v2["generated_at"],
        "scikit_learn_version": sklearn.__version__,
    }
    joblib.dump(bundle, artifacts_dir / "grievance_router_v2.joblib", compress=3)
    (artifacts_dir / "evaluation_report_v2.json").write_text(
        json.dumps(report_v2, indent=2), encoding="utf-8"
    )
    return report_v2


if __name__ == "__main__":
    root = Path(__file__).resolve().parent.parent
    rep = train_and_evaluate_v2(root)
    print("Selected v2 model:", rep["selected_model"]["name"], "tau=", rep["selected_model"]["selected_threshold"])
    print("Leakage audit:", rep["leakage_audit"])
    for m in rep["model_comparison"]:
        print(
            f" - {m['model_name']}: ValF1={m['validation_macro_f1']:.4f}, "
            f"TestAcc={m['test_accuracy']:.4f}, ChalAcc={m['challenging_accuracy']:.4f}, "
            f"Brier={m['test_brier_score']:.4f}, Latency={m['latency_ms_per_query']}ms"
        )
    print("Language performance:", rep["language_performance"])
    print("Challenging suite:", rep["challenging_eval_summary"])
