# Machine Learning Methodology — CivicFlow

## 1. Two-Tier Benchmark Strategy (Historical v1 + Group-Split Multilingual v2)
- **Historical v1 Benchmark (`ml/train_evaluate.py`):** 1,235 records (864 train / 185 validation / 186 test) across 7 departments. `TF-IDF + Calibrated Linear SVM` achieved **98.92% test accuracy** (`0.9887` macro-F1) at `τ = 0.65` (**97.31% coverage**, **0.0% selective risk**).
- **Group-Split Multilingual v2 Benchmark (`ml/train_evaluate_v2.py`):** Addresses template-memorization leakage identified in v1 by enforcing `StratifiedGroupKFold` grouped by `template_family` and stratified by `department × language` across **English, Hindi (Devanagari), Marathi (Devanagari), and Hinglish**, plus an independent **41-case challenging evaluation suite** (spelling typos, short text, negation, ambiguity, multi-issue, out-of-domain).

## 2. Measured v2 Evaluation Results (`ml/artifacts/evaluation_report_v2.json`)
- **Leakage Audit:** `cross_split_family_overlap = 0`, `exact_clean_text_overlap = 0`, `near_duplicate_cosine_gt_092 = 0`.
- **Candidates Evaluated:**
  - `Majority-Label Baseline`: Test Acc `0.0896`, Challenging Acc `0.1463`, Brier `1.8209`
  - `Word TF-IDF + Multinomial Naive Bayes`: Val Macro-F1 `0.6528`, Test Acc `0.6169`, Challenging Acc `0.8049`, Brier `0.4815`
  - `Word TF-IDF + Logistic Regression`: Val Macro-F1 `0.6778`, Test Acc `0.7040`, Challenging Acc `0.8537`, Brier `0.4997`
  - `Word TF-IDF + Calibrated Linear SVM` (**Selected**): Val Macro-F1 `0.7068`, Test Acc `0.7015`, Challenging Acc `0.8537`, Brier `0.3714`, Latency `0.0203 ms/query`
  - `Hybrid (Word+Char) TF-IDF + Calibrated SVM`: Val Macro-F1 `0.6976`, Test Acc `0.7114`, Challenging Acc `0.8780`, Brier `0.3496`, Latency `0.0932 ms/query`
  - `TF-IDF + LSA Semantic + Logistic Regression`: Val Macro-F1 `0.6962`, Test Acc `0.7040`, Challenging Acc `0.7805`, Brier `0.4327`
- **Key Scientific Finding:** Enforcing strict group isolation (`StratifiedGroupKFold`) removes template-family memorization and drops synthetic held-out accuracy from 98.92% (v1 random split) to 70.15% (v2 group split), demonstrating why **confidence-based manual review (`τ = 0.55`)** is operationally essential when unseen phrasing arrives.

## 3. Auxiliary Intelligence Modules
- **Priority / Severity (`ml/severity.py`):** Rule-based hazard, vulnerable-site, duration, and support-count classifier (`Critical`, `High`, `Medium`, `Low`) resistant to emotional exclamation/ALL-CAPS inflation.
- **Duplicate Detection (`ml/duplicates.py`):** Word + Char TF-IDF + LSA cosine similarity fused with Haversine distance, ward, and department compatibility.
- **Multi-Issue Detection (`ml/multi_issue.py`):** Clause segmentation + per-clause classifier confidence check to recommend or spawn child cases.
- **Explainability (`ml/classifier.py`):** Linear SVM / Logistic Regression word TF-IDF feature contributions (`tfidf × coef`), explicitly distinguished from causal SHAP values.
