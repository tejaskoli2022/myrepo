# Changelog — CivicFlow (Public Grievance Auto-Routing System)

## v2.0.0 — Major Upgrade (CivicFlow)
- **Product & Design System:** Introduced CivicFlow identity, original SVG logo and city skyline illustration, CSS variable light/dark themes, reduced-motion & text-scaling preferences, and EN/HI/MR UI switcher.
- **Separated Workspaces:** Public Citizen Portal (`/`, `/report`, `/track`, `/my-complaints`, `/community`, `/help`) separated from Staff Workspace (`/staff/*` collapsible sidebar, `Cmd+K` command palette, SSE notification bell).
- **Security & Migrations:** Added Argon2id authentication, `HttpOnly` sessions, double-submit CSRF protection, login rate limiting/lockout, object-level RBAC, and non-destructive Alembic migrations (`0002_v2_civicflow_upgrade`) preserving all existing v1 records.
- **Citizen Experience:** Added 4-step guided submission wizard with debounced ML/severity preview, Web Speech API voice input, Leaflet Mumbai map, Pillow-sanitized image uploads, semantic/geo duplicate check, QR codes, PDF receipts, and resolution rating/reopening.
- **Staff & Admin Workspaces:** Added date/multi-facet Admin Dashboard with Recharts, Department Workspace (TanStack Table + dnd-kit Kanban + Map + Case Detail Drawer), 3-panel Manual Review with concurrency locks & triage SLA, multi-level L1/L2/L3 SLA escalations, and Mumbai Geospatial Insights.
- **Advanced ML & Evaluation Lab:** Added multilingual support (EN/HI/MR/Hinglish), group-split leakage-audited v2 benchmark, semantic duplicate detection, rule-based severity assessment, multi-issue splitting, human-in-the-loop feedback retraining/rollback, and interactive 9-tab ML Intelligence Lab.

## v1.0.0 — Baseline Prototype
- Initial 7-department TF-IDF + Calibrated Linear SVM routing pipeline (1,235 records, `τ = 0.65`, 98.92% test accuracy), FastAPI backend, APScheduler SLA check, React dashboard, and `TC-01`–`TC-10` verification suite.
