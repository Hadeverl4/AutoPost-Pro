import argparse
import json
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional


PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from core.domain_states import PublishingMode
from core.publishing.browser_adapter import BrowserAutomationAdapter
from core.publishing.gateway import PublishJob


@dataclass
class ControlledCall:
    platform: str
    args: List[Any]
    kwargs: Dict[str, Any]


class ControlledRunner:
    """Side-effect-free runner used only for controlled adapter evidence.

    It records the call shape or raises a synthetic exception. It never imports
    Playwright, opens a browser, performs network I/O, logs in, or publishes.
    """

    def __init__(self, platform: str, error_message: Optional[str] = None):
        self.platform = platform
        self.error_message = error_message
        self.calls: List[ControlledCall] = []

    def __call__(self, *args, **kwargs) -> None:
        self.calls.append(
            ControlledCall(
                platform=self.platform,
                args=list(args),
                kwargs=dict(kwargs),
            )
        )
        if self.error_message:
            raise RuntimeError(self.error_message)


def _job(platform: str) -> PublishJob:
    return PublishJob(
        task_id="controlled-task-{}".format(platform),
        content_item_id="controlled-content",
        platform_account_id="controlled-account-{}".format(platform),
        platform=platform,
        publishing_mode=PublishingMode.BROWSER_AUTOMATION.value,
        payload={
            "video_path": "controlled/demo.mp4",
            "content": {
                "youtube": {
                    "title": "Controlled title",
                    "description": "Controlled YouTube description",
                },
                "tiktok": {"description": "Controlled TikTok description"},
                "facebook": {"description": "Controlled Facebook description"},
                "instagram": {"description": "Controlled Instagram description"},
                "x": {"description": "Controlled X description"},
                "threads": {"description": "Controlled Threads description"},
            },
            "scheduled_for": "2099-01-01T10:00:00+00:00",
            "target_options": {
                "browser_profile": "controlled_profile",
                "publish_facebook": True,
                "publish_instagram": True,
            },
        },
        session_ref="controlled_profile",
    )


def _outcome_dict(outcome) -> Dict[str, Any]:
    return {
        "kind": outcome.kind.value,
        "error_code": outcome.error_code,
        "message": outcome.message,
        "evidence": dict(outcome.evidence or {}),
        "verification_data": dict(outcome.verification_data or {}),
        "external_post_id": outcome.external_post_id,
        "external_url": outcome.external_url,
    }


def run_controlled_evidence() -> Dict[str, Any]:
    cases: List[Dict[str, Any]] = []

    for platform in ("youtube", "tiktok", "meta", "x", "threads"):
        runner = ControlledRunner(platform)
        adapter = BrowserAutomationAdapter(
            runners={platform: runner},
            runner_kind="controlled_stub",
            verification_level="controlled_stub_completion",
        )
        outcome = adapter.publish(_job(platform))
        cases.append(
            {
                "case": "mapping_success_{}".format(platform),
                "platform": platform,
                "outcome": _outcome_dict(outcome),
                "calls": [asdict(call) for call in runner.calls],
            }
        )

    error_cases = (
        ("captcha_intervention", "CAPTCHA checkpoint detected"),
        ("two_factor_intervention", "2FA verification code required"),
        ("auth_expired", "Login session expired"),
        ("transient_network", "Network timeout while loading target page"),
        ("selector_contract", "Selector contract invalid: element not found"),
        ("generic_browser_error", "Synthetic browser adapter failure"),
    )
    for case_name, error_message in error_cases:
        runner = ControlledRunner("youtube", error_message=error_message)
        adapter = BrowserAutomationAdapter(
            runners={"youtube": runner},
            runner_kind="controlled_stub",
            verification_level="controlled_stub_completion",
        )
        outcome = adapter.publish(_job("youtube"))
        cases.append(
            {
                "case": case_name,
                "platform": "youtube",
                "outcome": _outcome_dict(outcome),
                "calls": [asdict(call) for call in runner.calls],
            }
        )

    return {
        "schema": "autopost.week8.controlled_adapter_evidence.v1",
        "safety": {
            "controlled": True,
            "runner_kind": "controlled_stub",
            "browser_opened": False,
            "network_accessed": False,
            "login_performed": False,
            "real_post_performed": False,
            "captcha_or_2fa_bypassed": False,
        },
        "case_count": len(cases),
        "cases": cases,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Generate side-effect-free Week 8 BrowserAutomationAdapter evidence."
    )
    parser.add_argument(
        "--output",
        type=Path,
        help="Optional JSON path. Parent directory is created when needed.",
    )
    args = parser.parse_args()

    report = run_controlled_evidence()
    rendered = json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True)

    if args.output is not None:
        output_path = args.output
        if not output_path.is_absolute():
            output_path = PROJECT_ROOT / output_path
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(rendered + "\n", encoding="utf-8")
        print(str(output_path))
    else:
        print(rendered)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
