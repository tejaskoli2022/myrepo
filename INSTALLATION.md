# Installation & Setup Guide — CivicFlow

## System Requirements
- **OS:** macOS (Apple Silicon / Intel), Linux, or Windows WSL2
- **Python:** 3.12 or 3.13 (project tested on Python 3.13.2)
- **Node.js:** v20+ (project tested on Node v22.18.0 & npm 10.9.3)
- **Hardware:** Standard laptop (no dedicated GPU required; runs offline on localhost after installation)

## 1. Python Virtual Environment & Backend Dependencies
```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

## 2. Database Migration (Alembic)
Existing v1 databases (`data/grievance_system.db`) are upgraded non-destructively:
```bash
# If upgrading an existing v1 database without an alembic_version table:
.venv/bin/alembic stamp 0001_v1_baseline
.venv/bin/alembic upgrade head
```

## 3. ML Dataset & Artifacts
If `ml/artifacts/` does not yet contain the trained bundles:
```bash
.venv/bin/python -m ml.build_dataset
.venv/bin/python -m ml.train_evaluate
.venv/bin/python -m ml.build_dataset_v2
.venv/bin/python -m ml.train_evaluate_v2
```

## 4. Frontend Dependencies & Production Build
```bash
cd frontend
npm install
npm run build
cd ..
```

## 5. Run the Platform
```bash
chmod +x run.sh
./run.sh
```
Or specify a custom port / production demo toggle:
```bash
CIVICFLOW_DEMO_MODE=true .venv/bin/uvicorn backend.main:app --host 127.0.0.1 --port 8011
```

## 6. Environment Variables
| Variable | Default | Description |
| :--- | :--- | :--- |
| `DATABASE_URL` | `sqlite:///data/grievance_system.db` | SQLite or PostgreSQL connection string |
| `CIVICFLOW_SECRET_KEY` | Random dev fallback | Set a fixed secret in production |
| `CIVICFLOW_DEMO_MODE` | `true` | Enables/disables demo login, time offset, and simulation endpoints |
| `CIVICFLOW_COOKIE_SECURE` | `false` | Set `true` behind HTTPS |
| `CIVICFLOW_CORS_ORIGINS` | `http://127.0.0.1:8000,...` | Comma-separated allowed origins |
