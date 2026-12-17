# Security & Privacy Architecture — CivicFlow

## 1. Authentication & Session Hardening
- **Password Storage:** Argon2id (`argon2-cffi`) with `time_cost=2`, `memory_cost=65536`, `parallelism=2`.
- **Sessions:** Server-backed `user_sessions` table storing SHA-256 hashes of 32-byte random tokens in `HttpOnly`, `SameSite=Lax` cookies (`civicflow_session`).
- **CSRF Protection:** Double-submit CSRF verification (`X-CSRF-Token` header verified against session `csrf_token` via `secrets.compare_digest`) on cookie-authenticated state-changing requests.
- **Brute-Force Protection:** Sliding-window login rate limiting (`429`) and 5-failure temporary account lockout (`423`).
- **Role & Object-Level Authorization:** Strictly enforced server-side (`citizen`, `operator`, `department_officer`, `department_manager`, `admin`). Public registration creates `citizen` accounts only. `X-Role` browser headers are never trusted.

## 2. PII Redaction & Data Minimization
- `ml/preprocess.py` (`redact_pii`) strips emails, Indian mobile numbers, Aadhaar-like 12-digit numbers, and PAN-like identifiers before database persistence, ML training, and logs, while guarding against false positives on Ward labels and `GRV-YYYY-NNNN` references.
- **Important Caveat:** Regex-based PII redaction cannot guarantee 100% removal of arbitrary free-text names or addresses; human review and restricted raw-text policies remain necessary before production rollout.

## 3. Attachment & Export Security
- Uploads restricted to `.jpg`, `.jpeg`, `.png`, `.webp` ≤ 5 MB, verified with Pillow (`Image.verify()`), stripped of EXIF metadata via re-encoding, and stored under randomized UUID filenames (`uploads/`).
- Public community feeds and maps round coordinates (`~200m` precision) and never expose citizen names, internal staff notes, or audit details.
