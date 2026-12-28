"""
demo_integrity.py
-----------------
Safe, non-persistent integrity demonstrations.

Run:
    python demo_integrity.py
    python demo_integrity.py --scenario clean
    python demo_integrity.py --scenario forged
    python demo_integrity.py --scenario duplicate
    python demo_integrity.py --scenario cross-hive

All records are synthetic and remain in memory. This module never opens the
application database, writes harvests, creates batches, or submits blockchain
transactions. Its output is explicitly marked as test data.
"""
from __future__ import annotations

import argparse
import json

import integrity


def scenarios() -> dict:
    clean = {
        "hives": [{"hive": "DEMO-H001", "before": 50.0, "after": 42.0}],
        "extracted": 8.0,
        "recorded": 8.0,
        "moisture": 18.0,
    }
    forged = {
        "hives": [{"hive": "DEMO-H002", "before": 50.0, "after": 42.0}],
        "extracted": 14.0,
        "recorded": 8.0,
        "moisture": 18.0,
    }
    duplicate = [
        {"id": "DEMO-HI-001", "hives": [{"hive": "DEMO-H003", "before": 48.2, "after": 40.2}],
         "extracted": 14.0, "recorded": 8.0, "status": integrity.MISMATCH},
        {"id": "DEMO-HI-002", "hives": [{"hive": "DEMO-H003", "before": 48.2, "after": 40.2}],
         "extracted": 14.0, "recorded": 8.0, "status": integrity.MISMATCH},
        {"id": "DEMO-HI-003", "hives": [{"hive": "DEMO-H003", "before": 48.2, "after": 40.2}],
         "extracted": 14.0, "recorded": 8.0, "status": integrity.MISMATCH},
    ]
    cross_hive = {
        "harvests": [{
            "id": "DEMO-HI-004",
            "hives": [
                {"hive": "DEMO-H004", "before": 30.0, "after": 28.0},
                {"hive": "DEMO-H005", "before": 40.0, "after": 38.0},
            ],
            "extracted": 4.0, "recorded": 4.0, "status": integrity.MATCH,
        }],
        "batches": [
            {"id": "DEMO-HC-004", "hive": "DEMO-H004", "qty": 2.0},
            {"id": "DEMO-HC-005", "hive": "DEMO-H005", "qty": 2.0},
        ],
    }
    return {
        "clean": {"description": "Consistent single-hive harvest", "payload": clean},
        "forged": {"description": "Extracted and recorded weights disagree", "payload": forged},
        "duplicate": {"description": "Repeated mismatched harvest submissions for one hive", "payload": duplicate},
        "cross-hive": {"description": "One event covers two hives without per-hive extracted weights", "payload": cross_hive},
    }


def run_scenario(name: str) -> dict:
    item = scenarios()[name]
    payload = item["payload"]
    result = {"scenario": name, "description": item["description"],
              "test_data": True, "persisted": False}
    if name in ("clean", "forged"):
        status, reasons, evidence = integrity.evaluate(payload)
        result.update(status=status, reasons=reasons, evidence=evidence,
                      passed=(status == (integrity.MATCH if name == "clean" else integrity.MISMATCH)))
    elif name == "duplicate":
        report = integrity.audit_all(payload, [])
        repeated = [f for f in report["findings"] if f["check"] == "repeat_offender"]
        result.update(report=report, passed=bool(repeated))
    else:
        report = integrity.audit_all(payload["harvests"], payload["batches"])
        result.update(report=report,
                      passed=(report.get("harvests_with_multi_hive_attribution_gap") == 1))
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description="Run safe, non-persistent HiveTrust integrity demos.")
    parser.add_argument("--scenario", choices=sorted(scenarios()), help="run one scenario; default runs all")
    args = parser.parse_args()
    names = [args.scenario] if args.scenario else list(scenarios())
    output = {
        "mode": "DEMO_TEST_ONLY",
        "database_accessed": False,
        "blockchain_accessed": False,
        "results": [run_scenario(name) for name in names],
    }
    output["all_passed"] = all(item["passed"] for item in output["results"])
    print(json.dumps(output, indent=2))
    return 0 if output["all_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
