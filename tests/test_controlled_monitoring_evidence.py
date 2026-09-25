import json
import tempfile
import unittest
from pathlib import Path

from tools.controlled_monitoring_evidence import (
    DEFAULT_OUTPUT,
    build_controlled_monitoring_evidence,
    write_controlled_monitoring_evidence,
)


class ControlledMonitoringEvidenceTests(unittest.TestCase):
    def test_report_is_deterministic_side_effect_free_and_matches_committed_artifact(self):
        first = build_controlled_monitoring_evidence()
        second = build_controlled_monitoring_evidence()
        self.assertEqual(first, second)
        self.assertEqual(
            first["schema"],
            "autopost.week10.controlled_monitoring_evidence.v1",
        )
        self.assertTrue(all(value is False for value in first["safety"].values()))
        self.assertEqual(
            first["filter_checks"],
            {
                "youtube_selector_contract_tasks": 1,
                "tiktok_transient_tasks": 1,
                "september_youtube_schedules": 1,
            },
        )
        self.assertEqual(first["snapshot"]["tasks"]["terminal_published_ratio"], 0.5)
        self.assertEqual(first["snapshot"]["attention_total"], 5)
        self.assertEqual(
            first["snapshot"]["attempts"]["failure_category_counts"],
            {
                "SELECTOR_OR_UI_CONTRACT": 1,
                "TRANSIENT": 1,
                "USER_INTERVENTION": 1,
            },
        )

        committed = json.loads(DEFAULT_OUTPUT.read_text(encoding="utf-8"))
        self.assertEqual(committed, first)

    def test_writer_supports_explicit_output_without_live_dependencies(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "monitoring-evidence.json"
            written = write_controlled_monitoring_evidence(output)
            self.assertEqual(written, output)
            self.assertTrue(output.exists())
            payload = json.loads(output.read_text(encoding="utf-8"))
            self.assertFalse(payload["safety"]["browser_opened"])
            self.assertFalse(payload["safety"]["network_accessed"])
            self.assertFalse(payload["safety"]["login_performed"])
            self.assertFalse(payload["safety"]["real_post_performed"])
            self.assertFalse(payload["safety"]["captcha_or_2fa_bypassed"])
            self.assertFalse(payload["safety"]["worker_executed"])


if __name__ == "__main__":
    unittest.main()
