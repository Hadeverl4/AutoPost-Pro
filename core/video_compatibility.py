"""Read-only local media inspection and versioned, method-specific preflight rules."""
import json
import math
import os
import shutil
import subprocess
import base64
import copy
import hashlib
import uuid
from functools import lru_cache
from fractions import Fraction
from pathlib import Path


THUMBNAIL_CACHE_VERSION = "1"
THUMBNAIL_CACHE_LIMIT = 2000
_thumbnail_writes = 0


def _thumbnail_cache_dir():
    from core.runtime_paths import data_path
    return Path(data_path("cache", "thumbnails"))


def _encode_thumbnail(path, max_edge):
    import av
    with av.open(path) as container:
        stream = next(iter(container.streams.video), None)
        if stream is None:
            return None
        frame = next(container.decode(stream), None)
        if frame is None:
            return None
        # Keep enough pixels for high-DPI cards without retaining full 4K/8K frames.
        scale = min(1, max_edge / max(frame.width, frame.height))
        width, height = max(2, int(frame.width * scale) // 2 * 2), max(2, int(frame.height * scale) // 2 * 2)
        image = frame.reformat(width=width, height=height, format='yuvj420p')
        image.pts = 0
        image.time_base = Fraction(1, 25)
        encoder = av.CodecContext.create('mjpeg', 'w')
        encoder.width, encoder.height, encoder.pix_fmt = width, height, 'yuvj420p'
        encoder.time_base = Fraction(1, 25)
        return b''.join(bytes(packet) for packet in [*encoder.encode(image), *encoder.encode(None)])


def _store_thumbnail(target, data):
    """Best effort: a cache failure must never block the preview."""
    global _thumbnail_writes
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        temporary = target.with_name(f"{target.stem}.{uuid.uuid4().hex}.tmp")
        temporary.write_bytes(data)
        os.replace(temporary, target)
        _thumbnail_writes += 1
        if _thumbnail_writes % 64 == 0:
            entries = sorted([*target.parent.glob("*.jpg"), *target.parent.glob("*.json")],
                             key=lambda item: item.stat().st_mtime, reverse=True)
            for stale in entries[THUMBNAIL_CACHE_LIMIT:]:
                stale.unlink(missing_ok=True)
    except OSError:
        pass


@lru_cache(maxsize=96)
def _thumbnail(path, modified, size, max_edge):
    # Decoding a video frame costs about 0.1 s; the disk copy survives app restarts.
    key = hashlib.sha1(f"{THUMBNAIL_CACHE_VERSION}|{path}|{modified}|{size}|{max_edge}".encode()).hexdigest()
    target = _thumbnail_cache_dir() / f"{key}.jpg"
    try:
        data = target.read_bytes()
        os.utime(target)  # Recently shown previews survive pruning.
    except OSError:
        data = None
    if not data:
        data = _encode_thumbnail(path, max_edge)
        if data is None:
            return None
        _store_thumbnail(target, data)
    return 'data:image/jpeg;base64,' + base64.b64encode(data).decode('ascii')


def video_thumbnail(path, max_edge=1920):
    """Preview of an already validated local media path, cached in memory and on disk."""
    try:
        path = Path(path)
        stat = path.stat()
        return _thumbnail(str(path), stat.st_mtime_ns, stat.st_size, max_edge)
    except Exception:
        return None  # A missing thumbnail must never prevent editing/posting.

POLICY_VERSION = "2026-11-01"
RULES = {
    "youtube_shorts": {"platform": "youtube", "max_seconds": 180,
        "source": "https://support.google.com/youtube/answer/15424877", "orientation": "square_or_vertical"},
    "youtube_video": {"platform": "youtube", "source": "https://support.google.com/youtube/answer/71673"},
    "tiktok_video": {"platform": "tiktok", "source": "https://support.tiktok.com/en/using-tiktok/creating-videos"},
    "facebook_reel": {"platform": "facebook", "source": "https://about.fb.com/news/2025/06/making-it-easier-create-videos-facebook/"},
    "instagram_reel": {"platform": "instagram", "source": "https://developers.facebook.com/docs/instagram-platform/content-publishing/"},
    "x_video": {"platform": "x", "source": "https://help.x.com/en/using-x/x-videos"},
    "threads_video": {"platform": "threads", "source": "https://developers.facebook.com/docs/threads/"},
}


def normalize_metadata(payload):
    streams = payload.get("streams", [])
    video = next((s for s in streams if s.get("codec_type") == "video" and not s.get("disposition", {}).get("attached_pic")), None)
    if video is None:
        return {"status": "invalid", "reason": "File không có luồng video hợp lệ."}
    try:
        width, height = int(video.get("width", 0)), int(video.get("height", 0))
        rotation = float(video.get("tags", {}).get("rotate", 0))
        for side in video.get("side_data_list", []):
            rotation = float(side.get("rotation", rotation))
        if abs(rotation) % 180 == 90:
            width, height = height, width
        sar = video.get("sample_aspect_ratio", "1:1").split(":")
        # Non-square pixel display geometry, rather than encoded raster alone.
        ratio = float(sar[0]) / float(sar[1]) if len(sar) == 2 and float(sar[1]) else 1
        if abs(rotation) % 180 == 90:
            height = round(height * ratio)
        else:
            width = round(width * ratio)
        duration = float(video.get("duration") or payload.get("format", {}).get("duration") or 0)
        if not math.isfinite(duration) or duration <= 0 or width <= 0 or height <= 0:
            raise ValueError()
    except (ValueError, TypeError, ZeroDivisionError, OverflowError, AttributeError):
        return {"status": "unknown", "reason": "Chưa xác định được kích thước hoặc thời lượng video."}
    divisor = math.gcd(width, height)
    return {"status": "ready", "width": width, "height": height, "duration_seconds": duration,
            "orientation": "square" if width == height else "vertical" if height > width else "horizontal",
            "aspect_ratio": f"{width//divisor}:{height//divisor}", "codec": video.get("codec_name", ""),
            "has_audio": any(s.get("codec_type") == "audio" for s in streams),
            "bytes": int(payload.get("format", {}).get("size", 0) or 0)}


def inspect_video(path):
    path = Path(path)
    if not path.is_file():
        return {"status": "invalid", "reason": "Không tìm thấy file video."}
    stat = path.stat()
    # Callers may edit the result; never hand out the cached object itself.
    return copy.deepcopy(_inspect_cached(str(path), stat.st_mtime_ns, stat.st_size))


@lru_cache(maxsize=512)
def _inspect_cached(path, modified, size):
    # ffprobe costs ~70 ms per file. The result depends only on the file, so keep it across restarts.
    key = hashlib.sha1(f"meta|{THUMBNAIL_CACHE_VERSION}|{path}|{modified}|{size}".encode()).hexdigest()
    target = _thumbnail_cache_dir() / f"{key}.json"
    try:
        cached = json.loads(target.read_text(encoding="utf-8"))
        if isinstance(cached, dict) and cached.get("status") and cached.get("status") != "unknown":
            os.utime(target)
            return cached
    except (OSError, ValueError):
        pass
    result = _probe_video(Path(path))
    if result.get("status") != "unknown":  # A missing reader or unreadable moment may recover later.
        _store_thumbnail(target, json.dumps(result, ensure_ascii=False).encode("utf-8"))
    return result


def _probe_video(path):
    binary = os.environ.get("FFPROBE_PATH") or shutil.which("ffprobe")
    if binary:
        try:
            result = subprocess.run([binary, "-v", "error", "-show_streams", "-show_format", "-of", "json", str(path)],
                                    capture_output=True, timeout=12, check=False,
                                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            if result.returncode == 0:
                return normalize_metadata(json.loads(result.stdout))
        except (OSError, ValueError, subprocess.TimeoutExpired):
            pass
    try:
        import av
        with av.open(str(path)) as container:
            streams = []
            for stream in container.streams:
                item = {"codec_type": stream.type}
                if stream.type == "video":
                    item.update(width=stream.width, height=stream.height, codec_name=stream.codec_context.name,
                                duration=float(stream.duration * stream.time_base) if stream.duration else None,
                                tags=dict(stream.metadata))
                streams.append(item)
            return normalize_metadata({"streams": streams, "format": {
                "duration": container.duration / av.time_base if container.duration else 0, "size": path.stat().st_size}})
    except ImportError:
        return {"status": "unknown", "reason": "Cần ffprobe hoặc bộ đọc PyAV để kiểm tra video."}
    except Exception:
        return {"status": "unknown", "reason": "Không đọc được video; kiểm tra file trước khi tiếp tục."}


def assess(metadata, platform, post_type):
    rule = RULES.get(post_type)
    result = {"status": "unknown", "issues": [], "policy_version": POLICY_VERSION,
              "source": rule.get("source") if rule else None, "method": "browser_automation"}
    issues = result["issues"]
    if not rule or rule["platform"] != platform:
        result.update(status="blocked", issues=["Loại bài không khớp nền tảng."])
        return result
    if metadata.get("status") != "ready":
        result.update(status="blocked" if metadata.get("status") == "invalid" else "unknown",
                      issues=[metadata.get("reason", "Chưa kiểm tra được file video.")])
        return result
    if post_type == "youtube_shorts":
        if metadata["duration_seconds"] > 180:
            issues.append("Video vượt 3 phút, không phù hợp chế độ YouTube Shorts.")
        if metadata["orientation"] == "horizontal":
            issues.append("YouTube Shorts yêu cầu khung hình vuông hoặc dọc.")
        result["status"] = "blocked" if issues else "passed"
    else:
        issues.append("Giới hạn còn phụ thuộc tài khoản và luồng đăng trên trình duyệt; cần xác nhận trước khi chạy.")
    if metadata.get("codec") not in {"h264", "hevc", "av1", "vp9"}:
        issues.append("Codec ít phổ biến; nên kiểm tra phát lại và khả năng xử lý của nơi đăng.")
        if result["status"] == "passed": result["status"] = "warning"
    if not metadata.get("has_audio"):
        issues.append("Video không có âm thanh; STT sẽ không tạo được kịch bản từ giọng nói.")
        if result["status"] == "passed": result["status"] = "warning"
    return result
