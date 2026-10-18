"""AutoPost Pro Windows native shell — unchanged HTML/CSS/JS in Edge WebView2.

Opt-in entrypoint, separate from the legacy browser-based EXE and QA server.
No dependency on a fixed TCP port, no external web browser, no installer and
no automatic publishing in the native BETA. GUI is never started on import.
"""
import ctypes
import hashlib
import json
import os
import sys
import threading
import time
import urllib.error
import urllib.request
from contextlib import contextmanager
from pathlib import Path

STARTUP_TIMEOUT_SECONDS = 25.0
SHUTDOWN_TIMEOUT_SECONDS = 8.0
_CONFLICT_PORTS = (8000, 8001)


def prepare_native_environment(env=None, *, full=False):
    """Explicit native beta flags, set BEFORE importing main/core.config."""
    environ = os.environ if env is None else env
    environ["AUTOPOST_LAUNCH_MODE"] = "native_full" if full else "native"
    environ["AUTOPOST_DISABLE_BROWSER_OPEN"] = "1"
    # This is a pre-release desktop shell; never start the durable worker.
    # Interactive platform automation remains available only on user action.
    environ["PUBLISH_RUNTIME_ENABLED"] = "false"
    environ["PUBLISH_EXECUTION_ENABLED"] = "false"
    if full:
        # Keep the configured database and user account settings. Never
        # elevate permissions, enable autonomous publishing, or overwrite .env.
        return
    # The existing preview remains isolated and read-only.
    # Do not touch local developer PostgreSQL (including the default DB URL).
    environ["DATABASE_URL"] = (
        "postgresql+psycopg://native_preview_disabled@127.0.0.1:1/native_preview_disabled"
    )
    environ["AUTH_ENFORCE"] = "false"
    environ["GUEST_TOOL_ACCESS_ENABLED"] = "true"


def find_shared_data_runtime(app_data_root, ports=_CONFLICT_PORTS, opener=None):
    """Read-only probe. Refuse a new window if an existing server uses our data."""
    get_url = urllib.request.urlopen if opener is None else opener
    data_root = str(Path(app_data_root).resolve()).casefold()
    for port in ports:
        try:
            with get_url(
                "http://127.0.0.1:{}/api/runtime-info".format(port),
                timeout=0.35,
            ) as response:
                if response.status != 200:
                    continue
                payload = json.loads(response.read(4096).decode("utf-8"))
                if (
                    isinstance(payload, dict)
                    and payload.get("success") is True
                    and str(payload.get("app_data_root") or "").casefold() == data_root
                ):
                    return port
        except (OSError, ValueError, UnicodeError, urllib.error.URLError):
            continue
    return None


@contextmanager
def single_native_instance(data_root):
    """Windows named mutex is released on process exit; never touches other PIDs."""
    if not sys.platform.startswith("win"):
        raise RuntimeError("Native Desktop Shell currently supports Windows only.")
    name_hash = hashlib.sha256(
        str(Path(data_root).resolve()).casefold().encode("utf-8")
    ).hexdigest()[:20]
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateMutexW.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_wchar_p]
    kernel.CreateMutexW.restype = ctypes.c_void_p
    kernel.CloseHandle.argtypes = [ctypes.c_void_p]
    kernel.CloseHandle.restype = ctypes.c_int
    handle = kernel.CreateMutexW(None, 0, "Local\\AutoPostProNative-" + name_hash)
    if not handle:
        raise RuntimeError("Cannot create native application instance lock.")
    try:
        if ctypes.get_last_error() == 183:  # ERROR_ALREADY_EXISTS
            raise RuntimeError("AutoPost Pro Native is already open for this profile.")
        yield
    finally:
        kernel.CloseHandle(handle)


def bound_server_url(server):
    """Uvicorn binds port 0 on loopback; obtain its real bound socket, not a guess."""
    for listener in getattr(server, "servers", []) or []:
        for sock in getattr(listener, "sockets", []) or []:
            host, port = sock.getsockname()[:2]
            if host == "127.0.0.1" and isinstance(port, int) and port > 0:
                return "http://127.0.0.1:{}".format(port)
    return None


def await_server_url(server, thread, timeout_seconds=STARTUP_TIMEOUT_SECONDS):
    deadline = time.monotonic() + timeout_seconds
    while time.monotonic() < deadline:
        if getattr(server, "started", False):
            url = bound_server_url(server)
            if url:
                return url
        if not thread.is_alive():
            raise RuntimeError("Local backend exited before Native window started.")
        time.sleep(0.05)
    raise RuntimeError("Local backend did not start within the allowed time.")


