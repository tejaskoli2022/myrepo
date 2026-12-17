# University Evaluation & Presentation Demo Guide — CivicFlow

## 1. Launching the Application
```bash
./run.sh
```
Open **http://127.0.0.1:8000** (or `http://127.0.0.1:8011` if using a custom port).

## 2. Demo Accounts (`DEMO_MODE=true`)
Available on `/login` under **University Evaluation Demo Accounts**:
- **Citizen:** `citizen@civicflow.demo` / `CitizenDemo!2026`
- **Intake Operator:** `operator@civicflow.demo` / `OperatorDemo!2026`
- **Roads Officer:** `roads.officer@civicflow.demo` / `OfficerDemo!2026`
- **Water Officer:** `water.officer@civicflow.demo` / `OfficerDemo!2026`
- **Department Manager:** `manager@civicflow.demo` / `ManagerDemo!2026`
- **Administrator:** `admin@civicflow.demo` / `AdminDemo!2026`

> Note: Setting `CIVICFLOW_DEMO_MODE=false` completely disables demo quick-login, virtual clock simulation, model outage simulation, and scenario triggers.

## 3. Recommended Live Presentation Flow
1. **Citizen Home (`/`)**: Show the city skyline hero, live DB-backed resolution stats, and interactive civic category cards.
2. **4-Step Submission (`/report`)**: Type an issue (or Hinglish/Hindi/Marathi example) to demonstrate debounced live ML routing, PII masking, Mumbai map pin drop, similar-issue check, and downloadable PDF + QR receipt.
3. **Track Complaint (`/track?id=GRV-2026-0001`)**: Show live timeline, SLA progress bar, and resolution feedback/reopening.
4. **Staff Operations (`/staff/dashboard`, `/staff/complaints`)**: Sign in as `admin@civicflow.demo` to show clickable KPI cards, Recharts trends, Table/Kanban/Map views, and Case Detail Drawer.
5. **3-Panel Manual Review (`/staff/review`)**: Show highlighted terms, top-3 predictions, threshold marker, and structured override preserving the original ML decision.
6. **ML Intelligence Lab (`/staff/ml-lab`)**: Interact with the 0–100% **Threshold Simulator**, click **Confusion Matrix** cells to inspect redacted examples, and run the **Live Prediction Playground**.
7. **SLA & Demo Console (`/staff/settings`)**: Run any of the 10 one-click scenarios (including model outage fallback and SLA breach escalation) or reset demo data safely.
