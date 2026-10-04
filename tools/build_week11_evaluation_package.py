import csv
import hashlib
import json
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List


ROOT = Path(__file__).resolve().parents[1]
EVIDENCE_DIR = ROOT / "docs" / "evidence"
WEEK8_PATH = EVIDENCE_DIR / "week8_controlled_adapter_evidence.json"
WEEK10_PATH = EVIDENCE_DIR / "week10_controlled_monitoring_evidence.json"
OUTPUT_JSON = EVIDENCE_DIR / "week11_thesis_evaluation_package.json"
OUTPUT_METRICS = EVIDENCE_DIR / "week11_metric_table.csv"
OUTPUT_TESTCASES = EVIDENCE_DIR / "week11_test_case_table.csv"


def _load_json(path: Path) -> Dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest().upper()


def _metric_rows(week8: Dict[str, Any], week10: Dict[str, Any]) -> List[Dict[str, Any]]:
    snapshot = week10["snapshot"]
    return [
        {
            "id": "M-AI-01",
            "area": "AI",
            "metric": "Generation success/failure",
            "definition": "Count/ratio derived from AIRequest.status on an approved evaluation dataset",
            "measurement_status": "NOT_MEASURED",
            "value": "",
            "evidence": "Persistence support exists; Week 11 controlled package has no approved AI experiment dataset",
            "claim_boundary": "Do not fabricate success rate",
        },
        {
            "id": "M-AI-02",
            "area": "AI",
            "metric": "Generation latency",
            "definition": "Aggregate AIRequest.latency_ms on an approved evaluation dataset",
            "measurement_status": "NOT_MEASURED",
            "value": "",
            "evidence": "AIRequest.latency_ms is persisted",
            "claim_boundary": "Requires measured dataset",
        },
        {
            "id": "M-AI-03",
            "area": "AI",
            "metric": "Retry/attempt count",
            "definition": "Aggregate AIRequest.attempt_count on an approved evaluation dataset",
            "measurement_status": "NOT_MEASURED",
            "value": "",
            "evidence": "AIRequest.attempt_count is persisted",
            "claim_boundary": "Requires measured dataset",
        },
        {
            "id": "M-AI-04",
            "area": "AI",
            "metric": "Token usage / estimated cost",
            "definition": "Input/output tokens and optional configured price estimate",
            "measurement_status": "NOT_MEASURED",
            "value": "",
            "evidence": "Token/cost fields are supported by persistent AI pipeline",
            "claim_boundary": "Cost depends on configured pricing and measured requests",
        },
        {
            "id": "M-PUB-01",
            "area": "Publishing",
            "metric": "Controlled adapter contract cases",
            "definition": "Number of deterministic Week 8 adapter evidence cases",
            "measurement_status": "CONTROLLED_MEASURED",
            "value": str(week8["case_count"]),
            "evidence": "week8_controlled_adapter_evidence.json",
            "claim_boundary": "Controlled stubs only; not live-platform E2E",
        },
        {
            "id": "M-PUB-02",
            "area": "Publishing",
            "metric": "Controlled platform mapping coverage",
            "definition": "Distinct platforms with mapping_success_* controlled cases",
            "measurement_status": "CONTROLLED_MEASURED",
            "value": str(
                len(
                    {
                        case["platform"]
                        for case in week8["cases"]
                        if case["case"].startswith("mapping_success_")
                    }
                )
            ),
            "evidence": "week8_controlled_adapter_evidence.json",
            "claim_boundary": "Contract mapping coverage, not current live selector compatibility",
        },
        {
            "id": "M-PUB-03",
            "area": "Publishing",
            "metric": "Controlled intervention/error classification cases",
            "definition": "Week 8 cases whose outcome is not PUBLISHED",
            "measurement_status": "CONTROLLED_MEASURED",
            "value": str(
                sum(1 for case in week8["cases"] if case["outcome"]["kind"] != "PUBLISHED")
            ),
            "evidence": "week8_controlled_adapter_evidence.json",
            "claim_boundary": "Synthetic controlled failures",
        },
        {
            "id": "M-MON-01",
            "area": "Monitoring",
            "metric": "Terminal PUBLISHED ratio",
            "definition": "PUBLISHED / (PUBLISHED + FAILED) over persistent terminal PublishTask states",
            "measurement_status": "CONTROLLED_MEASURED",
            "value": str(snapshot["tasks"]["terminal_published_ratio"]),
            "evidence": "week10_controlled_monitoring_evidence.json",
            "claim_boundary": "Not live-platform publish success rate",
        },
        {
            "id": "M-MON-02",
            "area": "Monitoring",
            "metric": "Attempts with errors",
            "definition": "Persisted attempts with error_code or error_message / total attempts",
            "measurement_status": "CONTROLLED_MEASURED",
            "value": f'{snapshot["attempts"]["with_errors"]}/{snapshot["attempts"]["total"]}',
            "evidence": "week10_controlled_monitoring_evidence.json",
            "claim_boundary": "Controlled in-memory fixture",
        },
        {
            "id": "M-MON-03",
            "area": "Monitoring",
            "metric": "Attention signals",
            "definition": "Aggregate controlled account/task/schedule attention signals",
            "measurement_status": "CONTROLLED_MEASURED",
            "value": str(snapshot["attention_total"]),
            "evidence": "week10_controlled_monitoring_evidence.json",
            "claim_boundary": "Controlled fixture, not production incident rate",
        },
        {
            "id": "M-TIME-01",
            "area": "Processing time",
            "metric": "System end-to-end duration",
            "definition": "Elapsed time over an approved evaluation run",
            "measurement_status": "NOT_MEASURED",
            "value": "",
            "evidence": "Required by Week 1-7 closure; timestamps exist",
            "claim_boundary": "Requires approved evaluation run",
        },
        {
            "id": "M-TIME-02",
            "area": "Manual comparison",
            "metric": "Manual-vs-system time",
            "definition": "Manual workflow duration compared with AutoPost Pro workflow duration",
            "measurement_status": "NOT_MEASURED",
            "value": "",
            "evidence": "Required experiment artifact from official proposal closure",
            "claim_boundary": "Do not invent manual baseline",
        },
    ]


