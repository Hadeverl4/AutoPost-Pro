"""Durable per-owner history of desktop publish attempts, and the statistics built from it.

Each line of the JSONL file is one event: a job start ({"type": "job"}, with the planned
targets), a target that begins ({"type": "start"}), one finished target ({"type": "target"})
or the user's acknowledgement of an interrupted job ({"type": "ack"}). Only metadata is stored: file name, platform, account name,
mode, status, duration and a short error. No content text, tokens or profile paths.

A job whose process ended before all its targets finished (app closed, crash) keeps
fewer target lines than its job line announced; statistics report those as interrupted.
They are never re-run automatically, because the platform may already have the post.
"""
import hashlib
import json
import os
import threading
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

MAX_EVENTS = 5000
_lock = threading.RLock()

SUCCESS = {"published", "scheduled"}        # Confirmed by an official API.
SUBMITTED = {"submitted_unverified"}         # Browser automation sent it; check on the platform.
FAILED = {"failed"}
SKIPPED = {"not_run", "stopped"}
FINAL = SUCCESS | SUBMITTED | FAILED | SKIPPED
PLATFORMS = ("youtube", "tiktok", "facebook", "instagram", "x", "threads")


def _path(owner):
    from core.runtime_paths import data_path
    return Path(data_path("publish_history")) / (hashlib.sha256(str(owner).encode()).hexdigest() + ".jsonl")


def _now():
    return datetime.now(timezone.utc)


def _sync(stream):
    """Push the write to the disk itself: a power cut must not lose the "start" line of the post in flight."""
    stream.flush()
    try:
        os.fsync(stream.fileno())
    except OSError:
        pass  # Some file systems refuse fsync; the event is still written.


def _append(owner, event):
    path = _path(owner)
    line = (json.dumps(event, ensure_ascii=False) + "\n").encode("utf-8")
    with _lock:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("ab+") as stream:
            # A crash can leave the last line without its newline. Start a new line,
            # otherwise this event is glued to the torn one and both are skipped on load.
            if stream.seek(0, os.SEEK_END) > 0:
                stream.seek(-1, os.SEEK_END)
                if stream.read(1) != b"\n":
                    line = b"\n" + line
                stream.seek(0, os.SEEK_END)
            stream.write(line)
            _sync(stream)
        if path.stat().st_size > 2_000_000:
            _trim(path)


def _trim(path):
    lines = path.read_text(encoding="utf-8").splitlines()[-MAX_EVENTS:]
    staging = path.with_name(path.name + ".tmp")
    with staging.open("w", encoding="utf-8", newline="\n") as stream:
        stream.write("\n".join(lines) + "\n")
        _sync(stream)
    os.replace(staging, path)


def load(owner):
    try:
        lines = _path(owner).read_text(encoding="utf-8").splitlines()
    except FileNotFoundError:
        return []
    events = []
    for line in lines[-MAX_EVENTS:]:
        try:
            value = json.loads(line)
        except ValueError:
            continue  # A torn last line after a crash is skipped, not fatal.
        if isinstance(value, dict) and value.get("type") in {"job", "target", "start", "ack"}:
            events.append(value)
    return events


def _target_ref(record):
    return {"filename": str(record.get("filename") or "")[:240], "account_id": str(record.get("account_id") or "")[:80],
            "account_name": str(record.get("account_name") or "")[:120], "platform": str(record.get("platform") or "")[:20]}


def record_job(owner, job_id, count, targets=None):
    event = {"type": "job", "job_id": str(job_id), "time": _now().isoformat(timespec="seconds"), "count": int(count)}
    if targets:
        event["targets"] = [_target_ref(target) for target in list(targets)[:500]]
    _append(owner, event)


def record_start(owner, job_id, record):
    """Written just before a target runs: after a crash it marks the post that may be half done."""
    _append(owner, {"type": "start", "job_id": str(job_id), "time": _now().isoformat(timespec="seconds"),
                    **_target_ref(record)})


def record_ack(owner, job_id):
    _append(owner, {"type": "ack", "job_id": str(job_id)[:80], "time": _now().isoformat(timespec="seconds")})


def recovery(owner, active_job_ids=()):
    """The latest interrupted job the user has not dismissed, with what was in flight and what never ran."""
    events = load(owner)
    active = {str(value) for value in active_job_ids}
    acked = {event.get("job_id") for event in events if event["type"] == "ack"}
    jobs = [event for event in events if event["type"] == "job" and event.get("targets")]
    for job in reversed(jobs):
        job_id = job.get("job_id")
        if job_id in active or job_id in acked:
            continue
        key = lambda event: (event.get("filename"), event.get("account_id"))
        started = {key(event): event for event in events if event["type"] == "start" and event.get("job_id") == job_id}
        finished = {key(event) for event in events if event["type"] == "target" and event.get("job_id") == job_id}
        if len(finished) >= int(job.get("count") or 0):
            continue
        in_flight = [_target_ref(event) for item, event in started.items() if item not in finished]
        not_started = [target for target in job["targets"] if key(target) not in started and key(target) not in finished]
        if not in_flight and not not_started:
            continue
        return {"job_id": job_id, "time": job.get("time"), "in_flight": in_flight, "not_started": not_started}
    return None


