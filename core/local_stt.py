"""Optional local whisper.cpp transcription; never downloads models or modifies videos."""
import os
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

from core.config import UPLOADS_DIR
from core.runtime_paths import resource_path
from core.stt_model_settings import model_path
from core.stt_language import LanguageDetectionError, detect_video_language, detector_ready

VIDEO_EXTENSIONS = {".mp4", ".mov", ".avi", ".mkv", ".webm"}


def _audio_duration_seconds(video):
    """Optional read-only probe; never block STT if ffprobe is unavailable."""
    configured = os.environ.get("FFPROBE_PATH", "").strip()
    ffmpeg = os.environ.get("FFMPEG_PATH", "").strip()
    sibling = Path(ffmpeg).with_name("ffprobe.exe") if ffmpeg else None
    binary = configured or (str(sibling) if sibling and sibling.is_file() else shutil.which("ffprobe"))
    if not binary:
        return None
    try:
        result = subprocess.run(
            [str(binary), "-v", "error", "-select_streams", "a:0",
             "-show_entries", "stream=duration:format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(video)],
            capture_output=True, text=True, timeout=8, check=False,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        if result.returncode != 0:
            return None
        values = []
        for line in result.stdout.splitlines():
            try:
                value = float(line.strip())
                if 0 < value < 86400 and value == value:
                    values.append(value)
            except ValueError:
                continue
        return round(values[0], 2) if values else None
    except (OSError, subprocess.SubprocessError):
        return None


def _whisperps_module_directory():
    """Optional isolated module directory; does not modify user PSModulePath."""
    value = os.environ.get("AUTOPOST_WHISPERPS_MODULE_DIR", "").strip()
    if not value and os.environ.get("LOCALAPPDATA"):
        value = str(Path(os.environ["LOCALAPPDATA"]) / "AutoPostPro" / "stt-modules")
    return Path(value).resolve() if value else None


def _powershell_module_path():
    directory = _whisperps_module_directory()
    if directory is None:
        return None
    # WhisperPS is never fetched or executed automatically.
    manifests = sorted(directory.glob("WhisperPS/**/WhisperPS.psd1")) if directory.is_dir() else []
    if not manifests:
        return None
    # The official ZIP may contain a nested WhisperPS/WhisperPS folder.
    module_root = manifests[0].parent.parent
    return str(module_root) + os.pathsep + os.environ.get("PSModulePath", "")


def _whisperps_manifest():
    folder = _whisperps_module_directory()
    if folder and folder.is_dir():
        return next(iter(sorted(folder.glob("WhisperPS/**/WhisperPS.psd1"))), None)
    return None


def _whisperps_available():
    """WhisperPS is the official Const-me COM wrapper, not WhisperDesktop.exe."""
    if os.name != "nt" or not shutil.which("powershell.exe"):
        return False
    try:
        env = os.environ.copy()
        local_path = _powershell_module_path()
        if local_path:
            env["PSModulePath"] = local_path
        manifest = _whisperps_manifest()
        probe = (
            "Import-Module '" + str(manifest).replace("'", "''") + "' -ErrorAction Stop"
            if manifest else "Import-Module WhisperPS -ErrorAction Stop"
        )
        result = subprocess.run(
            ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command",
             probe],
            timeout=12, capture_output=True, check=False, env=env,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        return result.returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def stt_status():
    model = model_path()
    cli = Path(os.environ.get("WHISPER_CLI_PATH") or "")
    ffmpeg = Path(os.environ.get("FFMPEG_PATH") or "")
    whisperps = _whisperps_available()
    cli_ready = cli.is_file() and ffmpeg.is_file()
    language_ready = detector_ready()
    return {
        "model_found": model.is_file(),
        "backend": "whisperps" if whisperps else ("whisper-cli" if cli_ready else "unavailable"),
        "engine_ready": whisperps or cli_ready,
        "ready": model.is_file() and (whisperps or cli_ready) and language_ready,
        "language_detection_ready": language_ready,
        "message": (
            "Sẵn sàng STT cục bộ."
            if model.is_file() and (whisperps or cli_ready) and language_ready
            else ("Cần chuẩn bị bộ nhận diện ngôn ngữ cục bộ."
                  if not language_ready else "Cần cài WhisperPS (Const-me) hoặc cấu hình whisper-cli và FFmpeg; model được kiểm tra riêng.")
        ),
    }


def resolve_video(filename: str) -> Path:
    """Resolve a supported upload without accepting traversal or external symlinks."""
    if not filename or Path(filename).name != filename or Path(filename).suffix.lower() not in VIDEO_EXTENSIONS:
        raise ValueError("Invalid video filename.")
    uploads = Path(UPLOADS_DIR).resolve()
    video = (uploads / filename).resolve()
    if video.parent != uploads or not video.is_file():
        raise ValueError("Video not found in uploads.")
    return video


def transcribe_video(filename: str, metrics=None, preparation=None) -> str:
    """Called only on explicit user request; never modifies Excel or video."""
    video = resolve_video(filename)
    if metrics is not None:
        metrics["audio_seconds"] = _audio_duration_seconds(video)
    status = stt_status()
    if status.get("language_detection_ready") is False:
        raise LanguageDetectionError("Chưa có bộ nhận diện ngôn ngữ cục bộ. Cần chuẩn bị model STT đa ngôn ngữ.")
    if not status["ready"]:
        raise RuntimeError("Local STT engine not configured.")
    model = model_path()
    if preparation:
        from core.stt_preparation import verify_preparation
        language_details = verify_preparation(filename, preparation)
    else:
        language_details = detect_video_language(video)
    language = language_details["language"]
    if metrics is not None:
        metrics.update(language_details)
    if status["backend"] == "whisperps":
        from core.whisper_worker import transcribe as worker_transcribe
        with tempfile.TemporaryDirectory(prefix="autopost-stt-") as folder:
            output = Path(folder) / "transcript.txt"
            env = os.environ.copy()
            local_path = _powershell_module_path()
            if local_path:
                env["PSModulePath"] = local_path
            details = worker_transcribe(model, video, output, manifest=_whisperps_manifest(), environment=env,
                                        language=language)
            if metrics is not None:
                metrics.update(backend="whisperps", load_ms=details.get("load_ms", 0),
                               inference_ms=details.get("transcription_ms"),
                               queue_ms=details.get("queue_ms", 0),
                               gpu=(details.get("adapter") if details.get("adapter") != "Tự động" else "Tự động (backend lựa chọn)"))
            if not output.is_file():
                raise RuntimeError("WhisperPS produced no transcript.")
            return output.read_text(encoding="utf-8-sig").strip()
    cli = Path(os.environ["WHISPER_CLI_PATH"])
    ffmpeg = Path(os.environ["FFMPEG_PATH"])
    with tempfile.TemporaryDirectory(prefix="autopost-stt-") as folder:
        work = Path(folder)
        audio = work / "audio.wav"
        target = work / "transcript"
        subprocess.run(
            [str(ffmpeg), "-nostdin", "-hide_banner", "-loglevel", "error",
             "-i", str(video), "-vn", "-ar", "16000", "-ac", "1", "-c:a", "pcm_s16le",
             "-y", str(audio)],
            check=True, timeout=180, capture_output=True,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        inference_start = time.perf_counter()
        subprocess.run(
            [str(cli), "-m", str(model), "-f", str(audio), "-l", language, "-otxt",
             "-of", str(target), "-nt"],
            check=True, timeout=3600, capture_output=True,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        if metrics is not None:
            metrics.update(backend="whisper-cli", load_ms=None,
                           inference_ms=round((time.perf_counter() - inference_start) * 1000),
                           queue_ms=None, gpu="không được backend báo cáo")
        txt = target.with_suffix(".txt")
        if not txt.is_file():
            raise RuntimeError("STT engine produced no transcript.")
        return txt.read_text(encoding="utf-8").strip()
