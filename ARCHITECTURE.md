# System Architecture — CivicFlow

CivicFlow is the v2 upgrade of the **Public Grievance Auto-Routing System (Team 11)**, separating the public citizen portal from the authenticated staff workspace while keeping backend ML inference, duplicate checking, and SLA enforcement unified.

## High-Level System Architecture

```mermaid
flowchart TD
    Citizen["Citizen Portal (React + Vite)"] -->|"HTTPS / Cookies + CSRF"| API["FastAPI REST + SSE Gateway"]
    Staff["Staff Workspace (Dashboard / Kanban / Review / ML Lab)"] -->|"Role-Enforced RBAC"| API
    API --> Auth["Argon2id Auth & Session Store"]
    API --> ML["ML Intelligence Layer (TF-IDF + Calibrated SVM, Severity, Multi-Issue, Duplicates)"]
    API --> Services["Case Workflow, Attachments (EXIF-stripped), PDF/QR Receipts"]
    API --> DB[("SQLite / PostgreSQL via SQLAlchemy + Alembic")]
    Scheduler["APScheduler (60s Interval)"] -->|"Idempotent Check"| SLA["Multi-Level SLA Engine (Triage + L1/L2/L3)"]
    SLA --> DB
    SLA -->|"SSE Broadcast"| Staff
```

## Complaint Lifecycle

```mermaid
stateDiagram-v2
    [*] --> Received: Citizen Submits & PII Redacted
    Received --> Routed: Confidence >= tau (Auto-Routed)
    Received --> ManualReview: Confidence < tau or Model Offline
    ManualReview --> Routed: Operator Confirms or Overrides
    Routed --> InProgress: Officer Starts Work
    InProgress --> AwaitingInfo: Info Requested
    AwaitingInfo --> InProgress: Citizen Responds
    InProgress --> Resolved: Resolution Evidence Submitted
    Resolved --> InProgress: Citizen Requests Reopen
```

## ML Classification & Fallback Pipeline

```mermaid
flowchart LR
    Raw["Raw Input"] --> PII["PII Redaction (Phone/Email/Aadhaar/PAN)"]
    PII --> Lang["Language Detection (EN/HI/MR/Hinglish)"]
    Lang --> Norm["Normalization & Civic Concept Expansion"]
    Norm --> Vec["TF-IDF Feature Extraction"]
    Vec --> SVM["Calibrated Linear SVM + Severity Classifier"]
    SVM -->|"Confidence >= tau"| Dept["Auto-Route to Department + Start Priority SLA"]
    SVM -->|"Confidence < tau"| Rev["Manual Review Queue (6h Triage SLA)"]
    SVM -->|"ModelUnavailableError"| Rev
```

## Human Review & Feedback Workflow

```mermaid
flowchart LR
    Queue["Manual Review Queue"] --> Lock["Acquire 5-min Reviewer Lock"]
    Lock --> Inspect["Inspect Complaint, Highlighted Terms & Top-3 Scores"]
    Inspect -->|"Confirm"| DeptQueue["Route to Department (Original ML Score Preserved)"]
    Inspect -->|"Override + Reason"| Feedback["Save TrainingFeedback (PENDING)"]
    Feedback --> AdminMod["Admin Approves / Rejects Example"]
    AdminMod --> Retrain["Train & Evaluate Candidate Model"]
```

## SLA Escalation Workflow

```mermaid
flowchart TD
    Tick["Scheduler Run / Simulated Clock"] --> Scan["Scan Open Complaints (status != Resolved)"]
    Scan --> Triage{"Unassigned & now > triage_deadline?"}
    Triage -->|"Yes"| EscT["Create L1 Intake Triage Escalation (Idempotent)"]
    Scan --> DeptSLA{"Assigned & now > sla_deadline?"}
    DeptSLA -->|"0-50% overdue"| L1["L1 Assigned Officer Escalation"]
    DeptSLA -->|"50-100% overdue"| L2["L2 Department Manager Escalation"]
    DeptSLA -->|"100%+ overdue"| L3["L3 Administrative Escalation"]
```

## Duplicate Detection Workflow

```mermaid
flowchart LR
    Input["New Complaint + Optional Coordinates/Ward"] --> Filter["Recent Public Complaints (45-day window)"]
    Filter --> Sim["Word + Char TF-IDF + LSA Cosine Similarity"]
    Sim --> Geo["Haversine Distance + Ward + Dept Compatibility"]
    Geo -->|"Score >= 0.42"| Candidates["Return Privacy-Safe Matches (Follow / Also Affected / Continue)"]
```
