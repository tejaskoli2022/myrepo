# CivicFlow — AI-Powered Public Grievance Management

> **Academic Project Title:** *Public Grievance Auto-Routing System* (Team 11 — Sohail Shaikh, Tejas Koli, Shadab Shaikh)

**CivicFlow (v2.0)** is an end-to-end, full-stack civic grievance intake, NLP auto-routing, human-in-the-loop review, geospatial analytics, and SLA escalation platform built with **FastAPI**, **SQLAlchemy + Alembic**, **scikit-learn**, and **React + TypeScript + Tailwind CSS**.

---

## Key Capabilities

- **Separated Citizen & Staff Experiences**
  - **Citizen Portal (`/`, `/report`, `/track`, `/my-complaints`, `/community`, `/help`)**: City skyline hero, live database service stats, interactive category cards, 4-step guided reporting wizard (Web Speech voice input, live PII warning, debounced ML & severity preview, Leaflet Mumbai map pin drop, EXIF-stripped image upload, semantic/geo duplicate check, QR & downloadable PDF receipt), vertical tracking timeline, SLA progress bar, and resolution rating/reopening.
  - **Staff Workspace (`/staff/*`)**: Role-filtered collapsible sidebar, `Cmd+K` / `Ctrl+K` command palette, real-time SSE notifications, date/multi-facet Operations Dashboard (Recharts), Department Workspace (TanStack Table + `@dnd-kit` Kanban + Map + Case Detail Drawer), 3-panel Manual Review Workspace (with concurrency locks & triage SLA), Mumbai Geographic Insights, and Admin SLA & Demo Console.
- **Multilingual & Explainable ML Pipeline**
  - Supports **English, Hindi (Devanagari), Marathi (Devanagari), and Hinglish** across 7 civic departments (`Roads`, `Water Supply`, `Electricity`, `Sanitation`, `Drainage`, `Public Health`, `Others`).
  - **Confidence-Based Selective Routing**: High-confidence predictions (`c(x) ≥ τ`) auto-route to the department; uncertain predictions or classifier outages safely defer to the **Manual Review Queue** with original scores and human corrections preserved.
  - **Auxiliary Intelligence**: Rule-based safety severity classifier (`Critical`, `High`, `Medium`, `Low`), TF-IDF + LSA + Haversine duplicate detection, multi-issue clause splitting, and human-in-the-loop candidate retraining/rollback.
- **Security, Privacy & Migrations**
  - **Argon2id** password hashing, SHA-256 `HttpOnly` cookie sessions, double-submit **CSRF** protection, login rate limiting/lockout, server-enforced object-level RBAC, automatic regex PII redaction (`[PHONE]`, `[EMAIL]`, `[ID_NUMBER]`, `[PAN_ID]`), EXIF metadata removal on uploads, and non-destructive **Alembic** migrations.

---

## System Architecture

```mermaid
flowchart TD
    Citizen["Citizen Portal (React + Vite)"] -->|"Cookies + CSRF"| API["FastAPI REST + SSE Gateway"]
    Staff["Staff Workspace (Dashboard / Kanban / Review / ML Lab)"] -->|"Role-Enforced RBAC"| API
    API --> Auth["Argon2id Auth & Session Store"]
    API --> ML["ML Layer (TF-IDF + Calibrated SVM, Severity, Multi-Issue, Duplicates)"]
    API --> Services["Workflow, Pillow EXIF-Stripped Uploads, PDF/QR Receipts"]
    API --> DB[("SQLite / PostgreSQL via SQLAlchemy + Alembic")]
    Scheduler["APScheduler (60s Interval)"] -->|"Idempotent Check"| SLA["Multi-Level SLA Engine (Triage + L1/L2/L3)"]
    SLA --> DB
    SLA -->|"SSE Broadcast"| Staff
```

---

## Screenshots

| Citizen Homepage | Operations Dashboard |
| :---: | :---: |
| ![Citizen Home](docs/screenshots/01_citizen_home.png) | ![Staff Dashboard](docs/screenshots/05_staff_dashboard.png) |

| 4-Step Submission Preview | ML Threshold Simulator |
| :---: | :---: |
| ![Report Wizard](docs/screenshots/02_report_step1_preview.png) | ![ML Threshold Simulator](docs/screenshots/08_ml_threshold_simulator.png) |

| 3-Panel Manual Review | Dark Mode & Demo Console |
| :---: | :---: |
| ![Manual Review](docs/screenshots/07_manual_review_3panel.png) | ![Dark Mode Console](docs/screenshots/11_dark_mode_demo_console.png) |

---

## Measured ML Evaluation & Verification Results

