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
from unittest.mock import MagicMock, Mock, patch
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
    def test_qa_entry_isolates_editable_workspace_and_disables_database_and_publishing(self):
        from native_qa_entry import configure_qa_environment
        environment={'LOCALAPPDATA':'C:/isolated-qa-fixture','AUTOPOST_DATA_DIR':'do-not-reuse',
                     'AUTH_ENFORCE':'true','PUBLISH_EXECUTION_ENABLED':'true','DATABASE_URL':'do-not-connect',
                     'AUTOPOST_BOOTSTRAP_ADMIN_EMAIL':'do-not-use'}
        root=configure_qa_environment(environment)
        self.assertTrue(root.endswith('AutoPostPro-Native-QA-20261108'))
        self.assertEqual(environment['AUTOPOST_NATIVE_PREVIEW'],'0')
        self.assertEqual(environment['AUTH_ENFORCE'],'false')
        self.assertEqual(environment['PUBLISH_EXECUTION_ENABLED'],'false')
        self.assertEqual(environment['PUBLISH_RUNTIME_ENABLED'],'false')
        self.assertIn('@127.0.0.1:1/',environment['DATABASE_URL'])
        self.assertEqual(environment['AUTOPOST_BOOTSTRAP_ADMIN_EMAIL'],'')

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

    def test_editable_native_qa_allows_drafts_but_blocks_legacy_publish(self):
        with patch.object(web_app,'LAUNCH_MODE','native_full'),patch.object(web_app.Config,'PUBLISH_EXECUTION_ENABLED',False),patch.object(web_app.Config,'AUTH_ENFORCE',False),patch.object(web_app,'save_draft',return_value={'script':'fixture'}) as save:
            client=TestClient(web_app.app)
            for path in ['/api/start-batch','/api/start-smart-batch']:
                response=client.post(path,json={})
                self.assertEqual(response.status_code,403)
                self.assertIn('Đăng thật đang tắt',response.json()['error'])
            response=client.post('/api/videos/draft',json={'filename':'qa.mp4','fields':{'script':'fixture'}})
            self.assertEqual(response.status_code,200)
            save.assert_called_once_with('qa.mp4',{'script':'fixture'})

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
        before_show = MagicMock()
        window = SimpleNamespace(destroy=Mock(), events=SimpleNamespace(before_show=before_show, closing=MagicMock()))
        webview = ModuleType("webview")
        webview.create_window = Mock(return_value=window)
        def start(**kwargs):
            self.assertEqual(threading.current_thread(), threading.main_thread())
            self.assertEqual(kwargs["gui"], "edgechromium")
            self.assertFalse(kwargs["private_mode"])
            self.assertTrue(fake_server.started)
            self.assertTrue(kwargs["storage_path"].endswith("webview"))
            before_show.__iadd__.call_args.args[0]()
            bridge = webview.create_window.call_args.kwargs["js_api"]
            self.assertIsInstance(bridge, desktop_native.NativeWindowBridge)
            self.assertEqual(bridge.request_close(), {"success": True})
            window.destroy.assert_called_once()
        webview.start = Mock(side_effect=start)

        observer_log = Mock()
        with (
            patch.dict(os.environ, {"PUBLISH_RUNTIME_ENABLED": "true"}, clear=False),
            patch.object(desktop_native.sys, "platform", "win32"),
            patch.dict("sys.modules", {"uvicorn": uvicorn, "webview": webview, "main": web_app}),
            patch.object(desktop_native, "single_native_instance", return_value=nullcontext()),
            patch.object(desktop_native, "find_shared_data_runtime", return_value=None),
            patch.object(desktop_native, "native_webview_log", return_value=nullcontext(observer_log)),
            patch.object(desktop_native, "observe_native_webview") as observe,
        ):
            self.assertEqual(desktop_native.run_native_shell(), 0)

        observe.assert_called_once_with(window, observer_log)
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

    def test_native_webview_reloads_only_after_confirmed_renderer_exit(self):
        failure_event = MagicMock()
        core = SimpleNamespace(ProcessFailed=failure_event, Reload=Mock())
        control = SimpleNamespace(CoreWebView2=core, NavigationCompleted=MagicMock())
        form = SimpleNamespace(webview=control, IsDisposed=False, Visible=True, BeginInvoke=Mock())
        system = ModuleType("System")
        system.Action = lambda callback: callback
        forms = ModuleType("System.Windows.Forms")
        forms.DialogResult = SimpleNamespace(Yes="yes")
        forms.MessageBox = SimpleNamespace(Show=Mock(side_effect=["no", "yes", "ok"]))
        forms.MessageBoxButtons = SimpleNamespace(YesNo="YesNo", OK="OK")
        forms.MessageBoxIcon = SimpleNamespace(Warning="Warning")
        log = Mock()

        with patch.dict("sys.modules", {"System": system, "System.Windows.Forms": forms}):
            desktop_native.observe_native_webview(SimpleNamespace(native=form), log)

        process_failed = failure_event.__iadd__.call_args.args[0]
        process_failed(core, SimpleNamespace(ProcessFailedKind="GpuProcessExited"))
        form.BeginInvoke.assert_not_called()

        for answer in ("no", "yes"):
            process_failed(core, SimpleNamespace(ProcessFailedKind="RenderProcessExited"))
            form.BeginInvoke.call_args.args[0]()
            self.assertEqual(core.Reload.call_count, int(answer == "yes"))

        process_failed(core, SimpleNamespace(ProcessFailedKind="BrowserProcessExited"))
        form.BeginInvoke.call_args.args[0]()
        core.Reload.assert_called_once_with()
        self.assertEqual(forms.MessageBox.Show.call_args.args[3], forms.MessageBoxButtons.OK)

    def test_native_webview_stops_request_interception_for_large_uploads(self):
        for failure in (None, RuntimeError("interop")):
            with self.subTest(failure=failure):
                remove_filter = Mock(side_effect=failure)
                failure_event = MagicMock()
                core = SimpleNamespace(ProcessFailed=failure_event, RemoveWebResourceRequestedFilter=remove_filter)
                control = SimpleNamespace(CoreWebView2=core, NavigationCompleted=MagicMock())
                system = ModuleType("System")
                system.Action = lambda callback: callback
                forms = ModuleType("System.Windows.Forms")
                forms.DialogResult = forms.MessageBox = forms.MessageBoxButtons = forms.MessageBoxIcon = None
                interop = ModuleType("Microsoft.Web.WebView2.Core")
                interop.CoreWebView2WebResourceContext = SimpleNamespace(All="all-contexts")
                log = Mock()
                modules = {"System": system, "System.Windows.Forms": forms, "Microsoft.Web.WebView2.Core": interop}

                with patch.dict("sys.modules", modules):
                    desktop_native.observe_native_webview(SimpleNamespace(native=SimpleNamespace(webview=control)), log)

                remove_filter.assert_called_once_with("*", "all-contexts")
                failure_event.__iadd__.assert_called_once()
                if failure is None:
                    log.info.assert_any_call("resource_interception_removed")
                    log.warning.assert_not_called()
                else:
                    log.warning.assert_called_once_with("resource_interception_kept type=%s", "RuntimeError")

    def test_titlebar_close_waits_for_the_app_confirmation(self):
        bridge = desktop_native.NativeWindowBridge()
        window = SimpleNamespace(
            events=SimpleNamespace(loaded=SimpleNamespace(is_set=lambda: True)),
            run_js=Mock(return_value=True),
            destroy=Mock(),
        )
        bridge._attach(window)
        with patch.object(desktop_native.threading, "Thread") as thread:
            self.assertIs(bridge._confirm_titlebar_close(), False)
            thread.call_args.kwargs["target"]()
        self.assertIn("AutoPostRequestShutdown()", window.run_js.call_args.args[0])
        window.destroy.assert_not_called()
        window.destroy.side_effect = lambda: self.assertIsNone(bridge._confirm_titlebar_close())
        self.assertEqual(bridge.request_close(), {"success": True})
        window.destroy.assert_called_once()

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
            ["central_accounts_admin_create_user", "central_accounts_admin_snapshot",
             "central_accounts_admin_update_role", "central_accounts_admin_update_status",
             "central_accounts_available", "central_accounts_change_password",
             "central_accounts_login",
             "central_accounts_logout",
             "central_accounts_register", "central_accounts_saved", "central_accounts_status",
             "central_accounts_switch", "central_accounts_use_saved",
             "central_support_diagnostics_preview", "central_support_request",
             "choose_whisper_model", "cloud_login", "cloud_login_available",
             "cloud_logout", "cloud_session_status", "open_video_folder",
             "request_close", "workspace_request"],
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
        # The current Native toolbar uses the OS close button; the optional
        # legacy shutdown handler must still close only its own attached window.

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
