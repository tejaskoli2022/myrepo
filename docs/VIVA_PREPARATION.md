# Viva Voce & Technical Defense Preparation — CivicFlow

### 1. Why was TF-IDF used as the core text representation?
Civic complaints are short, sparse, domain-specific texts where discriminative keywords (`pothole`, `manhole`, `transformer`, `tap water`, `paani`) strongly indicate departmental jurisdiction. TF-IDF is fast (sub-millisecond inference on CPU), reproducible, interpretable via feature weights, and requires no GPU.

### 2. Why was Calibrated Linear SVM selected over Naive Bayes and Logistic Regression?
Linear SVMs handle high-dimensional sparse TF-IDF spaces effectively (`Joachims, 1998`). Because raw `LinearSVC` margins are uncalibrated decision distances, we wrap it with 5-fold sigmoid Platt scaling (`CalibratedClassifierCV`). In our v2 group-split evaluation, Calibrated Linear SVM achieved the highest validation Macro-F1 (`0.7068`) and strong Brier calibration (`0.3714`), while v1 NB/LogReg (`99.46%` vs `98.92%`) differed by only a single test item on the easier random split.

### 3. Why is probability calibration and a confidence threshold `τ` necessary?
Without calibration, confidence scores do not reflect true correctness likelihood (`Guo et al., 2017`). Using a validation-selected threshold `τ` (`0.65` in v1, `0.55` in v2) implements **selective prediction**: uncertain or cross-department complaints (`c(x) < τ`) are routed to a human **Manual Review Queue** instead of being misrouted automatically.

### 4. How do semantic embeddings and cosine similarity power duplicate detection?
In `ml/duplicates.py`, word n-grams, character n-grams, and TruncatedSVD (LSA) semantic projections map complaints into vector space. Cosine similarity captures lexical and latent semantic overlap, which we fuse with **Haversine geographic distance**, **ward match**, **department compatibility**, and a **45-day time window** before asking the citizen whether they want to follow/support the existing issue.

### 5. How does human-in-the-loop learning avoid poisoning?
Operator overrides are stored in `TrainingFeedback` with `review_status="PENDING"`, never auto-trained directly from unverified citizen inputs. An Administrator must explicitly approve examples before retraining a candidate model, comparing metrics, and deploying or rolling back via `ModelVersion`.

### 6. How is SLA escalation idempotent?
`run_multi_level_sla_check` checks open cases (`status != "Resolved"`) against `triage_deadline` and priority-scaled `sla_deadline`, and checks `(complaint_pk, sla_config_version, escalation_level)` before inserting an `Escalation` row (backed by a database `UniqueConstraint`). Scheduler retries skip already-recorded escalations (`already_escalated_skipped`) without creating duplicates.

### 7. How are authentication and authorization enforced?
Passwords are hashed with **Argon2id**. Sessions use random tokens hashed with SHA-256 stored in `HttpOnly`, `SameSite=Lax` cookies plus double-submit **CSRF tokens**. Browser-supplied `X-Role` headers are never trusted; every protected endpoint enforces role-based and object-level checks server-side.

### 8. What are the limitations of synthetic datasets?
In our v1 random-split dataset (`98.92%`), shared template structures boosted accuracy. When we introduced **strict group-aware splitting (`StratifiedGroupKFold` by `template_family`)** in v2 so no paraphrase family crossed splits, held-out accuracy dropped to `70.15%` (`85.37%` on our challenging multilingual suite). This proves synthetic accuracy overestimates real-world generalization and motivates both human review fallback and future collection of real municipal records.