class NativeWindowBridge:
    """Only safe, fixed desktop actions; never accept a filesystem path from JS."""

    def __init__(self):
        self._window = None

    def _attach(self, window):
        self._window = window

    def _detach(self):
        self._window = None

    def request_close(self):
        """Invoked by pywebview's JS bridge after the UI confirmation."""
        window = self._window
        if window is None:
            return {"success": False}
        # This closes only the window owned by this native process. The
        # run_native_shell finally block then stops only its Uvicorn server.
        window.destroy()
        return {"success": True}

    def open_video_folder(self):
        """Open the current app's uploads directory in Windows Explorer."""
        from core.config import UPLOADS_DIR
        folder = Path(UPLOADS_DIR).resolve()
        if not folder.is_dir():
            return {"success": False, "error": "Video folder is unavailable."}
        if not sys.platform.startswith("win"):
            return {"success": False, "error": "Windows only."}
        try:
            os.startfile(str(folder))
        except OSError:
            return {"success": False, "error": "Cannot open video folder."}
        return {"success": True}


def run_native_shell():
    if not sys.platform.startswith("win"):
        raise RuntimeError("Native Beta supports Windows 10/11 only.")
    prepare_native_environment(full=os.environ.get("AUTOPOST_NATIVE_PREVIEW") != "1")

    # Lazy imports keep unit tests and existing browser/QA execution unchanged.
    import uvicorn
    import webview
    from core.runtime_paths import APP_DATA_ROOT
    import main

    with single_native_instance(APP_DATA_ROOT):
        conflicting_port = find_shared_data_runtime(APP_DATA_ROOT)
        if conflicting_port is not None:
            raise RuntimeError(
                "An existing AutoPost Pro server is using this data directory "
                "(localhost:{}). Close that instance first or use an isolated "
                "AUTOPOST_DATA_DIR for QA.".format(conflicting_port)
            )

        config = uvicorn.Config(
            main.app, host="127.0.0.1", port=0,
            reload=False, workers=1, log_level="warning",
            access_log=False,
        )
        server = uvicorn.Server(config)
        thread = threading.Thread(
            target=server.run, name="autopost-native-backend", daemon=True
        )
        thread.start()
        try:
            url = await_server_url(server, thread)
            bridge = NativeWindowBridge()
            # Regular OS titlebar (min/max/close and Snap), NOT a redesigned UI.
            window = webview.create_window(
                "AutoPost Pro",
                url=url + "/",
                js_api=bridge,
                width=1400, height=900,
                min_size=(980, 660),
                resizable=True,
                frameless=False,
                background_color="#0d1117",
            )
            bridge._attach(window)
            main.app.state.native_close_window = window.destroy
            storage_dir = str(Path(APP_DATA_ROOT) / "webview")
            # Must be called from the main thread. This blocks until close.
            webview.start(
                gui="edgechromium",
                debug=False,
                private_mode=False,
                storage_path=storage_dir,
            )
        finally:
            if "bridge" in locals():
                bridge._detach()
            main.app.state.native_close_window = None
            server.should_exit = True
            thread.join(timeout=SHUTDOWN_TIMEOUT_SECONDS)
            if thread.is_alive():
                # Never force-kill unrelated processes or call os._exit.
                print("[NATIVE] Backend shutdown timed out; exiting GUI loop.")
    return 0


def native_frozen_smoke():
    """No GUI, network, publishing or database writes outside isolated data."""
    prepare_native_environment()
    from core.runtime_paths import is_frozen, resource_path, APP_DATA_ROOT
    if not is_frozen():
        raise RuntimeError("Native frozen smoke must use a packaged EXE.")
    import webview
    import main
    required = (
        resource_path("web", "index.html"),
        resource_path("web", "script.js"),
        resource_path("web", "style.css"),
        resource_path("web", "assets", "autopost-icon.png"),
        resource_path("web", "assets", "autopost-icon.ico"),
        resource_path("danh_sach_video.xlsx"),
        resource_path("beta_version.json"),
    )
    if any(not Path(item).is_file() for item in required):
        raise RuntimeError("Native EXE is missing packaged resources.")
    if not callable(webview.create_window) or not callable(webview.start):
        raise RuntimeError("Native WebView backend was not packaged correctly.")
    if not main.app:
        raise RuntimeError("FastAPI backend was not bundled.")
    print("[NATIVE-SMOKE] bundled FastAPI/frontend/WebView2 modules PASS")
    print("[NATIVE-SMOKE] frozen=True; no window/server/publishing started")
    return 0


def main():
    try:
        if os.environ.get("AUTOPOST_NATIVE_SMOKE_TEST") == "1":
            return native_frozen_smoke()
        return run_native_shell()
    except Exception as error:
        # No DB URLs, session tokens, stack dumps or filesystem paths.
        print("[NATIVE] Startup unavailable: {}.".format(type(error).__name__))
        print(
            "[NATIVE] Windows WebView2 Runtime + pywebview are required. "
            "The legacy browser-based app has not been changed."
        )
        if sys.platform.startswith("win"):
            try:
                ctypes.windll.user32.MessageBoxW(
                    None,
                    "Không thể khởi động AutoPost Pro Native. "
                    "Hãy kiểm tra Microsoft Edge WebView2 Runtime hoặc liên hệ Developer.",
                    "AutoPost Pro — Lỗi khởi động",
                    0x10,
                )
            except (OSError, AttributeError):
                pass
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