def record_target(owner, job_id, record, connection, duration_seconds=None):
    status = str(record.get("status") or "")
    if status not in FINAL:
        return
    event = {
        "type": "target", "job_id": str(job_id), "time": _now().isoformat(timespec="seconds"),
        "filename": str(record.get("filename") or "")[:240],
        "account_id": str(record.get("account_id") or "")[:80],
        "account_name": str(record.get("account_name") or "")[:120],
        "platform": str(record.get("platform") or "")[:20],
        "connection": "api" if connection == "api" else "browser",
        "status": status,
    }
    if duration_seconds is not None:
        event["duration_seconds"] = round(max(0.0, float(duration_seconds)), 1)
    if record.get("error"):
        event["error"] = str(record["error"])[:200]
    if record.get("url"):
        event["url"] = str(record["url"])[:300]
    _append(owner, event)


def _bucket():
    return {"total": 0, "success": 0, "submitted": 0, "failed": 0, "skipped": 0, "interrupted": 0}


def _count(bucket, status):
    bucket["total"] += 1
    if status in SUCCESS:
        bucket["success"] += 1
    elif status in SUBMITTED:
        bucket["submitted"] += 1
    elif status in FAILED:
        bucket["failed"] += 1
    elif status == "interrupted":
        bucket["interrupted"] += 1
    else:
        bucket["skipped"] += 1


def _rate(bucket):
    attempted = bucket["success"] + bucket["submitted"] + bucket["failed"] + bucket["interrupted"]
    return round(100.0 * (bucket["success"] + bucket["submitted"]) / attempted, 1) if attempted else None


def stats(owner, active_job_ids=(), now=None, days=7):
    """Aggregates for the activity page. active_job_ids are jobs still running in this process."""
    now = now or _now()
    events = load(owner)
    active = {str(value) for value in active_job_ids}
    announced, finished = {}, Counter()
    targets = []
    for event in events:
        if event["type"] == "job":
            announced[event.get("job_id")] = (int(event.get("count") or 0), event.get("time"))
        elif event["type"] == "target":  # "start" and "ack" events are not results.
            finished[event.get("job_id")] += 1
            targets.append(event)

    totals, by_platform, by_mode = _bucket(), defaultdict(_bucket), defaultdict(_bucket)
    durations = defaultdict(list)
    for event in targets:
        status = event.get("status")
        _count(totals, status)
        _count(by_platform[event.get("platform") or "other"], status)
        _count(by_mode[event.get("connection") or "browser"], status)
        if event.get("duration_seconds") is not None and status not in SKIPPED:
            durations[event.get("connection") or "browser"].append(float(event["duration_seconds"]))

    interrupted_jobs = []
    for job_id, (count, started) in announced.items():
        missing = count - finished[job_id]
        if missing > 0 and job_id not in active:
            for _ in range(missing):
                _count(totals, "interrupted")
            interrupted_jobs.append({"job_id": job_id, "time": started, "missing": missing})

    start_day = (now.astimezone() - timedelta(days=days - 1)).date()
    daily = {(start_day + timedelta(days=offset)).isoformat(): _bucket() for offset in range(days)}
    for event in targets:
        try:
            day = datetime.fromisoformat(event["time"]).astimezone().date().isoformat()
        except (KeyError, ValueError, TypeError):
            continue
        if day in daily:
            _count(daily[day], event.get("status"))

    failures = [{key: event.get(key, "") for key in ("time", "filename", "platform", "account_name", "connection", "error")}
                for event in reversed(targets) if event.get("status") in FAILED][:5]
    platforms = {name: {**bucket, "success_rate": _rate(bucket)}
                 for name, bucket in sorted(by_platform.items(), key=lambda item: (
                     PLATFORMS.index(item[0]) if item[0] in PLATFORMS else len(PLATFORMS), item[0]))}
    modes = {name: {**by_mode[name], "success_rate": _rate(by_mode[name]),
                    "average_seconds": round(sum(durations[name]) / len(durations[name]), 1) if durations[name] else None}
             for name in ("api", "browser") if by_mode[name]["total"]}
    return {
        "totals": {**totals, "success_rate": _rate(totals), "jobs": len(announced)},
        "platforms": platforms,
        "modes": modes,
        "daily": [{"date": day, **bucket} for day, bucket in daily.items()],
        "recent_failures": failures,
        "interrupted_jobs": sorted(interrupted_jobs, key=lambda item: item.get("time") or "", reverse=True)[:5],
        "last_event_at": events[-1]["time"] if events else None,
    }
