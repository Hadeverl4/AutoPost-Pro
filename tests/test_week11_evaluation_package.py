import csv
import json
import unittest

from tools.build_week11_evaluation_package import (
    OUTPUT_JSON,
    OUTPUT_METRICS,
    OUTPUT_TESTCASES,
    build_package,
)


class Week11EvaluationPackageTests(unittest.TestCase):
    def test_package_consolidates_controlled_evidence_without_live_overclaim(self):
        package = build_package()

        self.assertEqual(
            package["schema"],
            "autopost.week11.thesis_evaluation_package.v1",
        )
        self.assertEqual(
            package["source_artifacts"]["week8"]["sha256"],
            "27FFE4039B49418C54039FBE3B7FECF9C505A3E91F9776414934AAF644867667",
        )
        self.assertEqual(
            package["source_artifacts"]["week10"]["sha256"],
            "486C31D92507C3ACFC823409899AB9D478B20EDC6CEB1389E5A6F43D14B2F4DC",
        )

        summary = package["controlled_summary"]
        self.assertEqual(summary["test_case_count"], 14)
        self.assertEqual(summary["test_case_pass_count"], 14)
        self.assertEqual(summary["week8_outcome_counts"]["PUBLISHED"], 5)
        self.assertEqual(summary["week8_outcome_counts"]["USER_ACTION_REQUIRED"], 2)
        self.assertEqual(summary["week10_terminal_published_ratio"], 0.5)
        self.assertEqual(summary["week10_attempts_with_errors"], 3)
        self.assertEqual(summary["week10_attempts_total"], 4)

        boundary = package["claim_boundary"]
        self.assertTrue(boundary["controlled_only"])
        self.assertFalse(boundary["live_platform_verified"])
        self.assertFalse(boundary["manual_comparison_measured"])
        self.assertFalse(boundary["approved_ai_dataset_measured"])
        self.assertFalse(boundary["browser_opened_for_this_package"])
        self.assertFalse(boundary["network_accessed_for_this_package"])
        self.assertFalse(boundary["real_post_performed_for_this_package"])
        self.assertFalse(boundary["captcha_or_2fa_bypassed"])

    def test_required_unmeasured_metrics_remain_explicitly_unmeasured(self):
        package = build_package()
        metrics = {row["id"]: row for row in package["metric_table"]}

        for metric_id in ("M-AI-01", "M-AI-02", "M-AI-03", "M-AI-04", "M-TIME-01", "M-TIME-02"):
            self.assertEqual(metrics[metric_id]["measurement_status"], "NOT_MEASURED")
            self.assertEqual(metrics[metric_id]["value"], "")

        self.assertEqual(metrics["M-PUB-01"]["value"], "11")
        self.assertEqual(metrics["M-PUB-02"]["value"], "5")
        self.assertEqual(metrics["M-PUB-03"]["value"], "6")
        self.assertEqual(metrics["M-MON-01"]["value"], "0.5")
        self.assertIn("Not live-platform", metrics["M-MON-01"]["claim_boundary"])

    def test_committed_artifacts_match_regenerated_package(self):
        expected = build_package()
        committed = json.loads(OUTPUT_JSON.read_text(encoding="utf-8"))
        self.assertEqual(committed, expected)

        with OUTPUT_METRICS.open("r", encoding="utf-8-sig", newline="") as handle:
            metric_rows = list(csv.DictReader(handle))
        with OUTPUT_TESTCASES.open("r", encoding="utf-8-sig", newline="") as handle:
            testcase_rows = list(csv.DictReader(handle))
        self.assertEqual(metric_rows, expected["metric_table"])
        self.assertEqual(testcase_rows, expected["test_case_table"])

    def test_all_consolidated_test_cases_are_passed_controlled_cases(self):
        package = build_package()
        self.assertEqual(len(package["test_case_table"]), 14)
        self.assertTrue(
            all(row["result"] == "PASS" for row in package["test_case_table"])
        )
        self.assertTrue(
            all(
                row["scope"] in {"CONTROLLED_STUB", "CONTROLLED_IN_MEMORY_DB"}
                for row in package["test_case_table"]
            )
        )


if __name__ == "__main__":
    unittest.main()
