"""Persistent isolated WhisperPS worker: load medium model once per app lifetime."""
import atexit
import json
import logging
import os
import queue
import re
import subprocess
import threading
import time
from pathlib import Path

from core.runtime_paths import resource_path
from core.activity_log import emit
from core.stt_gpu_settings import read_gpu

_LOCK = threading.Lock()
_PROCESS = None
_MESSAGES = None
_WORKER_KEY = None
_STARTUP_SECONDS = 180
_TRANSCRIBE_SECONDS = 3600
_LOG = logging.getLogger(__name__)


def _close_worker():
    global _PROCESS, _MESSAGES, _WORKER_KEY
    process = _PROCESS
    _PROCESS = None
    _MESSAGES = None
    _WORKER_KEY = None
    if process is None or process.poll() is not None:
        return
    try:
        process.stdin.write(json.dumps({"action": "exit"}) + "\n")
        process.stdin.flush()
        process.wait(timeout=3)
    except (OSError, ValueError, subprocess.TimeoutExpired):
        # Only terminate our own child process; no unrelated processes.
        process.terminate()
        try:
            process.wait(timeout=3)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=3)


atexit.register(_close_worker)


def _read_output(process, messages):
    try:
        for line in process.stdout:
            try:
                messages.put(json.loads(line))
            except json.JSONDecodeError:
                continue
    finally:
        messages.put({"ok": False, "error": "STT worker exited."})


def _start_worker(model, manifest, environment, gpu):
    global _PROCESS, _MESSAGES, _WORKER_KEY
    _close_worker()
    script = Path(resource_path("tools", "whisperps_worker.ps1"))
    args = ["powershell.exe", "-NoProfile", "-NonInteractive", "-File", str(script),
            "-ModelPath", str(model), "-ModuleManifest", str(manifest or ""),
            "-Adapter", gpu["adapter"], "-Shader", gpu["shader"], "-Matrix", gpu["matrix"]]
    process = subprocess.Popen(args, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                               stderr=subprocess.DEVNULL, text=True, encoding="utf-8",
                               errors="replace", bufsize=1, env=environment,
                               creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    messages = queue.Queue()
    threading.Thread(target=_read_output, args=(process, messages), daemon=True).start()
    _PROCESS, _MESSAGES, _WORKER_KEY = process, messages, (str(model), str(manifest or ""), gpu["adapter"], gpu["shader"], gpu["matrix"])
    try:
        ready = messages.get(timeout=_STARTUP_SECONDS)
        if not ready.get("ready"):
            raise RuntimeError("Whisper worker cannot load model.")
        _LOG.info("Whisper medium loaded once in %s ms", ready.get("load_ms", "unknown"))
        emit("success", "stt", "Đã nạp Whisper model (%s ms)." % ready.get("load_ms", "?"))
        return ready
    except (queue.Empty, RuntimeError):
        _close_worker()
        raise RuntimeError("Whisper worker initialization failed.") from None


def transcribe(model, video, output, manifest=None, environment=None, language=None):
    """Serializes GPU requests. Never writes to the user's video or Excel."""
    global _PROCESS
    if not isinstance(language, str) or not re.fullmatch(r"[a-z]{2,3}", language):
        raise ValueError("An explicit detected language is required for each video.")
    queued_at = time.perf_counter()
    with _LOCK:
        queue_ms = round((time.perf_counter() - queued_at) * 1000)
        gpu = read_gpu()
        key = (str(model), str(manifest or ""), gpu["adapter"], gpu["shader"], gpu["matrix"])
        load_ms = 0
        if _PROCESS is None or _PROCESS.poll() is not None or _WORKER_KEY != key:
            ready = _start_worker(model, manifest, environment or os.environ.copy(), gpu)
            load_ms = ready.get("load_ms", 0)
        try:
            _PROCESS.stdin.write(json.dumps({"action": "transcribe", "video": str(video),
                                            "output": str(output), "language": language}, ensure_ascii=True) + "\n")
            _PROCESS.stdin.flush()
            result = _MESSAGES.get(timeout=_TRANSCRIBE_SECONDS)
            if not result.get("ok"):
                raise RuntimeError("Whisper worker transcription failed.")
            _LOG.info("Whisper transcription completed in %s ms", result.get("transcription_ms", "unknown"))
            emit("success", "stt", "Nhận dạng âm thanh hoàn tất (%s ms)." % result.get("transcription_ms", "?"))
            result["load_ms"] = load_ms
            result["queue_ms"] = queue_ms
            result["adapter"] = gpu["adapter"] or "Tự động"
            return result
        except (OSError, ValueError, queue.Empty, RuntimeError):
            _close_worker()
            raise RuntimeError("Whisper worker unavailable or transcription failed.") from None
