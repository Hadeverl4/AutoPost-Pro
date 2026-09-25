import unittest

from tools.controlled_adapter_evidence import run_controlled_evidence


class ControlledAdapterEvidenceToolTests(unittest.TestCase):
    def test_report_is_side_effect_free_and_covers_required_week8_cases(self):
        report = run_controlled_evidence()

        self.assertEqual(
            report["schema"],
            "autopost.week8.controlled_adapter_evidence.v1",
        )
        self.assertTrue(report["safety"]["controlled"])
        self.assertFalse(report["safety"]["browser_opened"])
        self.assertFalse(report["safety"]["network_accessed"])
        self.assertFalse(report["safety"]["login_performed"])
        self.assertFalse(report["safety"]["real_post_performed"])
        self.assertFalse(report["safety"]["captcha_or_2fa_bypassed"])

        cases = {item["case"]: item for item in report["cases"]}
        self.assertEqual(report["case_count"], len(cases))

        for platform in ("youtube", "tiktok", "meta", "x", "threads"):
            case = cases["mapping_success_{}".format(platform)]
            self.assertEqual(case["outcome"]["kind"], "PUBLISHED")
            self.assertEqual(
                case["outcome"]["verification_data"]["verification_level"],
                "controlled_stub_completion",
            )
            self.assertEqual(
                case["outcome"]["verification_data"]["runner_kind"],
                "controlled_stub",
            )
            self.assertEqual(len(case["calls"]), 1)

        self.assertEqual(
            cases["captcha_intervention"]["outcome"]["kind"],
            "USER_ACTION_REQUIRED",
        )
        self.assertEqual(
            cases["two_factor_intervention"]["outcome"]["kind"],
            "USER_ACTION_REQUIRED",
        )
        self.assertEqual(
            cases["auth_expired"]["outcome"]["kind"],
            "AUTH_REQUIRED",
        )
        self.assertEqual(
            cases["transient_network"]["outcome"]["kind"],
            "RETRY",
        )
        self.assertEqual(
            cases["selector_contract"]["outcome"]["error_code"],
            "BROWSER_SELECTOR_ERROR",
        )
        self.assertEqual(
            cases["selector_contract"]["outcome"]["evidence"]["failure_category"],
            "SELECTOR_OR_UI_CONTRACT",
        )
        self.assertEqual(
            cases["generic_browser_error"]["outcome"]["error_code"],
            "BROWSER_AUTOMATION_ERROR",
        )


if __name__ == "__main__":
    unittest.main()
