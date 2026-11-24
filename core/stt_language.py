"""Offline language identification per video; no transcript or language reused."""
import importlib.util
import os
import threading
import time
from pathlib import Path

from core.runtime_paths import resource_path

_LOCK = threading.Lock()
_MODEL = None
_MODEL_PATH = None
SAMPLE_RATE = 16000
SAMPLE_SECONDS = 90
MIN_CONFIDENCE = 0.5


class LanguageDetectionError(RuntimeError):
    """A safe, user-facing failure; never fall back to a guessed language."""


def detector_path():
    return Path(os.environ.get("AUTOPOST_STT_LANGUAGE_MODEL") or
                resource_path("models", "stt-language"))


def detector_ready():
    folder = detector_path()
    return (importlib.util.find_spec("faster_whisper") is not None and
            all((folder / name).is_file() for name in
                ("model.bin", "config.json", "tokenizer.json", "vocabulary.txt")))


def _load_detector(folder):
    from faster_whisper import WhisperModel
    return WhisperModel(str(folder), device="cpu", compute_type="int8",
                        cpu_threads=min(4, os.cpu_count() or 1),
                        local_files_only=True)


def _audio_sample(video):
    """Decode at most 90 seconds, avoiding whole-video memory use or FFmpeg setup."""
    import av
    import numpy as np
    chunks = []
    count = 0
    limit = SAMPLE_RATE * SAMPLE_SECONDS
    resampler = av.AudioResampler(format="fltp", layout="mono", rate=SAMPLE_RATE)
    with av.open(str(video)) as container:
        if not container.streams.audio:
            raise LanguageDetectionError("Video không có âm thanh để nhận diện ngôn ngữ.")
        for frame in container.decode(audio=0):
            frame.pts = None
            for output in resampler.resample(frame):
                samples = output.to_ndarray().reshape(-1)[:limit - count]
                chunks.append(samples)
                count += samples.size
            if count >= limit:
                break
        if count < limit:
            for output in resampler.resample(None):
                samples = output.to_ndarray().reshape(-1)[:limit - count]
                chunks.append(samples)
                count += samples.size
    if not count:
        raise LanguageDetectionError("Video không có âm thanh để nhận diện ngôn ngữ.")
    return np.concatenate(chunks).astype(np.float32, copy=False)


def _identify(model, audio):
    import numpy as np
    from faster_whisper.vad import get_speech_timestamps
    speech = get_speech_timestamps(audio)
    if not speech:
        raise LanguageDetectionError("Không tìm thấy giọng nói trong 90 giây đầu video. Hãy kiểm tra âm thanh.")
    sample = np.concatenate([audio[chunk["start"]:chunk["end"]] for chunk in speech])
    language, probability, _ = model.detect_language(
        audio=sample, language_detection_segments=3,
        language_detection_threshold=0.7,
    )
    if not language or not probability >= MIN_CONFIDENCE:
        raise LanguageDetectionError("Chưa xác định chắc chắn ngôn ngữ video. Hãy kiểm tra giọng nói và tiếng nền.")
    return language, float(probability)


def detect_video_language(video):
    global _MODEL, _MODEL_PATH
    started = time.perf_counter()
    if not detector_ready():
        raise LanguageDetectionError("Chưa có bộ nhận diện ngôn ngữ cục bộ. Cần chuẩn bị model STT đa ngôn ngữ.")
    try:
        with _LOCK:
            folder = detector_path().resolve()
            if _MODEL is None or _MODEL_PATH != folder:
                model = _load_detector(folder)
                _MODEL, _MODEL_PATH = model, folder
            language, confidence = _identify(_MODEL, _audio_sample(video))
        return {"language": language, "language_probability": confidence,
                "language_detection_ms": round((time.perf_counter() - started) * 1000)}
    except LanguageDetectionError:
        raise
    except Exception as exc:
        raise LanguageDetectionError("Không thể nhận diện ngôn ngữ từ âm thanh cục bộ. Hãy kiểm tra video và model.") from exc
