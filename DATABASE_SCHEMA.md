# Database Schema — CivicFlow (Alembic Revision `0002_v2_civicflow_upgrade`)

CivicFlow uses SQLAlchemy 2.x ORM with Alembic migrations (`backend/migrations/`). Existing v1 SQLite databases are upgraded in place via `alembic stamp 0001_v1_baseline && alembic upgrade head` without losing existing complaints.

## Entity-Relationship Diagram

```mermaid
erDiagram
    departments ||--o{ complaints : receives
    departments ||--o{ sla_configs : configures
    departments ||--o{ users : employs
    users ||--o{ user_sessions : authenticates
    users ||--o{ complaints : submits_or_handles
    complaints ||--o{ routing_decisions : logs
    complaints ||--o{ status_history : tracks
    complaints ||--o{ escalations : triggers
    complaints ||--o{ complaint_attachments : stores
    complaints ||--o{ complaint_notes : annotates
    complaints ||--o{ resolution_evidences : documents
    complaints ||--o{ citizen_feedbacks : collects
    complaints ||--o{ complaint_supports : counts
    complaints ||--o{ complaint_relationships : links
    complaints ||--o{ training_feedbacks : curates
```

## Tables Summary
- **Core v1 Preserved Tables:** `departments`, `sla_configs`, `complaints`, `routing_decisions`, `status_history`, `escalations`, `audit_logs`
- **v2 Auth & RBAC:** `users` (Argon2id hashes, failed-attempt lockout), `user_sessions` (SHA-256 session token hash + CSRF token + expiry)
- **v2 Evidence & Collaboration:** `complaint_attachments` (UUID filenames, EXIF stripped), `complaint_notes` (`INTERNAL` vs `CITIZEN_VISIBLE`), `resolution_evidences`, `citizen_feedbacks`
- **v2 Intelligence & Community:** `complaint_relationships` (duplicate candidates & multi-issue child links), `complaint_supports` (unique `(complaint_pk, voter_key)`), `notifications`, `training_feedbacks`, `model_versions`
