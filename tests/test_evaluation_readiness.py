import csv
import json
import tempfile
import unittest
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from core.db.base import Base
from core.db.models import (
    AIRequest,
    ContentItem,
    ContentQualityResult,
    ContentVersion,
    GeneratedContent,
    Product,
)
from core.evaluation.metrics import (
    AI_DATASET_SCHEMA,
    build_ai_evaluation_export,
    dataset_payload,
    dataset_sha256,
    validate_frozen_manifest,
)
from core.evaluation.timing import summarize_manual_vs_system
from tools.freeze_ai_evaluation_dataset import freeze_dataset


class EvaluationReadinessTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite+pysqlite:///:memory:", future=True)
        Base.metadata.create_all(self.engine)
        self.SessionLocal = sessionmaker(
            bind=self.engine,
            autoflush=False,
            expire_on_commit=False,
            future=True,
        )
        self.db = self.SessionLocal()

    def tearDown(self):
        self.db.close()
        self.engine.dispose()

    def _manifest(self):
        payload = dataset_payload(
            [
                {
                    "sample_id": "S01",
                    "source_filename": "one.mp4",
                    "source_text": "source one",
                    "target_keywords": "alpha;beta",
                    "target_platforms": "youtube;tiktok",
                    "notes": "",
                },
                {
                    "sample_id": "S02",
                    "source_filename": "two.mp4",
                    "source_text": "source two",
                    "target_keywords": "",
                    "target_platforms": "youtube",
                    "notes": "",
                },
            ],
            dataset_name="Controlled evaluation",
            dataset_version="1",
        )
        return {
            **payload,
            "dataset_sha256": dataset_sha256(payload),
            "approved_by": "unit-test",
            "frozen_at": "2026-10-04T00:00:00+00:00",
        }

    def _seed_ai_rows(self):
        product = Product(name="Evaluation product", source_data={})
        content_success = ContentItem(
            product=product,
            title="Success",
            source_text="source one",
            status="NEEDS_REVIEW",
        )
        content_failed = ContentItem(
            product=product,
            title="Failed",
            source_text="source two",
            status="DRAFT",
        )
        self.db.add_all([content_success, content_failed])
        self.db.flush()

        success = AIRequest(
            content_item_id=content_success.id,
            model_name="controlled-model",
            prompt_hash="a" * 64,
            status="SUCCESS",
            latency_ms=100,
            attempt_count=1,
            input_tokens=100,
            output_tokens=50,
            estimated_cost=Decimal("0.001000"),
        )
        failed = AIRequest(
            content_item_id=content_failed.id,
            model_name="controlled-model",
            prompt_hash="b" * 64,
            status="FAILED",
            latency_ms=300,
            attempt_count=2,
            error_message="controlled failure",
        )
        self.db.add_all([success, failed])
        self.db.flush()

        version = ContentVersion(
            content_item_id=content_success.id,
            version_number=1,
            body={"youtube": {"title": "ok", "description": "ok"}},
            model_name="controlled-model",
            is_current=True,
        )
        self.db.add(version)
        self.db.flush()
        generated = GeneratedContent(
            ai_request_id=success.id,
            content_item_id=content_success.id,
            content_version_id=version.id,
            schema_name="SocialContent",
            payload={"youtube": {"title": "ok", "description": "ok"}},
            validation_status="VALIDATED",
        )
        quality = ContentQualityResult(
            content_item_id=content_success.id,
            content_version_id=version.id,
            evaluation_key="c" * 64,
            algorithm_name="TFIDF_COSINE_CONTENT_RELEVANCE",
            algorithm_version="1.0",
            relevance_score=Decimal("80.00"),
            keyword_coverage=Decimal("90.00"),
            platform_compliance=Decimal("100.00"),
            overall_score=Decimal("85.00"),
            status="PASS",
            keywords=["alpha"],
            details={},
            created_at=datetime(2026, 10, 4, 3, 0, tzinfo=timezone.utc),
        )
        later_quality = ContentQualityResult(
            content_item_id=content_success.id,
            content_version_id=version.id,
            evaluation_key="d" * 64,
            algorithm_name="TFIDF_COSINE_CONTENT_RELEVANCE",
            algorithm_version="1.0",
            relevance_score=Decimal("99.00"),
            keyword_coverage=Decimal("99.00"),
            platform_compliance=Decimal("99.00"),
            overall_score=Decimal("99.00"),
            status="PASS",
            keywords=["alpha"],
            details={"manual_recheck": True},
            created_at=datetime(2026, 10, 4, 3, 1, tzinfo=timezone.utc),
        )
        self.db.add_all([generated, quality, later_quality])
        self.db.commit()
        return success, failed

    def test_dataset_hash_detects_tampering(self):
        manifest = self._manifest()
        validated = validate_frozen_manifest(manifest)
        self.assertEqual(validated["schema"], AI_DATASET_SCHEMA)
        self.assertEqual(len(validated["rows"]), 2)

        tampered = json.loads(json.dumps(manifest))
        tampered["rows"][0]["source_text"] = "changed after freeze"
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            validate_frozen_manifest(tampered)

    def test_freeze_tool_creates_hash_locked_manifest(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            source = root / "dataset.csv"
            output = root / "frozen.json"
            with source.open("w", encoding="utf-8-sig", newline="") as handle:
                writer = csv.DictWriter(
                    handle,
                    fieldnames=[
                        "sample_id",
                        "source_filename",
                        "source_text",
                        "target_keywords",
                        "target_platforms",
                        "notes",
                    ],
                )
                writer.writeheader()
                writer.writerow(
                    {
                        "sample_id": "S01",
                        "source_filename": "one.mp4",
                        "source_text": "source one",
                        "target_keywords": "alpha;beta",
                        "target_platforms": "youtube;tiktok",
                        "notes": "",
                    }
                )

            freeze_dataset(
                source,
                dataset_name="Evaluation",
                dataset_version="v1",
                approved_by="teacher-approved-test",
                output_path=output,
                frozen_at="2026-10-04T00:00:00+00:00",
            )
            manifest = json.loads(output.read_text(encoding="utf-8"))
            self.assertEqual(manifest["measurement_state"], "FROZEN_NOT_MEASURED")
            self.assertEqual(manifest["approved_by"], "teacher-approved-test")
            self.assertEqual(
                validate_frozen_manifest(manifest)["dataset_sha256"],
                manifest["dataset_sha256"],
            )

    def test_ai_export_requires_full_frozen_coverage_before_success_rate(self):
        success, failed = self._seed_ai_rows()
        manifest = self._manifest()

        complete = build_ai_evaluation_export(
            self.db,
            manifest,
            [
                {"sample_id": "S01", "ai_request_id": str(success.id)},
                {"sample_id": "S02", "ai_request_id": str(failed.id)},
            ],
        )
        summary = complete["summary"]
        self.assertEqual(summary["measurement_status"], "MEASURED")
        self.assertEqual(summary["success_count"], 1)
        self.assertEqual(summary["terminal_failure_count"], 1)
        self.assertEqual(summary["success_rate"], 0.5)
        self.assertEqual(summary["latency"]["mean_ms"], 200.0)
        self.assertEqual(summary["latency"]["median_ms"], 200.0)
        self.assertEqual(summary["attempts"]["mean"], 1.5)
        self.assertEqual(summary["tokens"]["input_total"], 100)
        self.assertEqual(summary["tokens"]["output_total"], 50)
        self.assertEqual(summary["cost"]["estimated_total_usd"], 0.001)
        self.assertTrue(summary["quality"]["complete_for_success"])
        self.assertEqual(summary["quality"]["mean_overall_score"], 85.0)
        self.assertIn(
            "first persisted quality result",
            complete["claim_boundary"]["quality_selection"],
        )

        incomplete = build_ai_evaluation_export(
            self.db,
            manifest,
            [
                {"sample_id": "S01", "ai_request_id": str(success.id)},
                {"sample_id": "S02", "ai_request_id": ""},
            ],
        )
        self.assertEqual(incomplete["summary"]["measurement_status"], "INCOMPLETE")
        self.assertEqual(incomplete["summary"]["missing_request_count"], 1)
        self.assertIsNone(incomplete["summary"]["success_rate"])

    def test_run_map_cannot_drop_frozen_sample(self):
        success, _ = self._seed_ai_rows()
        with self.assertRaisesRegex(ValueError, "must include every frozen sample_id"):
            build_ai_evaluation_export(
                self.db,
                self._manifest(),
                [{"sample_id": "S01", "ai_request_id": str(success.id)}],
            )

    def test_manual_vs_system_summary_uses_same_completed_rows(self):
        rows = [
                {
                    "sample_id": "S01",
                    "source_filename": "one.mp4",
                    "target_platforms": "youtube",
                    "manual_start_iso": "2026-10-04T09:00:00+07:00",
                    "manual_end_iso": "2026-10-04T09:10:00+07:00",
                    "system_workflow_start_iso": "2026-10-04T10:00:00+07:00",
                    "system_workflow_end_iso": "2026-10-04T10:05:00+07:00",
                    "review_start_iso": "2026-10-04T10:03:00+07:00",
                    "review_end_iso": "2026-10-04T10:05:00+07:00",
                    "final_status": "ACCEPTED",
                    "retry_count": "0",
                    "error_notes": "",
                },
                {
                    "sample_id": "S02",
                    "source_filename": "two.mp4",
                    "target_platforms": "youtube",
                    "manual_start_iso": "2026-10-04T11:00:00+07:00",
                    "manual_end_iso": "2026-10-04T11:15:00+07:00",
                    "system_workflow_start_iso": "2026-10-04T12:00:00+07:00",
                    "system_workflow_end_iso": "2026-10-04T12:07:30+07:00",
                    "review_start_iso": "2026-10-04T12:04:30+07:00",
                    "review_end_iso": "2026-10-04T12:07:30+07:00",
                    "final_status": "ACCEPTED",
                    "retry_count": "1",
                    "error_notes": "",
                },
            ]
        report = summarize_manual_vs_system(
            rows,
            expected_sample_ids=["S01", "S02"],
        )
        summary = report["summary"]
        self.assertEqual(report["sample_count"], 2)
        self.assertEqual(summary["median_manual_seconds"], 750.0)
        self.assertEqual(summary["median_system_workflow_seconds"], 375.0)
        self.assertEqual(summary["median_review_seconds"], 150.0)
        self.assertEqual(summary["median_time_saved_seconds"], 375.0)
        self.assertEqual(summary["median_based_time_reduction_percent"], 50.0)

        with self.assertRaisesRegex(ValueError, "must match the frozen dataset"):
            summarize_manual_vs_system(
                rows[:1],
                expected_sample_ids=["S01", "S02"],
            )

    def test_manual_timing_requires_timezone_and_review_inside_workflow(self):
        with self.assertRaisesRegex(ValueError, "timezone offset"):
            summarize_manual_vs_system(
                [
                    {
                        "sample_id": "S01",
                        "manual_start_iso": "2026-10-04T09:00:00",
                        "manual_end_iso": "2026-10-04T09:10:00+07:00",
                        "system_workflow_start_iso": "2026-10-04T10:00:00+07:00",
                        "system_workflow_end_iso": "2026-10-04T10:05:00+07:00",
                        "review_start_iso": "2026-10-04T10:03:00+07:00",
                        "review_end_iso": "2026-10-04T10:05:00+07:00",
                        "final_status": "ACCEPTED",
                    }
                ]
            )


if __name__ == "__main__":
    unittest.main()
