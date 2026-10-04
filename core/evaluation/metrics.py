import hashlib
import json
import statistics
import uuid
from collections import Counter
from decimal import Decimal
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence

from sqlalchemy import select
from sqlalchemy.orm import Session

from core.db.models import AIRequest, ContentQualityResult, GeneratedContent


AI_DATASET_SCHEMA = "autopost.evaluation.ai_dataset.v1"
AI_EXPORT_SCHEMA = "autopost.evaluation.ai_metrics_export.v1"
NON_TERMINAL_AI_STATUSES = {"PENDING", "PROCESSING"}


def _split_multi_value(value: Any) -> List[str]:
    if value is None:
        return []
    if isinstance(value, (list, tuple, set)):
        items = value
    else:
        items = str(value).replace(",", ";").split(";")
    normalized: List[str] = []
    seen = set()
    for item in items:
        text = str(item).strip()
        if text and text.casefold() not in seen:
            seen.add(text.casefold())
            normalized.append(text)
    return normalized


def normalize_dataset_rows(rows: Iterable[Mapping[str, Any]]) -> List[Dict[str, Any]]:
    normalized: List[Dict[str, Any]] = []
    seen_ids = set()
    for index, raw in enumerate(rows, start=1):
        sample_id = str(raw.get("sample_id") or "").strip()
        source_filename = str(raw.get("source_filename") or "").strip()
        source_text = str(raw.get("source_text") or "").strip()
        target_platforms = _split_multi_value(raw.get("target_platforms"))
        target_keywords = _split_multi_value(raw.get("target_keywords"))
        notes = str(raw.get("notes") or "").strip()

        if not sample_id:
            raise ValueError(f"Row {index}: sample_id is required.")
        if sample_id in seen_ids:
            raise ValueError(f"Duplicate sample_id: {sample_id}")
        if not source_filename:
            raise ValueError(f"Row {index} ({sample_id}): source_filename is required.")
        if not source_text:
            raise ValueError(f"Row {index} ({sample_id}): source_text is required.")
        if not target_platforms:
            raise ValueError(f"Row {index} ({sample_id}): target_platforms is required.")

        seen_ids.add(sample_id)
        normalized.append(
            {
                "sample_id": sample_id,
                "source_filename": source_filename,
                "source_text": source_text,
                "target_keywords": target_keywords,
                "target_platforms": target_platforms,
                "notes": notes,
            }
        )
    if not normalized:
        raise ValueError("Evaluation dataset must contain at least one data row.")
    return normalized


def dataset_payload(
    rows: Iterable[Mapping[str, Any]],
    *,
    dataset_name: str,
    dataset_version: str,
) -> Dict[str, Any]:
    name = str(dataset_name or "").strip()
    version = str(dataset_version or "").strip()
    if not name:
        raise ValueError("dataset_name is required.")
    if not version:
        raise ValueError("dataset_version is required.")
    return {
        "schema": AI_DATASET_SCHEMA,
        "dataset_name": name,
        "dataset_version": version,
        "rows": normalize_dataset_rows(rows),
    }


