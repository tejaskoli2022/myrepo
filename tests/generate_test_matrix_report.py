"""Run pytest and record structured Appendix F Prototype Test Case Matrix evidence."""

from __future__ import annotations

import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent

TEST_MATRIX_MAPPING = [
    ("TC-01", "High confidence", "Above threshold", "Route to predicted department", "test_tc01_high_confidence_auto_routing"),
    ("TC-02", "Low confidence", "Below threshold", "Send to manual review", "test_tc02_low_confidence_manual_review"),
    ("TC-03", "Empty text", "Blank description", "Show validation error", "test_tc03_empty_and_invalid_text_rejected"),
    ("TC-04", "Model unavailable", "Simulated timeout/outage", "Save for manual review", "test_tc04_model_unavailable_fallback_preserves_complaint"),
    ("TC-05", "Human correction", "Reviewer changes label", "Preserve both decisions", "test_tc05_human_correction_preserves_both_decisions"),
    ("TC-06", "Before deadline", "Open case; clock active", "No escalation", "test_tc06_tc07_tc08_tc10_sla_escalation_and_idempotency"),
    ("TC-07", "Past deadline", "Open case; clock expired", "Create one escalation", "test_tc06_tc07_tc08_tc10_sla_escalation_and_idempotency"),
    ("TC-08", "Scheduler retry", "Same case checked twice", "Do not duplicate event", "test_tc06_tc07_tc08_tc10_sla_escalation_and_idempotency"),
    ("TC-09", "Unauthorized action", "Citizen calls admin action", "Deny and log", "test_tc09_unauthorized_action_denied_and_logged"),
    ("TC-10", "Resolved case", "Scheduler scans closed case", "No escalation", "test_tc06_tc07_tc08_tc10_sla_escalation_and_idempotency"),
]


def main() -> int:
    proc = subprocess.run(
        [sys.executable, "-m", "pytest", "-v"],
        cwd=str(ROOT_DIR),
        capture_output=True,
        text=True,
        check=False,
    )
    output = proc.stdout + "\n" + proc.stderr

    cases = []
    for tc_id, scenario, setup, expected, func_name in TEST_MATRIX_MAPPING:
        passed = f"{func_name} PASSED" in output
        cases.append(
            {
                "id": tc_id,
                "scenario": scenario,
                "setup": setup,
                "expected_behavior": expected,
                "test_function": func_name,
                "status": "Pass" if passed else "Fail",
            }
        )

    payload = {
        "executed_at": datetime.now(timezone.utc).isoformat(),
        "exit_code": proc.returncode,
        "summary": "All Appendix F test cases verified via automated pytest suite."
        if proc.returncode == 0
        else "One or more test cases failed.",
        "cases": cases,
    }
    out_path = ROOT_DIR / "tests" / "test_results.json"
    out_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(f"Wrote test matrix evidence to {out_path} (exit_code={proc.returncode})")
    return proc.returncode


if __name__ == "__main__":
    raise SystemExit(main())
