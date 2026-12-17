#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT_DIR"

if [ ! -f "ml/artifacts/grievance_router_pipeline.joblib" ]; then
  echo "Training v1 baseline ML artifacts..."
  .venv/bin/python -m ml.build_dataset
  .venv/bin/python -m ml.train_evaluate
fi

if [ ! -f "ml/artifacts/grievance_router_v2.joblib" ]; then
  echo "Training v2 group-split multilingual ML artifacts..."
  .venv/bin/python -m ml.build_dataset_v2
  .venv/bin/python -m ml.train_evaluate_v2
fi

if [ ! -d "frontend/dist" ]; then
  echo "Building CivicFlow React frontend..."
  (cd frontend && npm run build)
fi

if [ -f "data/grievance_system.db" ]; then
  echo "Ensuring Alembic database schema is up to date..."
  .venv/bin/alembic upgrade head || true
fi

PORT="${PORT:-8011}"
echo "Starting CivicFlow (Public Grievance Auto-Routing System v2.0) at http://127.0.0.1:${PORT}"
exec .venv/bin/uvicorn backend.main:app --host 127.0.0.1 --port "${PORT}"
