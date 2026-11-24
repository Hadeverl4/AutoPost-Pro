"""Signed, file-bound language results allow CPU detection ahead of GPU work."""
import base64
import hashlib
import hmac
import json
import secrets
import time

from core.stt_language import LanguageDetectionError, detect_video_language

_SECRET = secrets.token_bytes(32)
_MAX_AGE_SECONDS = 86400


def _fingerprint(filename):
    from core.local_stt import resolve_video
    video = resolve_video(filename)
    stat = video.stat()
    return video, [str(video), stat.st_size, stat.st_mtime_ns]


def prepare_video(filename):
    video, fingerprint = _fingerprint(filename)
    details = detect_video_language(video)
    if _fingerprint(filename)[1] != fingerprint:
        raise LanguageDetectionError("Video đã thay đổi trong lúc dò ngôn ngữ. Hãy chạy STT lại.")
    payload = json.dumps({"file": fingerprint, "detected": details, "created": time.time()},
                         ensure_ascii=True, separators=(",", ":")).encode("utf-8")
    signature = hmac.new(_SECRET, payload, hashlib.sha256).hexdigest()
    token = base64.urlsafe_b64encode(payload).decode("ascii") + "." + signature
    return {"preparation": token, **details}


def verify_preparation(filename, token):
    try:
        if not isinstance(token, str) or len(token) > 12000:
            raise ValueError("Invalid token")
        encoded, signature = token.rsplit(".", 1)
        payload = base64.b64decode(encoded, altchars=b"-_", validate=True)
        expected = hmac.new(_SECRET, payload, hashlib.sha256).hexdigest()
        if not hmac.compare_digest(signature, expected):
            raise ValueError("Invalid signature")
        prepared = json.loads(payload)
        age = time.time() - prepared["created"]
        if not 0 <= age <= _MAX_AGE_SECONDS or prepared["file"] != _fingerprint(filename)[1]:
            raise ValueError("Stale result")
        return dict(prepared["detected"])
    except (ValueError, TypeError, KeyError, OSError) as exc:
        raise LanguageDetectionError("Kết quả dò ngôn ngữ đã hết hạn hoặc video đã thay đổi. Hãy chạy STT lại.") from exc
