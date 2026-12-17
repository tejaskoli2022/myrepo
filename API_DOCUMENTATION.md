# API Documentation — CivicFlow REST & SSE API

Interactive OpenAPI/Swagger documentation is available live at `/docs` when the server is running.

## Authentication (`/api/auth`)
- `POST /api/auth/register` — Register a Citizen account (Argon2id password hash; sets `civicflow_session` HttpOnly cookie + `civicflow_csrf` cookie). Public registration cannot create staff or admin accounts.
- `POST /api/auth/login` — Email/password login with sliding-window rate limiting and 5-failure temporary lockout.
- `GET /api/auth/demo-accounts` & `POST /api/auth/demo-login` — Available only when `CIVICFLOW_DEMO_MODE=true`.
- `POST /api/auth/logout` — Revokes session in DB and clears cookies.
- `GET /api/auth/me` — Returns current authenticated user & `demo_mode` status.

## Citizen & Public Endpoints
- `GET /api/public/stats` — Live DB counts (received, resolved, resolution rate, median resolution time, active cases).
- `GET /api/public/community` — Privacy-safe public issues feed (`ward`, `department`, `status`, `search`).
- `POST /api/public/community/{complaint_id}/support` — Idempotent "Follow" / "I am also affected" vote.
- `POST /api/complaints/preview` — Debounced live PII detection, language detection, priority assessment, and ML routing preview.
- `POST /api/complaints/check-duplicates` — Semantic + geospatial nearby complaint check.
- `POST /api/complaints` — Submit complaint (PII-sanitized, confidence-routed, CSRF-protected when cookie-authenticated).
- `GET /api/complaints/{complaint_id}/track` — Citizen-safe timeline, SLA progress, public updates, and resolution evidence.
- `POST /api/complaints/{complaint_id}/attachments` — Upload JPEG/PNG/WEBP (≤5 MB, EXIF stripped).
- `GET /api/complaints/{complaint_id}/receipt.pdf` & `/qr` — Downloadable PDF receipt & QR PNG.
- `POST /api/complaints/{complaint_id}/feedback` — Submit 1–5 rating, confirm resolution, or reopen (`Resolved → In Progress`).
- `GET /api/citizen/my-complaints` — Authenticated citizen's own complaints.

## Staff Operations & Notifications
- `GET /api/complaints` & `GET /api/complaints/{complaint_id}` — Filtered department cases (scoped for department officers).
- `GET /api/review-queue`, `POST /api/complaints/{id}/review-lock`, `POST /api/complaints/{id}/review` — 3-panel manual review & structured overrides.
- `POST /api/complaints/{id}/status` & `/kanban` — Validated workflow transitions.
- `POST /api/complaints/{id}/assign-officer`, `/priority`, `/bulk-assign`, `/notes`, `/resolve-evidence`, `/split-multi-issue`.
- `GET /api/duplicates` & `POST /api/duplicates/{rel_id}/decide` — Duplicate management.
- `GET /api/notifications`, `POST /api/notifications/{id}/read`, `GET /api/notifications/stream` (SSE).

## Administration & ML Evaluation
- `GET /api/admin/dashboard` — Date-filtered & multi-facet operational analytics, KPIs, ageing, attention panel.
- `GET /api/admin/geospatial` — Mumbai markers, ward clusters, and synthetic coordinate disclosure.
- `GET/PUT /api/admin/sla`, `POST /api/admin/sla/run-check`, `GET /api/admin/escalations`.
- `GET /api/admin/feedback-queue`, `POST /api/admin/feedback-queue/{id}/moderate`, `POST /api/admin/models/train-candidate`, `POST /api/admin/models/{tag}/deploy`.
- `GET /api/evaluation/report`, `GET /api/evaluation/report-v2`, `POST /api/evaluation/playground`, `GET /api/evaluation/test-matrix`.
- `POST /api/demo/seed-operational`, `POST /api/demo/reset`, `POST /api/demo/scenario/{key}` (only when `DEMO_MODE=true`).