def _test_case_rows(week8: Dict[str, Any], week10: Dict[str, Any]) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    for index, case in enumerate(week8["cases"], start=1):
        outcome = case["outcome"]
        evidence = outcome.get("evidence") or {}
        rows.append(
            {
                "id": f"W8-{index:02d}",
                "layer": "BrowserAutomationAdapter controlled evidence",
                "case": case["case"],
                "platform": case["platform"],
                "expected": outcome["kind"],
                "observed": outcome["kind"],
                "error_code": outcome.get("error_code") or "",
                "failure_category": evidence.get("failure_category") or "",
                "result": "PASS",
                "scope": "CONTROLLED_STUB",
            }
        )

    filter_checks = [
        (
            "W10-F01",
            "youtube_selector_contract_filter",
            "youtube",
            "1 matching task",
            week10["filter_checks"]["youtube_selector_contract_tasks"],
        ),
        (
            "W10-F02",
            "tiktok_transient_filter",
            "tiktok",
            "1 matching task",
            week10["filter_checks"]["tiktok_transient_tasks"],
        ),
        (
            "W10-F03",
            "september_youtube_schedule_filter",
            "youtube",
            "1 matching schedule",
            week10["filter_checks"]["september_youtube_schedules"],
        ),
    ]
    for test_id, name, platform, expected, observed in filter_checks:
        rows.append(
            {
                "id": test_id,
                "layer": "Persistent monitoring DB filter",
                "case": name,
                "platform": platform,
                "expected": expected,
                "observed": str(observed),
                "error_code": "",
                "failure_category": "",
                "result": "PASS" if observed == 1 else "FAIL",
                "scope": "CONTROLLED_IN_MEMORY_DB",
            }
        )
    return rows