def dataset_sha256(payload: Mapping[str, Any]) -> str:
    canonical = json.dumps(
        dict(payload),
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest().upper()


def validate_frozen_manifest(manifest: Mapping[str, Any]) -> Dict[str, Any]:
    if manifest.get("schema") != AI_DATASET_SCHEMA:
        raise ValueError("Unsupported evaluation dataset schema.")
    payload = dataset_payload(
        manifest.get("rows") or [],
        dataset_name=str(manifest.get("dataset_name") or ""),
        dataset_version=str(manifest.get("dataset_version") or ""),
    )
    expected_hash = dataset_sha256(payload)
    actual_hash = str(manifest.get("dataset_sha256") or "").upper()
    if actual_hash != expected_hash:
        raise ValueError("Evaluation dataset SHA-256 does not match its frozen rows.")
    if not str(manifest.get("approved_by") or "").strip():
        raise ValueError("Frozen dataset must record approved_by.")
    return {
        **payload,
        "dataset_sha256": expected_hash,
        "approved_by": str(manifest.get("approved_by")).strip(),
        "frozen_at": str(manifest.get("frozen_at") or "").strip(),
    }


def normalize_run_map(
    manifest: Mapping[str, Any],
    run_map_rows: Iterable[Mapping[str, Any]],
) -> List[Dict[str, Any]]:
    validated = validate_frozen_manifest(manifest)
    sample_ids = [row["sample_id"] for row in validated["rows"]]
    expected = set(sample_ids)
    by_sample: Dict[str, Dict[str, Any]] = {}

    for index, raw in enumerate(run_map_rows, start=1):
        sample_id = str(raw.get("sample_id") or "").strip()
        request_text = str(raw.get("ai_request_id") or "").strip()
        if not sample_id:
            raise ValueError(f"Run map row {index}: sample_id is required.")
        if sample_id not in expected:
            raise ValueError(f"Run map contains unknown sample_id: {sample_id}")
        if sample_id in by_sample:
            raise ValueError(f"Run map contains duplicate sample_id: {sample_id}")
        request_id: Optional[uuid.UUID] = None
        if request_text:
            try:
                request_id = uuid.UUID(request_text)
            except ValueError as exc:
                raise ValueError(
                    f"Run map sample {sample_id}: ai_request_id is not a valid UUID."
                ) from exc
        by_sample[sample_id] = {
            "sample_id": sample_id,
            "ai_request_id": request_id,
        }

    missing_samples = [sample_id for sample_id in sample_ids if sample_id not in by_sample]
    if missing_samples:
        raise ValueError(
            "Run map must include every frozen sample_id; missing: "
            + ", ".join(missing_samples)
        )
    return [by_sample[sample_id] for sample_id in sample_ids]


def _decimal_float(value: Optional[Decimal]) -> Optional[float]:
    return float(value) if value is not None else None


def _mean(values: Sequence[float]) -> Optional[float]:
    if not values:
        return None
    return round(float(statistics.fmean(values)), 4)


def _median(values: Sequence[float]) -> Optional[float]:
    if not values:
        return None
    return round(float(statistics.median(values)), 4)


def _iso(value: Any) -> Optional[str]:
    return value.isoformat() if value is not None else None


def build_ai_evaluation_export(
    db: Session,
    manifest: Mapping[str, Any],
    run_map_rows: Iterable[Mapping[str, Any]],
) -> Dict[str, Any]:
    validated_manifest = validate_frozen_manifest(manifest)
    normalized_map = normalize_run_map(validated_manifest, run_map_rows)
    request_ids = [
        row["ai_request_id"] for row in normalized_map if row["ai_request_id"] is not None
    ]

    requests: Dict[uuid.UUID, AIRequest] = {}
    generated_by_request: Dict[uuid.UUID, GeneratedContent] = {}
    quality_by_version: Dict[uuid.UUID, ContentQualityResult] = {}

    if request_ids:
        request_rows = db.scalars(
            select(AIRequest).where(AIRequest.id.in_(request_ids))
        ).all()
        requests = {item.id: item for item in request_rows}

        generated_rows = db.scalars(
            select(GeneratedContent)
            .where(GeneratedContent.ai_request_id.in_(request_ids))
            .order_by(GeneratedContent.created_at.asc())
        ).all()
        for item in generated_rows:
            generated_by_request.setdefault(item.ai_request_id, item)

        version_ids = [
            item.content_version_id
            for item in generated_by_request.values()
            if item.content_version_id is not None
        ]
        if version_ids:
            quality_rows = db.scalars(
                select(ContentQualityResult)
                .where(ContentQualityResult.content_version_id.in_(version_ids))
                .order_by(ContentQualityResult.created_at.asc())
            ).all()
            for item in quality_rows:
                # Keep the first persisted evaluation for the generated version.
                # Later manual re-evaluations must not silently replace the
                # baseline score used by the experiment export.
                quality_by_version.setdefault(item.content_version_id, item)

    manifest_rows = {
        row["sample_id"]: row for row in validated_manifest["rows"]
    }
    samples: List[Dict[str, Any]] = []
    for mapping in normalized_map:
        sample_id = mapping["sample_id"]
        request_id = mapping["ai_request_id"]
        request = requests.get(request_id) if request_id is not None else None
        generated = (
            generated_by_request.get(request.id)
            if request is not None
            else None
        )
        quality = (
            quality_by_version.get(generated.content_version_id)
            if generated is not None and generated.content_version_id is not None
            else None
        )
        source = manifest_rows[sample_id]
        samples.append(
            {
                "sample_id": sample_id,
                "source_filename": source["source_filename"],
                "target_platforms": ";".join(source["target_platforms"]),
                "ai_request_id": str(request_id) if request_id is not None else "",
                "request_found": request is not None,
                "status": request.status if request is not None else "MISSING_REQUEST",
                "model_name": request.model_name if request is not None else "",
                "prompt_hash": request.prompt_hash if request is not None else "",
                "started_at": _iso(request.started_at) if request is not None else None,
                "completed_at": _iso(request.completed_at) if request is not None else None,
                "latency_ms": request.latency_ms if request is not None else None,
                "attempt_count": request.attempt_count if request is not None else None,
                "input_tokens": request.input_tokens if request is not None else None,
                "output_tokens": request.output_tokens if request is not None else None,
                "estimated_cost_usd": (
                    _decimal_float(request.estimated_cost)
                    if request is not None
                    else None
                ),
                "error_message": request.error_message if request is not None else None,
                "content_item_id": (
                    str(request.content_item_id)
                    if request is not None and request.content_item_id is not None
                    else ""
                ),
                "generated_content_id": str(generated.id) if generated is not None else "",
                "content_version_id": (
                    str(generated.content_version_id)
                    if generated is not None and generated.content_version_id is not None
                    else ""
                ),
                "quality_result_id": str(quality.id) if quality is not None else "",
                "quality_status": quality.status if quality is not None else "",
                "relevance_score": (
                    _decimal_float(quality.relevance_score) if quality is not None else None
                ),
                "keyword_coverage": (
                    _decimal_float(quality.keyword_coverage) if quality is not None else None
                ),
                "platform_compliance": (
                    _decimal_float(quality.platform_compliance) if quality is not None else None
                ),
                "overall_score": (
                    _decimal_float(quality.overall_score) if quality is not None else None
                ),
            }
        )

    total = len(samples)
    found = [row for row in samples if row["request_found"]]
    statuses = Counter(row["status"] for row in found)
    missing_count = total - len(found)
    terminal_rows = [
        row for row in found if row["status"] not in NON_TERMINAL_AI_STATUSES
    ]
    complete_terminal_dataset = missing_count == 0 and len(terminal_rows) == total

    success_rows = [row for row in terminal_rows if row["status"] == "SUCCESS"]
    failure_rows = [row for row in terminal_rows if row["status"] != "SUCCESS"]
    success_rate = (
        round(len(success_rows) / total, 6)
        if complete_terminal_dataset and total
        else None
    )

    latencies = [
        float(row["latency_ms"])
        for row in terminal_rows
        if row["latency_ms"] is not None
    ]
    latency_complete = complete_terminal_dataset and len(latencies) == total

    attempts = [
        float(row["attempt_count"])
        for row in terminal_rows
        if row["attempt_count"] is not None
    ]
    attempts_complete = complete_terminal_dataset and len(attempts) == total

    successful_with_tokens = [
        row
        for row in success_rows
        if row["input_tokens"] is not None and row["output_tokens"] is not None
    ]
    token_complete = bool(success_rows) and len(successful_with_tokens) == len(success_rows)
    successful_with_cost = [
        row for row in success_rows if row["estimated_cost_usd"] is not None
    ]
    cost_complete = bool(success_rows) and len(successful_with_cost) == len(success_rows)

    quality_rows = [row for row in success_rows if row["quality_result_id"]]
    quality_complete = bool(success_rows) and len(quality_rows) == len(success_rows)

    def quality_values(field: str) -> List[float]:
        return [
            float(row[field])
            for row in quality_rows
            if row[field] is not None
        ]

    summary = {
        "dataset_total": total,
        "request_found_count": len(found),
        "missing_request_count": missing_count,
        "terminal_request_count": len(terminal_rows),
        "status_counts": dict(sorted(statuses.items())),
        "measurement_status": (
            "MEASURED" if complete_terminal_dataset else "INCOMPLETE"
        ),
        "success_count": len(success_rows),
        "terminal_failure_count": len(failure_rows),
        "success_rate": success_rate,
        "latency": {
            "coverage_count": len(latencies),
            "complete": latency_complete,
            "mean_ms": _mean(latencies) if latency_complete else None,
            "median_ms": _median(latencies) if latency_complete else None,
            "min_ms": min(latencies) if latency_complete and latencies else None,
            "max_ms": max(latencies) if latency_complete and latencies else None,
        },
        "attempts": {
            "coverage_count": len(attempts),
            "complete": attempts_complete,
            "mean": _mean(attempts) if attempts_complete else None,
            "median": _median(attempts) if attempts_complete else None,
            "max": max(attempts) if attempts_complete and attempts else None,
        },
        "tokens": {
            "success_coverage_count": len(successful_with_tokens),
            "success_count": len(success_rows),
            "complete_for_success": token_complete,
            "input_total": (
                sum(int(row["input_tokens"]) for row in successful_with_tokens)
                if token_complete
                else None
            ),
            "output_total": (
                sum(int(row["output_tokens"]) for row in successful_with_tokens)
                if token_complete
                else None
            ),
        },
        "cost": {
            "success_coverage_count": len(successful_with_cost),
            "success_count": len(success_rows),
            "complete_for_success": cost_complete,
            "estimated_total_usd": (
                round(
                    sum(float(row["estimated_cost_usd"]) for row in successful_with_cost),
                    6,
                )
                if cost_complete
                else None
            ),
        },
        "quality": {
            "success_coverage_count": len(quality_rows),
            "success_count": len(success_rows),
            "complete_for_success": quality_complete,
            "mean_relevance_score": (
                _mean(quality_values("relevance_score")) if quality_complete else None
            ),
            "mean_keyword_coverage": (
                _mean(quality_values("keyword_coverage")) if quality_complete else None
            ),
            "mean_platform_compliance": (
                _mean(quality_values("platform_compliance")) if quality_complete else None
            ),
            "mean_overall_score": (
                _mean(quality_values("overall_score")) if quality_complete else None
            ),
            "median_overall_score": (
                _median(quality_values("overall_score")) if quality_complete else None
            ),
        },
    }

    return {
        "schema": AI_EXPORT_SCHEMA,
        "dataset": {
            "dataset_name": validated_manifest["dataset_name"],
            "dataset_version": validated_manifest["dataset_version"],
            "dataset_sha256": validated_manifest["dataset_sha256"],
            "approved_by": validated_manifest["approved_by"],
            "sample_count": total,
        },
        "summary": summary,
        "samples": samples,
        "claim_boundary": {
            "database_read_only": True,
            "dataset_coverage_required_for_success_rate": True,
            "missing_samples_are_not_dropped": True,
            "quality_selection": "first persisted quality result for generated version",
            "live_platform_publish_metric": False,
        },
    }
