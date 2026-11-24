"""Content approval before publishing, driven by the TF-IDF quality algorithm.

Workflow per video: draft -> review (quality score computed on the server) -> approved.
Approval is bound to a digest of the exact content; any later edit makes the video
"changed" and it must be approved again. A score in the poor band (below 50) needs an
explicit second confirmation. Starting a publish job requires every video to be approved.
"""
import hashlib
import json
import os
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path

from core.content_quality.algorithm import SCORE_BANDS, evaluate_quality

LOW_SCORE = float(SCORE_BANDS["poor_below"])
GOOD_SCORE = float(SCORE_BANDS["good_from"])
_lock = threading.RLock()


def _path(owner):
    from core.runtime_paths import data_path
    return Path(data_path("content_reviews")) / (hashlib.sha256(str(owner).encode()).hexdigest() + ".json")


def _load(owner):
    try:
        value = json.loads(_path(owner).read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}
    except ValueError:
        return {}  # A damaged store only means videos must be approved again.
    return value if isinstance(value, dict) else {}


def _save(owner, data):
    path = _path(owner)
    path.parent.mkdir(parents=True, exist_ok=True)
    staging = path.with_name(f"{path.stem}.{uuid.uuid4().hex}.tmp")
    staging.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    os.replace(staging, path)


def _filename(video):
    name = video.get("filename") if isinstance(video, dict) else None
    if not isinstance(name, str) or not name or len(name) > 240 or Path(name).name != name:
        raise ValueError("Tên video không hợp lệ.")
    return name


def _content(video):
    from core.models import SocialContent
    return SocialContent.model_validate(video.get("content") or {}).model_dump()


def content_digest(content):
    return hashlib.sha256(json.dumps(content, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()


def quality(script, content, platforms=(), keywords=None):
    """Score with the TF-IDF algorithm; None when there is no script to compare against."""
    script = (script or "").strip() if isinstance(script, str) else ""
    if not script:
        return None
    body = {name: value for name, value in content.items()
            if (not platforms or name in platforms) and isinstance(value, dict)
            and any(str(text).strip() for text in value.values())}
    if not body:
        return None
    clean_keywords = [str(word)[:80] for word in (keywords or []) if str(word).strip()][:30] or None
    from core.content_quality.corpus import library_corpus
    result = evaluate_quality(script, body, clean_keywords, corpus=library_corpus())
    # Band and the low-score gate use the same rounded value the UI shows (49.96 shows 50, not "Thấp").
    score = round(float(result.overall_score), 1)
    return {
        "overall": score,
        "relevance": round(float(result.relevance_score), 1),
        "keywords": None if result.keyword_coverage is None else round(float(result.keyword_coverage), 1),
        "platform": round(float(result.platform_compliance), 1),
        "band": "poor" if score < LOW_SCORE else "good" if score >= GOOD_SCORE else "fair",
        "warnings": list(result.details.get("warnings") or []),
        # Output that mostly repeats the script: the score is kept, approval asks to confirm.
        "copied": bool(result.details.get("copied_platforms")),
    }


def _with_platforms(owner, videos):
    """Resolve target platforms from saved accounts (payload targets carry only account ids)."""
    from core import workspace_accounts as store
    resolved = []
    for video in videos:
        platforms = set()
        for target in video.get("targets") or []:
            if not isinstance(target, dict):
                continue
            if target.get("platform"):
                platforms.add(str(target["platform"]))
            elif target.get("account_id"):
                try:
                    platforms.add(store.account(owner, target["account_id"])["platform"])
                except (ValueError, KeyError):
                    continue
        resolved.append((video, platforms))
    return resolved


def _check(videos):
    if not isinstance(videos, list) or not 1 <= len(videos) <= 500:
        raise ValueError("Chọn từ 1 đến 500 video.")
    for video in videos:
        if not isinstance(video, dict):
            raise ValueError("Video không hợp lệ.")


def review(owner, videos):
    """Per-video approval state and quality score. Read-only."""
    _check(videos)
    with _lock:
        stored = _load(owner)
    result, seen = [], set()
    for video, platforms in _with_platforms(owner, videos):
        name = _filename(video)
        if name in seen:
            continue
        seen.add(name)
        content = _content(video)
        digest = content_digest(content)
        entry = stored.get(name) if isinstance(stored.get(name), dict) else None
        state = "pending"
        if entry:
            state = "approved" if entry.get("digest") == digest else "changed"
        result.append({
            "filename": name,
            "state": state,
            "approved_at": entry.get("approved_at") if entry and state == "approved" else None,
            "low_score_confirmed": bool(entry and state == "approved" and entry.get("low_score_confirmed")),
            "quality": quality(video.get("script"), content, platforms, video.get("keywords")),
        })
    return result


def approve(owner, videos, confirm_low=()):
    """Approve the given videos. The score is recomputed here; the client's value is not trusted."""
    _check(videos)
    confirmed = {str(name) for name in (confirm_low or [])}
    approvals = {}
    for video, platforms in _with_platforms(owner, videos):
        name = _filename(video)
        content = _content(video)
        score = quality(video.get("script"), content, platforms, video.get("keywords"))
        low = bool(score and (score["overall"] < LOW_SCORE or score.get("copied")))
        if low and name not in confirmed:
            reason = ("nội dung gần như chép nguyên kịch bản" if score.get("copied")
                      else f"điểm chất lượng {score['overall']:.0f}/100 thấp")
            raise ValueError(f"{name}: {reason}. Sửa nội dung hoặc xác nhận vẫn duyệt video này.")
        approvals[name] = {
            "digest": content_digest(content),
            "approved_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "score": score["overall"] if score else None,
            "low_score_confirmed": low,
        }
    with _lock:
        stored = _load(owner)
        stored.update(approvals)
        _save(owner, stored)
    return review(owner, videos)


def revoke(owner, filename):
    name = _filename({"filename": filename})
    with _lock:
        stored = _load(owner)
        if stored.pop(name, None) is not None:
            _save(owner, stored)


def require_approved(owner, videos):
    """Raise unless every video's current content matches its approval."""
    _check(videos)
    with _lock:
        stored = _load(owner)
    pending = []
    for video in videos:
        name = _filename(video)
        entry = stored.get(name)
        if not isinstance(entry, dict) or entry.get("digest") != content_digest(_content(video)):
            pending.append(name)
    if pending:
        shown = ", ".join(sorted(set(pending))[:3]) + ("…" if len(set(pending)) > 3 else "")
        raise ValueError(f"Còn {len(set(pending))} video chưa duyệt nội dung hoặc đã sửa sau khi duyệt: {shown}. "
                         "Bấm Xem trước rồi Duyệt nội dung.")
