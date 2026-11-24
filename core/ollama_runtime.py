"""Download and run the official standalone Ollama release in AutoPost data."""
import atexit
import hashlib
import os
import platform
import shutil
import socket
import subprocess
import tempfile
import threading
import time
import zipfile
from pathlib import Path

import requests

from core.runtime_paths import data_path


VERSION = "0.40.14"
RELEASE_URL = f"https://github.com/ollama/ollama/releases/download/v{VERSION}/"
WINDOWS_RELEASES = {
    "AMD64": ("ollama-windows-amd64.zip", "65d68cade6cf6375f398b518224f8c8a15e062387f38cf477abfc848de7e7e29"),
    "ARM64": ("ollama-windows-arm64.zip", "df8a4e954587ac65ba52ec26b453490a21cd58f80b55f75cf0d706f1506764a8"),
}
DEFAULT_ADDRESS = "http://127.0.0.1:11434"
_lock = threading.Lock()
_process = None
_address = None


class OllamaUnavailable(ValueError):
    pass


def _available(address):
    with requests.Session() as session:
        session.trust_env = False
        try:
            response = session.get(address + "/api/version", timeout=0.6, allow_redirects=False)
            return response.ok and bool(response.json().get("version"))
        except (requests.RequestException, ValueError, AttributeError):
            return False


def _managed_executable():
    root = Path(data_path("ai_local", "ollama"))
    release = WINDOWS_RELEASES.get(platform.machine().upper())
    return root / f"{VERSION}-{platform.machine().lower()}" / "ollama.exe", release


def _install(executable, release):
    if os.name != "nt" or not release:
        raise OllamaUnavailable("Máy này cần chạy Ollama trước khi dùng AI local.")
    asset, checksum = release
    executable.parent.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=executable.parent.parent) as directory:
        stage = Path(directory)
        archive = stage / asset
        digest = hashlib.sha256()
        with requests.get(RELEASE_URL + asset, stream=True, timeout=(10, 60)) as response:
            response.raise_for_status()
            with archive.open("wb") as output:
                for chunk in response.iter_content(1024 * 1024):
                    digest.update(chunk)
                    output.write(chunk)
        if digest.hexdigest() != checksum:
            raise ValueError("Không xác minh được gói Ollama. Vui lòng thử tải lại.")
        payload = stage / "runtime"
        with zipfile.ZipFile(archive) as package:
            package.extractall(payload)
        if not (payload / executable.name).is_file():
            raise ValueError("Gói Ollama thiếu tệp chạy.")
        try:
            payload.rename(executable.parent)
        except OSError:
            if not executable.is_file():
                raise


def _installed_executable():
    command = shutil.which("ollama")
    if command or os.name != "nt":
        return command
    local = os.environ.get("LOCALAPPDATA")
    path = Path(local) / "Programs" / "Ollama" / "ollama.exe" if local else None
    return path if path and path.is_file() else None


def _stop_process():
    global _process, _address
    process, _process, _address = _process, None, None
    if process is not None and process.poll() is None:
        process.terminate()
        try:
            process.wait(timeout=3)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=3)


def stop_runtime():
    # Do not wait behind a long runtime download on app shutdown.
    if _lock.acquire(blocking=False):
        try:
            _stop_process()
        finally:
            _lock.release()


atexit.register(stop_runtime)


def _start(executable, managed):
    global _process, _address
    env = os.environ.copy()
    env.update(OLLAMA_NO_CLOUD="1")
    if managed:
        with socket.socket() as listener:
            listener.bind(("127.0.0.1", 0))
            port = listener.getsockname()[1]
        env.update(OLLAMA_HOST=f"127.0.0.1:{port}", OLLAMA_MODELS=data_path("ai_local", "models"))
        address = f"http://127.0.0.1:{port}"
    else:
        address = DEFAULT_ADDRESS
        env["OLLAMA_HOST"] = address
    _process = subprocess.Popen([str(executable), "serve"], env=env, stdout=subprocess.DEVNULL,
                                stderr=subprocess.DEVNULL, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    try:
        for _ in range(60):
            if _process.poll() is not None:
                break
            if _available(address):
                _address = address
                return address
            time.sleep(0.25)
        raise OllamaUnavailable("Không khởi động được bộ chạy AI local.")
    except BaseException:
        _stop_process()
        raise


def runtime_address(*, install=False):
    with _lock:
        try:
            if _process is not None and _process.poll() is None and _address:
                return _address
            executable, release = _managed_executable()
            if executable.is_file():
                return _start(executable, managed=True)
            if _available(DEFAULT_ADDRESS):
                return DEFAULT_ADDRESS
            installed = _installed_executable()
            if installed:
                return _start(installed, managed=False)
            if not install:
                raise OllamaUnavailable("Bấm Tải và dùng Qwen trong Settings để chuẩn bị AI local.")
            _install(executable, release)
            return _start(executable, managed=True)
        except (OSError, requests.RequestException, zipfile.BadZipFile) as error:
            raise OllamaUnavailable("Không chuẩn bị được bộ chạy AI local. Kiểm tra mạng và dung lượng trống rồi thử lại.") from error
