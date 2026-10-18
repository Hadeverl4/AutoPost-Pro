"""Native Windows shell tests: NO browser, PostgreSQL, publishing, EXE or process kill."""
import io
import json
import os
import asyncio
import tempfile
import threading
import unittest
from contextlib import nullcontext
from pathlib import Path
from types import ModuleType, SimpleNamespace
from unittest.mock import Mock, patch
from fastapi.testclient import TestClient

import desktop_native
import main as web_app

ROOT = Path(__file__).resolve().parents[1]


class FakeResponse:
    def __init__(self, payload, status=200):
        self.status = status
        self._data = json.dumps(payload).encode("utf-8")

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def read(self, _max_bytes):
        return self._data


class NativeShellTests(unittest.TestCase):
    def test_beta_environment_never_enables_worker_or_opens_browser(self):
        env = {
            "PUBLISH_RUNTIME_ENABLED": "true",
            "PUBLISH_EXECUTION_ENABLED": "true",
            "AUTH_ENFORCE": "true",
            "DATABASE_URL": "do-not-modify",
        }
        desktop_native.prepare_native_environment(env)
        self.assertEqual(env["PUBLISH_RUNTIME_ENABLED"], "false")
        self.assertEqual(env["PUBLISH_EXECUTION_ENABLED"], "false")
        self.assertEqual(env["AUTOPOST_DISABLE_BROWSER_OPEN"], "1")
        self.assertEqual(env["AUTOPOST_LAUNCH_MODE"], "native")
        self.assertEqual(env["AUTH_ENFORCE"], "false")
        self.assertEqual(env["GUEST_TOOL_ACCESS_ENABLED"], "true")
        self.assertIn("@127.0.0.1:1/", env["DATABASE_URL"])
        self.assertNotIn("do-not-modify", env["DATABASE_URL"])

    def test_native_beta_http_apis_reject_all_mutating_requests(self):
        with patch.object(web_app, "LAUNCH_MODE", "native"):
            client = TestClient(web_app.app)
            for method, path in (
                ("post", "/api/start-batch"),
                ("post", "/api/start-smart-batch"),
                ("post", "/api/setup-profile"),
                ("post", "/api/test-telegram"),
                ("post", "/api/auth/login"),
                ("post", "/api/shutdown-app"),
                ("put", "/api/profile-platform-settings"),
                ("delete", "/api/some-resource"),
            ):
                with self.subTest(method=method, path=path):
                    response = client.request(method.upper(), path, json={})
                    self.assertEqual(response.status_code, 403, response.text)
                    self.assertIn("read-only", response.json()["error"])
            status = client.get("/api/runtime-info")
            self.assertEqual(status.status_code, 200)
            self.assertTrue(status.json()["success"])

    def test_native_startup_never_initializes_database_or_worker(self):
        with patch.object(web_app, "LAUNCH_MODE", "native"), patch.object(
            web_app, "initialize_auth"
        ) as auth, patch.object(web_app, "get_default_runtime") as runtime:
            asyncio.run(web_app.log_runtime_startup())
            auth.assert_not_called()
            runtime.assert_not_called()

    def test_random_loopback_listener_url_only(self):
        def server_for(ip, port):
            return SimpleNamespace(
                servers=[SimpleNamespace(sockets=[
                    SimpleNamespace(getsockname=lambda: (ip, port))
                ])]
            )
        self.assertEqual(
            desktop_native.bound_server_url(server_for("127.0.0.1", 55123)),
            "http://127.0.0.1:55123",
        )
        self.assertIsNone(desktop_native.bound_server_url(server_for("0.0.0.0", 55123)))
        self.assertIsNone(desktop_native.bound_server_url(server_for("127.0.0.1", 0)))

    def test_existing_instance_with_same_data_root_blocks_only_when_real(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()

            def opener(url, timeout):
                self.assertEqual(timeout, 0.35)
                if ":8000/" in url:
                    return FakeResponse({
                        "success": True, "app_data_root": str(root), "pid": 1234
                    })
                return FakeResponse({"success": False})
            self.assertEqual(desktop_native.find_shared_data_runtime(root, opener=opener), 8000)

            def unrelated(url, timeout):
                return FakeResponse({
                    "success": True, "app_data_root": str(root / "another-profile")
                })
            self.assertIsNone(desktop_native.find_shared_data_runtime(root, opener=unrelated))

    def test_backend_failure_refuses_to_open_native_gui(self):
        stopped = SimpleNamespace(is_alive=lambda: False)
        server = SimpleNamespace(started=False)
        with self.assertRaises(RuntimeError):
            desktop_native.await_server_url(server, stopped, timeout_seconds=0.02)

    def test_native_gui_stays_on_main_thread_and_terminates_own_server(self):
        class FakeServer:
            def __init__(self):
                self.started = False
                self.should_exit = False
                self.servers = [SimpleNamespace(sockets=[
                    SimpleNamespace(getsockname=lambda: ("127.0.0.1", 55331))
                ])]
            def run(self):
                self.started = True
                while not self.should_exit:
                    threading.Event().wait(0.01)

        fake_server = FakeServer()
        uvicorn = ModuleType("uvicorn")
        uvicorn.Config = Mock(return_value="mock-config")
        uvicorn.Server = Mock(return_value=fake_server)
        window = SimpleNamespace(destroy=Mock())
        webview = ModuleType("webview")
        webview.create_window = Mock(return_value=window)
        def start(**kwargs):
            self.assertEqual(threading.current_thread(), threading.main_thread())
            self.assertEqual(kwargs["gui"], "edgechromium")
            self.assertFalse(kwargs["private_mode"])
            self.assertTrue(fake_server.started)
            self.assertTrue(kwargs["storage_path"].endswith("webview"))
            bridge = webview.create_window.call_args.kwargs["js_api"]
            self.assertIsInstance(bridge, desktop_native.NativeWindowBridge)
            self.assertEqual(bridge.request_close(), {"success": True})
            window.destroy.assert_called_once()
        webview.start = Mock(side_effect=start)

        with (
            patch.dict(os.environ, {"PUBLISH_RUNTIME_ENABLED": "true"}, clear=False),
            patch.object(desktop_native.sys, "platform", "win32"),
            patch.dict("sys.modules", {"uvicorn": uvicorn, "webview": webview, "main": web_app}),
            patch.object(desktop_native, "single_native_instance", return_value=nullcontext()),
            patch.object(desktop_native, "find_shared_data_runtime", return_value=None),
        ):
            self.assertEqual(desktop_native.run_native_shell(), 0)

        self.assertTrue(fake_server.should_exit)
        self.assertEqual(webview.create_window.call_args.kwargs["url"], "http://127.0.0.1:55331/")
        self.assertFalse(webview.create_window.call_args.kwargs["frameless"])
        self.assertEqual(webview.create_window.call_args.args[0], "AutoPost Pro")
        self.assertIsNone(getattr(web_app.app.state, "native_close_window", None))
        uvicorn.Config.assert_called_once()
        kwargs = uvicorn.Config.call_args.kwargs
        self.assertEqual(kwargs["host"], "127.0.0.1")
        self.assertEqual(kwargs["port"], 0)
        self.assertEqual(kwargs["workers"], 1)

    def test_native_js_bridge_only_closes_its_attached_window(self):
        bridge = desktop_native.NativeWindowBridge()
        self.assertEqual(bridge.request_close(), {"success": False})
        owned_window = SimpleNamespace(destroy=Mock())
        bridge._attach(owned_window)
        self.assertEqual(bridge.request_close(), {"success": True})
        owned_window.destroy.assert_called_once_with()
        bridge._detach()
        self.assertEqual(bridge.request_close(), {"success": False})
        self.assertEqual(
            [name for name in dir(bridge)
             if not name.startswith("_") and callable(getattr(bridge, name))],
            ["open_video_folder", "request_close"],
        )

    def test_native_video_folder_opens_only_configured_uploads_path(self):
        with tempfile.TemporaryDirectory() as folder, patch(
            "core.config.UPLOADS_DIR", folder
        ), patch.object(desktop_native.sys, "platform", "win32"), patch.object(
            desktop_native.os, "startfile", create=True
        ) as explorer:
            self.assertEqual(desktop_native.NativeWindowBridge().open_video_folder(), {"success": True})
            explorer.assert_called_once_with(str(Path(folder).resolve()))

    def test_native_video_folder_does_not_create_missing_directory(self):
        with tempfile.TemporaryDirectory() as folder, patch(
            "core.config.UPLOADS_DIR", str(Path(folder) / "missing")
        ), patch.object(desktop_native.os, "startfile", create=True) as explorer:
            result = desktop_native.NativeWindowBridge().open_video_folder()
            self.assertFalse(result["success"])
            explorer.assert_not_called()

    def test_native_close_button_uses_js_bridge_without_http_write(self):
        script = (ROOT / "web/script.js").read_text(encoding="utf-8")
        native_check = "if (typeof window.pywebview?.api?.request_close === 'function')"
        bridge_call = "await window.pywebview.api.request_close()"
        legacy_post = "const res = await fetch('/api/shutdown-app',"
        self.assertIn(native_check, script)
        self.assertIn(bridge_call, script)
        self.assertIn("if (!res.ok || data?.success !== true)", script)
        self.assertLess(script.index(native_check), script.index(bridge_call))
        self.assertLess(script.index(bridge_call), script.index(legacy_post))
        # Never modify the HTML or CSS just to implement native close.
        self.assertIn('id="shutdown-toggle"', (ROOT / "web/index.html").read_text(encoding="utf-8"))

    def test_native_toolbar_shutdown_uses_window_not_process_kill(self):
        close = Mock()
        old_callback = getattr(web_app.app.state, "native_close_window", None)
        web_app.app.state.native_close_window = close
        try:
            with patch.object(web_app, "LAUNCH_MODE", "native"), patch.object(
                web_app.threading, "Timer"
            ) as timer, patch.object(
                web_app, "shutdown_launched_session_tree"
            ) as taskkill, patch.object(web_app.os, "_exit") as force_exit, patch.object(
                web_app, "close_console_window"
            ) as close_console:
                web_app.schedule_app_shutdown(delay_seconds=0)
                timer.return_value.start.assert_called_once()
                callback = timer.call_args.args[1]
                callback()
                close.assert_called_once()
                force_exit.assert_not_called()
                taskkill.assert_not_called()
                close_console.assert_not_called()
        finally:
            web_app.app.state.native_close_window = old_callback

    def test_native_packaging_keeps_current_ui_untouched(self):
        spec = (ROOT / "AutoPost_Pro_Native_Beta.spec").read_text(encoding="utf-8")
        requirements = (ROOT / "requirements-native.txt").read_text(encoding="utf-8")
        source = (ROOT / "desktop_native.py").read_text(encoding="utf-8")
        self.assertIn('["desktop_native.py"]', spec)
        self.assertIn('("web", "web")', spec)
        self.assertIn('("packaging/danh_sach_video.xlsx", ".")', spec)
        self.assertIn('("packaging/beta_version.json", ".")', spec)
        self.assertNotIn('("danh_sach_video.xlsx", ".")', spec)
        self.assertNotIn('(".env", ".")', spec)
        self.assertIn("collect_all(\"webview\")", spec)
        self.assertIn("console=False", spec)
        self.assertIn("pywebview==6.2.1", requirements)
        self.assertIn("webview.start(", source)
        self.assertNotIn("webbrowser.open(", source)
        self.assertIn("AUTOPOST_NATIVE_SMOKE_TEST", source)

    def test_missing_pywebview_reports_cleanly_without_running_anything(self):
        with patch.object(desktop_native, "run_native_shell", side_effect=ImportError("missing")), patch.object(
            desktop_native.sys, "platform", "linux"
        ):
            self.assertEqual(desktop_native.main(), 2)


if __name__ == "__main__":
    unittest.main()
