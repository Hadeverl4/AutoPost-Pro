import statistics
from datetime import datetime
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence


TIMING_SUMMARY_SCHEMA = "autopost.evaluation.manual_vs_system.v1"


def _parse_timestamp(value: Any, field: str, sample_id: str) -> datetime:
    text = str(value or "").strip()
    if not text:
        raise ValueError(f"{sample_id}: {field} is required.")
    try:
        parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError(f"{sample_id}: {field} must be ISO-8601.") from exc
    if parsed.tzinfo is None:
        raise ValueError(f"{sample_id}: {field} must include a timezone offset.")
    return parsed


def _duration_seconds(start: datetime, end: datetime, field: str, sample_id: str) -> float:
    seconds = (end - start).total_seconds()
    if seconds < 0:
        raise ValueError(f"{sample_id}: {field} end precedes start.")
    return round(seconds, 3)


def summarize_manual_vs_system(
    rows: Iterable[Mapping[str, Any]],
    expected_sample_ids: Optional[Sequence[str]] = None,
) -> Dict[str, Any]:
    samples: List[Dict[str, Any]] = []
    seen = set()

    for index, raw in enumerate(rows, start=1):
        sample_id = str(raw.get("sample_id") or "").strip()
        if not sample_id:
            raise ValueError(f"Row {index}: sample_id is required.")
        if sample_id in seen:
            raise ValueError(f"Duplicate sample_id: {sample_id}")
        seen.add(sample_id)

        manual_start = _parse_timestamp(raw.get("manual_start_iso"), "manual_start_iso", sample_id)
        manual_end = _parse_timestamp(raw.get("manual_end_iso"), "manual_end_iso", sample_id)
        system_start = _parse_timestamp(
            raw.get("system_workflow_start_iso"),
            "system_workflow_start_iso",
            sample_id,
        )
        system_end = _parse_timestamp(
            raw.get("system_workflow_end_iso"),
            "system_workflow_end_iso",
            sample_id,
        )
        review_start = _parse_timestamp(raw.get("review_start_iso"), "review_start_iso", sample_id)
        review_end = _parse_timestamp(raw.get("review_end_iso"), "review_end_iso", sample_id)

        manual_seconds = _duration_seconds(manual_start, manual_end, "manual workflow", sample_id)
        system_seconds = _duration_seconds(system_start, system_end, "system workflow", sample_id)
        review_seconds = _duration_seconds(review_start, review_end, "review", sample_id)

        if review_start < system_start or review_end > system_end:
            raise ValueError(
                f"{sample_id}: review interval must be inside the system workflow interval."
            )

        final_status = str(raw.get("final_status") or "").strip()
        if not final_status:
            raise ValueError(f"{sample_id}: final_status is required.")

        time_saved_seconds = round(manual_seconds - system_seconds, 3)
        reduction_percent = (
            round((time_saved_seconds / manual_seconds) * 100.0, 4)
            if manual_seconds > 0
            else None
        )

        samples.append(
            {
                "sample_id": sample_id,
                "source_filename": str(raw.get("source_filename") or "").strip(),
                "target_platforms": str(raw.get("target_platforms") or "").strip(),
                "manual_seconds": manual_seconds,
                "system_workflow_seconds": system_seconds,
                "review_seconds": review_seconds,
                "time_saved_seconds": time_saved_seconds,
                "time_reduction_percent": reduction_percent,
                "final_status": final_status,
                "retry_count": str(raw.get("retry_count") or "").strip(),
                "error_notes": str(raw.get("error_notes") or "").strip(),
            }
        )

    if not samples:
        raise ValueError("Timing sheet must contain at least one completed sample.")

    if expected_sample_ids is not None:
        expected = [str(item).strip() for item in expected_sample_ids if str(item).strip()]
        if len(expected) != len(set(expected)):
            raise ValueError("Expected sample IDs contain duplicates.")
        observed = [row["sample_id"] for row in samples]
        missing = sorted(set(expected) - set(observed))
        extra = sorted(set(observed) - set(expected))
        if missing or extra or len(observed) != len(expected):
            parts = []
            if missing:
                parts.append("missing: " + ", ".join(missing))
            if extra:
                parts.append("extra: " + ", ".join(extra))
            raise ValueError(
                "Timing sheet must match the frozen dataset sample set"
                + (": " + "; ".join(parts) if parts else ".")
            )

    manual = [row["manual_seconds"] for row in samples]
    system = [row["system_workflow_seconds"] for row in samples]
    review = [row["review_seconds"] for row in samples]
    saved = [row["time_saved_seconds"] for row in samples]

    median_manual = float(statistics.median(manual))
    median_system = float(statistics.median(system))
    median_reduction = (
        ((median_manual - median_system) / median_manual) * 100.0
        if median_manual > 0
        else None
    )

    return {
        "schema": TIMING_SUMMARY_SCHEMA,
        "sample_count": len(samples),
        "summary": {
            "median_manual_seconds": round(median_manual, 3),
            "median_system_workflow_seconds": round(median_system, 3),
            "median_review_seconds": round(float(statistics.median(review)), 3),
            "median_time_saved_seconds": round(float(statistics.median(saved)), 3),
            "median_based_time_reduction_percent": (
                round(median_reduction, 4) if median_reduction is not None else None
            ),
        },
        "samples": samples,
        "claim_boundary": {
            "same_task_set_required": True,
            "unittest_runtime_is_not_workflow_time": True,
            "controlled_fixture_runtime_is_not_workflow_time": True,
        },
    }
