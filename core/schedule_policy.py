import calendar
from datetime import datetime, timedelta
from typing import Dict, Iterable, List, Optional


SCHEDULE_POLICY = {
    "youtube": {
        "kind": "until",
        "until": "2028-06-30T23:59:00",
        "label": "30/06/2028",
    },
    "tiktok": {
        "kind": "until",
        "until": "2026-07-11T00:00:00",
        "label": "11/07/2026 00:00",
    },
    "meta": {
        "kind": "days",
        "value": 28,
        "label": "28 days from now",
    },
    "x": {
        "kind": "months",
        "value": 18,
        "label": "18 months from now",
    },
    "threads": {
        "kind": "until",
        "until": "2026-08-25T23:59:00",
        "label": "25/08/2026",
    },
}


PLATFORM_LABELS = {
    "youtube": "YouTube",
    "tiktok": "TikTok",
    "meta": "Meta",
    "x": "X",
    "threads": "Threads",
}


def add_months(base: datetime, months: int) -> datetime:
    month_index = base.month - 1 + months
    year = base.year + month_index // 12
    month = month_index % 12 + 1
    day = min(base.day, calendar.monthrange(year, month)[1])
    return base.replace(year=year, month=month, day=day)


def parse_schedule_time(schedule_time: str) -> datetime:
    return datetime.strptime(schedule_time.replace("T", " "), "%Y-%m-%d %H:%M")


def get_platform_deadline(platform: str, now: Optional[datetime] = None) -> Optional[datetime]:
    policy = SCHEDULE_POLICY.get(platform)
    if not policy:
        return None

    now = now or datetime.now()
    kind = policy.get("kind")
    if kind == "until":
        return datetime.fromisoformat(policy["until"])
    if kind == "days":
        return now + timedelta(days=int(policy["value"]))
    if kind == "months":
        return add_months(now, int(policy["value"]))
    return None


def format_deadline(deadline: datetime, platform: str) -> str:
    policy = SCHEDULE_POLICY.get(platform, {})
    if policy.get("kind") == "days":
        return deadline.strftime("%d/%m/%Y %H:%M")
    return deadline.strftime("%d/%m/%Y %H:%M")


def build_violation_list(schedule_time: str, platforms: Iterable[str], now: Optional[datetime] = None) -> List[Dict[str, str]]:
    target_time = parse_schedule_time(schedule_time)
    now = now or datetime.now()
    violations: List[Dict[str, str]] = []

    for platform in platforms:
        deadline = get_platform_deadline(platform, now)
        if deadline and target_time > deadline:
            violations.append(
                {
                    "platform": platform,
                    "label": PLATFORM_LABELS.get(platform, platform.title()),
                    "deadline": format_deadline(deadline, platform),
                    "deadline_sort": deadline.isoformat(timespec="minutes"),
                    "target_time": target_time.strftime("%d/%m/%Y %H:%M"),
                }
            )

    violations.sort(key=lambda item: (item["deadline_sort"], item["label"]))
    return violations


def build_violation_message(schedule_time: str, platforms: Iterable[str], now: Optional[datetime] = None) -> str:
    violations = build_violation_list(schedule_time, platforms, now=now)
    if not violations:
        return ""

    lines = [
        f"Selected schedule time {violations[0]['target_time']} exceeds the allowed limit for:",
    ]
    for item in violations:
        lines.append(f"- {item['label']}: latest {item['deadline']}")
    return "\n".join(lines)


def describe_policy_for_ui(now: Optional[datetime] = None) -> Dict[str, Dict[str, str]]:
    now = now or datetime.now()
    payload: Dict[str, Dict[str, str]] = {}

    for platform, policy in SCHEDULE_POLICY.items():
        deadline = get_platform_deadline(platform, now)
        payload[platform] = {
            "label": PLATFORM_LABELS.get(platform, platform.title()),
            "kind": policy["kind"],
            "value": str(policy.get("value", "")),
            "until": policy.get("until", ""),
            "deadline": deadline.isoformat(timespec="minutes") if deadline else "",
            "display": format_deadline(deadline, platform) if deadline else "",
            "policy_label": policy.get("label", ""),
        }

    return payload
