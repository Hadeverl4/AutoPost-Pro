"""Posting pace for browser automation: space out uploads, cap uploads per account per day,
and flag repeated content.

Platforms judge spam mostly by how fast and how repetitively an account posts. This module
only slows and limits the app's own posting; it does not disguise the browser.
"""
import random
from collections import Counter, defaultdict
from datetime import datetime, timedelta

from core import publish_history

GAP_SECONDS = (120, 240)                 # Before a target on a different account.
SAME_ACCOUNT_GAP_SECONDS = (300, 600)    # Before the same account posts again.
DAILY_LIMITS = {"youtube": 6, "facebook": 6, "tiktok": 4, "instagram": 4, "x": 10, "threads": 10}
DEFAULT_DAILY_LIMIT = 5
UPLOAD_MINUTES = 4                       # Rough length of one browser upload, for the estimate.
SCHEDULE_MARGIN = timedelta(minutes=15)  # A schedule must stay this far after its upload.
COUNTED = publish_history.SUCCESS | publish_history.SUBMITTED | publish_history.FAILED
POSTED = publish_history.SUCCESS | publish_history.SUBMITTED


def _browser(target):
    return target.get("connection", "browser") != "api"


def gap_seconds(previous, following, rng=random):
    """Pause before `following`. Official API uploads are not paced."""
    if not previous or not following or not _browser(following):
        return 0
    low, high = SAME_ACCOUNT_GAP_SECONDS if previous.get("account_id") == following.get("account_id") else GAP_SECONDS
    return rng.uniform(low, high)


def daily_limit(platform):
    return DAILY_LIMITS.get(platform, DEFAULT_DAILY_LIMIT)


def _local(value):
    try:
        return datetime.fromisoformat(value).astimezone()
    except (TypeError, ValueError):
        return None


def used_today(owner, now=None, events=None):
    """Uploads per account started today (local date). Failed attempts count: they may have posted."""
    today = (now or datetime.now().astimezone()).astimezone().date()
    used = Counter()
    for event in publish_history.load(owner) if events is None else events:
        when = _local(event.get("time"))
        if event.get("type") == "target" and event.get("status") in COUNTED and when and when.date() == today:
            used[event.get("account_id")] += 1
    return used


def check(owner, plan, now=None):
    """Preview data: accounts over the daily cap, repeated content, and the schedule estimate."""
    now = (now or datetime.now().astimezone()).astimezone()
    events = publish_history.load(owner)
    used = used_today(owner, now, events)
    planned, accounts = Counter(), {}
    for target in plan:
        if _browser(target):
            planned[target["account_id"]] += 1
            accounts[target["account_id"]] = target
    limits = []
    for account_id, count in planned.items():
        target = accounts[account_id]
        limit = daily_limit(target["platform"])
        if used[account_id] + count > limit:
            limits.append({"account_id": account_id, "account_name": target.get("account_name", ""),
                           "platform": target["platform"], "used": used[account_id], "planned": count, "limit": limit})

    duplicates = []
    spread = defaultdict(list)
    for target in plan:
        spread[(target["filename"], target["platform"])].append(target.get("account_name", ""))
    for (filename, platform), names in spread.items():
        if len(names) > 1:
            duplicates.append({"kind": "same_batch", "filename": filename, "platform": platform, "accounts": names})
    posted = {}
    for event in events:
        if event.get("type") == "target" and event.get("status") in POSTED:
            posted[(event.get("filename"), event.get("account_id"))] = event.get("time")
    for target in plan:
        when = posted.get((target["filename"], target["account_id"]))
        if when:
            duplicates.append({"kind": "posted_before", "filename": target["filename"], "platform": target["platform"],
                               "account_name": target.get("account_name", ""), "time": when})

    late, eta, previous = [], now, None
    for target in plan:
        if previous is not None:
            eta += timedelta(minutes=UPLOAD_MINUTES)
            if _browser(target):
                same = previous.get("account_id") == target.get("account_id")
                eta += timedelta(seconds=(SAME_ACCOUNT_GAP_SECONDS if same else GAP_SECONDS)[1])
        scheduled = _local(target.get("scheduled_for"))
        if scheduled and scheduled < eta + SCHEDULE_MARGIN:
            late.append({"filename": target["filename"], "account_name": target.get("account_name", ""),
                         "scheduled_for": target.get("scheduled_for"), "eta": eta.isoformat(timespec="minutes")})
        previous = target
    estimate = (eta - now) + timedelta(minutes=UPLOAD_MINUTES) if plan else timedelta()
    return {
        "gap_minutes": [GAP_SECONDS[0] // 60, GAP_SECONDS[1] // 60],
        "same_account_gap_minutes": [SAME_ACCOUNT_GAP_SECONDS[0] // 60, SAME_ACCOUNT_GAP_SECONDS[1] // 60],
        "estimate_minutes": int(estimate.total_seconds() // 60),
        "limits": limits,
        "duplicates": duplicates,
        "late": late,
    }


def summary():
    """Rules shown in the Help panel."""
    return {"gap_minutes": [GAP_SECONDS[0] // 60, GAP_SECONDS[1] // 60],
            "same_account_gap_minutes": [SAME_ACCOUNT_GAP_SECONDS[0] // 60, SAME_ACCOUNT_GAP_SECONDS[1] // 60],
            "daily_limits": dict(DAILY_LIMITS)}


def require_within_limits(owner, plan, now=None):
    over = check(owner, plan, now)["limits"]
    if over:
        names = ", ".join(f"{item['account_name']} ({item['used']}+{item['planned']}/{item['limit']})" for item in over)
        raise ValueError(f"Vượt giới hạn bài mỗi ngày: {names}. Bỏ bớt nơi đăng hoặc để sang ngày mai.")