- **Historical v1 Benchmark** (`1,235` records: `864` train / `185` val / `186` test): `TF-IDF + Calibrated Linear SVM` @ `τ = 0.65` achieved **98.92% test accuracy** (`0.9887` macro-F1, **97.31%** coverage, **0.0%** selective risk).
- **Group-Split Multilingual v2 Benchmark** (`StratifiedGroupKFold` by `template_family`, `0` cross-split family/text overlap):
  - `Majority-Label Baseline`: Test Acc **8.96%**, Challenging Suite **14.63%**
  - `Word TF-IDF + Multinomial Naive Bayes`: Test Acc **61.69%**, Challenging Suite **80.49%**
  - `Word TF-IDF + Logistic Regression`: Test Acc **70.40%**, Challenging Suite **85.37%**
  - `Word TF-IDF + Calibrated Linear SVM` (**Selected** @ `τ = 0.55`): Val Macro-F1 **0.7068**, Test Acc **70.15%**, Challenging Suite **85.37%** (`100%` Hindi, `100%` Marathi, `100%` Hinglish, `100%` typos, `100%` short inputs), Brier `0.3714`
  - `Hybrid (Word+Char) TF-IDF + Calibrated SVM`: Test Acc **71.14%**, Challenging Suite **87.80%**, Brier `0.3496`
  - `TF-IDF + LSA Semantic + Logistic Regression`: Test Acc **70.40%**, Challenging Suite **78.05%**
- **Automated Test Verification**:
  - **Backend & ML (`pytest -v`)**: **12 / 12 passed** (`TC-01`–`TC-10` + Auth/CSRF/RBAC/Attachments/Kanban/PDF/Reopen/Multilingual/Duplicates/Severity)
  - **Frontend Build & Vitest**: `tsc && vite build` (**0 errors**), `vitest run` (**4 / 4 passed**)
  - **Playwright E2E QA**: **0 console errors**, **0 failed API requests**, **5 / 5 viewports passed** (`1440×900`, `1366×768`, `1024×768`, `768×1024`, `390×844`)

---

## Quick Start

```bash
# 1. Create virtual environment & install Python dependencies
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt

# 2. Install frontend dependencies & build production bundle
cd frontend && npm install && npm run build && cd ..

# 3. Launch CivicFlow (runs Alembic migrations, seeds demo data if empty, starts Uvicorn)
chmod +x run.sh
./run.sh
```

Open **http://127.0.0.1:8011** (or set `PORT=8000 ./run.sh`). Interactive Swagger API docs are at **http://127.0.0.1:8011/docs**.

### Demo Accounts (`CIVICFLOW_DEMO_MODE=true`)

Visit `/login` for one-click sign-in or use:
- **Administrator:** `admin@civicflow.demo` / `AdminDemo!2026`
- **Intake Operator:** `operator@civicflow.demo` / `OperatorDemo!2026`
- **Roads Officer:** `roads.officer@civicflow.demo` / `OfficerDemo!2026`
- **Water Officer:** `water.officer@civicflow.demo` / `OfficerDemo!2026`
- **Department Manager:** `manager@civicflow.demo` / `ManagerDemo!2026`
- **Citizen:** `citizen@civicflow.demo` / `CitizenDemo!2026`

> Set `CIVICFLOW_DEMO_MODE=false` in production to disable demo quick-login, clock simulation, and model outage controls.

---

## Documentation Index

- [INSTALLATION.md](INSTALLATION.md) — Environment setup, Alembic migrations, and configuration variables
- [ARCHITECTURE.md](ARCHITECTURE.md) — System, lifecycle, ML, review, SLA, and duplicate Mermaid diagrams
- [DATABASE_SCHEMA.md](DATABASE_SCHEMA.md) — SQLAlchemy / Alembic ER diagram & tables
- [API_DOCUMENTATION.md](API_DOCUMENTATION.md) — REST & SSE endpoints
- [ML_METHODOLOGY.md](ML_METHODOLOGY.md) — Benchmarks, leakage audit, severity, duplicates, and explainability
- [DATASET_CARD.md](DATASET_CARD.md) — Dataset provenance, languages, and limitations
- [SECURITY.md](SECURITY.md) — Argon2id, HttpOnly cookies, CSRF, RBAC, and PII redaction
- [TEST_REPORT.md](TEST_REPORT.md) — Pytest, Vitest, and 5-viewport Playwright QA results
- [DEMO_GUIDE.md](DEMO_GUIDE.md) — Presentation walkthrough & 10 one-click scenarios
- [CHANGELOG.md](CHANGELOG.md) — Release history (`v1.0.0` → `v2.0.0`)
- [PROJECT_PROGRESS.md](PROJECT_PROGRESS.md) — Phase-by-phase build log
- [docs/VIVA_PREPARATION.md](docs/VIVA_PREPARATION.md) — Technical defense Q&A

---

## Academic Disclosure

CivicFlow is a standalone academic demonstrator for the *Public Grievance Auto-Routing System (Team 11)* and is not affiliated with CPGRAMS or any live municipal government authority.