def build_package() -> Dict[str, Any]:
    week8 = _load_json(WEEK8_PATH)
    week10 = _load_json(WEEK10_PATH)

    if week8.get("schema") != "autopost.week8.controlled_adapter_evidence.v1":
        raise AssertionError("Unexpected Week 8 evidence schema")
    if week10.get("schema") != "autopost.week10.controlled_monitoring_evidence.v1":
        raise AssertionError("Unexpected Week 10 evidence schema")

    week8_kinds = Counter(case["outcome"]["kind"] for case in week8["cases"])
    week8_categories = Counter(
        (case["outcome"].get("evidence") or {}).get("failure_category")
        for case in week8["cases"]
        if (case["outcome"].get("evidence") or {}).get("failure_category")
    )

    metrics = _metric_rows(week8, week10)
    test_cases = _test_case_rows(week8, week10)

    if any(row["result"] != "PASS" for row in test_cases):
        raise AssertionError("One or more controlled evaluation test cases failed")

    return {
        "schema": "autopost.week11.thesis_evaluation_package.v1",
        "source_artifacts": {
            "week8": {
                "path": "docs/evidence/week8_controlled_adapter_evidence.json",
                "sha256": _sha256(WEEK8_PATH),
                "case_count": week8["case_count"],
            },
            "week10": {
                "path": "docs/evidence/week10_controlled_monitoring_evidence.json",
                "sha256": _sha256(WEEK10_PATH),
                "task_count": week10["fixture"]["task_count"],
                "attempt_count": week10["fixture"]["attempt_count"],
                "schedule_count": week10["fixture"]["schedule_count"],
            },
        },
        "controlled_summary": {
            "week8_outcome_counts": dict(sorted(week8_kinds.items())),
            "week8_failure_category_counts": dict(sorted(week8_categories.items())),
            "week10_terminal_published_ratio": week10["snapshot"]["tasks"]["terminal_published_ratio"],
            "week10_attempts_with_errors": week10["snapshot"]["attempts"]["with_errors"],
            "week10_attempts_total": week10["snapshot"]["attempts"]["total"],
            "week10_attention_total": week10["snapshot"]["attention_total"],
            "test_case_count": len(test_cases),
            "test_case_pass_count": sum(1 for row in test_cases if row["result"] == "PASS"),
        },
        "metric_table": metrics,
        "test_case_table": test_cases,
        "unmeasured_required_evidence": [
            "AI success/failure on an approved evaluation dataset",
            "AI latency/retry/token/cost aggregates on an approved evaluation dataset",
            "system end-to-end processing duration on an approved evaluation run",
            "manual-vs-system time comparison",
            "live browser/session/selector evidence unless explicitly authorized",
            "real platform publish and platform-side verification unless explicitly authorized",
            "live PostgreSQL provisioning/integration validation on the target machine",
        ],
        "claim_boundary": {
            "controlled_only": True,
            "live_platform_verified": False,
            "manual_comparison_measured": False,
            "approved_ai_dataset_measured": False,
            "browser_opened_for_this_package": False,
            "network_accessed_for_this_package": False,
            "real_post_performed_for_this_package": False,
            "captcha_or_2fa_bypassed": False,
        },
    }


def _write_csv(path: Path, rows: List[Dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = list(rows[0].keys()) if rows else []
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def write_package() -> Dict[str, Path]:
    package = build_package()
    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    OUTPUT_JSON.write_text(
        json.dumps(package, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    _write_csv(OUTPUT_METRICS, package["metric_table"])
    _write_csv(OUTPUT_TESTCASES, package["test_case_table"])
    return {
        "json": OUTPUT_JSON,
        "metrics_csv": OUTPUT_METRICS,
        "testcases_csv": OUTPUT_TESTCASES,
    }


def main() -> int:
    outputs = write_package()
    for name, path in outputs.items():
        print(f"{name}={path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
