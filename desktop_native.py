"""AutoPost Pro Windows native shell — unchanged HTML/CSS/JS in Edge WebView2.

Opt-in entrypoint, separate from the legacy browser-based EXE and QA server.
No dependency on a fixed TCP port, no external web browser, no installer and
no automatic publishing in the native BETA. GUI is never started on import.
"""
import ctypes
import hashlib
import json
import logging
import os
import sys
import threading
import time
import urllib.error
import urllib.request
from contextlib import contextmanager
from logging.handlers import RotatingFileHandler
from pathlib import Path

STARTUP_TIMEOUT_SECONDS = 25.0
SHUTDOWN_TIMEOUT_SECONDS = 8.0
_CONFLICT_PORTS = (8000, 8001)


@contextmanager
def native_webview_log(data_root):
    log = logging.getLogger("autopost.native.webview")
    log.setLevel(logging.INFO)
    log.propagate = False
    handler = None
    try:
        directory = Path(data_root) / "logs"
        directory.mkdir(parents=True, exist_ok=True)
        handler = RotatingFileHandler(directory / "native-webview.log", maxBytes=131072,
                                      backupCount=1, encoding="utf-8")
        handler.setFormatter(logging.Formatter("%(asctime)s %(message)s"))
        log.addHandler(handler)
    except OSError:
        pass  # Rendering must still work if local logging is unavailable.
    try:
        yield log
    finally:
        if handler is not None:
            log.removeHandler(handler)
            handler.close()


def observe_native_webview(window, log):
    """Attach on the WinForms UI thread, before the first navigation completes."""
    from System import Action
    from System.Windows.Forms import DialogResult, MessageBox, MessageBoxButtons, MessageBoxIcon

    form = window.native
    control = form.webview
    recovery_queued = False

    def process_failed(core, args):
        nonlocal recovery_queued
        kind = str(args.ProcessFailedKind)
        log.warning("process_failed kind=%s", kind)
        if recovery_queued or kind not in ("RenderProcessExited", "BrowserProcessExited"):
            return

        def offer_recovery():
            nonlocal recovery_queued
            try:
                if form.IsDisposed or not form.Visible:
                    return
                if kind == "BrowserProcessExited":
                    MessageBox.Show(form, "WebView2 đã thoát. Hãy đóng và mở lại AutoPost Pro.",
                                    "AutoPost Pro", MessageBoxButtons.OK, MessageBoxIcon.Warning)
                    return
                answer = MessageBox.Show(
                    form, "Giao diện đã ngừng hoạt động. Bạn có muốn tải lại? "
                    "Các chỉnh sửa chưa lưu có thể bị mất.",
                    "AutoPost Pro", MessageBoxButtons.YesNo, MessageBoxIcon.Warning,
                )
                if answer == DialogResult.Yes:
                    log.info("renderer_reload_requested")
                    core.Reload()
            except Exception as error:
                log.warning("recovery_failed type=%s", type(error).__name__)
            finally:
                recovery_queued = False

        try:
            # Defer the dialog until WebView2's event callback has returned.
            recovery_queued = True
            form.BeginInvoke(Action(offer_recovery))
        except Exception as error:
            recovery_queued = False
            log.warning("recovery_unavailable type=%s", type(error).__name__)

    def initialized(sender, args):
        if args is not None and not args.IsSuccess:
            log.warning("webview_initialization_failed")
            return
        core = sender.CoreWebView2
        core.ProcessFailed += process_failed
        log.info("webview_initialized")
        try:
            # pywebview intercepts every request, which makes WebView2 buffer POST bodies in
            # memory: a 700 MB video upload ran its browser process out of memory.
            # This handler subscribes after pywebview's, so its filter already exists here.
            from Microsoft.Web.WebView2.Core import CoreWebView2WebResourceContext
            core.RemoveWebResourceRequestedFilter("*", CoreWebView2WebResourceContext.All)
            log.info("resource_interception_removed")
        except Exception as error:
            log.warning("resource_interception_kept type=%s", type(error).__name__)

    def navigation_completed(_sender, args):
        if args.IsSuccess:
            log.info("navigation_completed")
        else:
            log.warning("navigation_failed status=%s", args.WebErrorStatus)

    control.NavigationCompleted += navigation_completed
    if control.CoreWebView2 is None:
        control.CoreWebView2InitializationCompleted += initialized
    else:
        initialized(control, None)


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
        self._cloud = None
        self._central_accounts = None
        self._central_account_id = None
        self._diagnostic_preview = None
        self._central_session_lock = threading.RLock()

    def _central_session_store(self):
        from core.runtime_paths import data_path
        from core.auth.native_token_store import NativeTokenStore
        return NativeTokenStore(data_path("auth", "central"), filename="session.dpapi")

    def _new_central_client(self):
        from core.auth.central_client import CentralAccountsClient
        return CentralAccountsClient(session_store=self._central_session_store())

    def _central_account_store(self):
        from core.auth.central_account_store import CentralAccountStore
        return CentralAccountStore(self._central_session_store().directory)

    def _clear_central_session(self):
        try:
            if self._central_accounts is not None:
                self._central_accounts.clear_saved_session()
            store = self._central_account_store()
            account_id = store.load()["active"]
            if account_id:
                store.session(account_id).clear()
            self._central_session_store().clear()
            self._central_account_id = None
            return True
        except Exception:
            return False

    def central_accounts_available(self):
        """Remote credentials never grant local automation privileges."""
        return {"enabled": os.environ.get("AUTOPOST_CENTRAL_ACCOUNTS_ENABLED") == "1"}

    def central_accounts_login(self, email, password):
        with self._central_session_lock:
            return self._login_central(email, password)

    def central_accounts_switch(self, email, password):
        with self._central_session_lock:
            return self._login_central(email, password)

    def central_accounts_saved(self):
        with self._central_session_lock:
            if not self.central_accounts_available()["enabled"]:
                return {"success": False, "items": []}
            try:
                accounts = self._central_account_store().load()["accounts"]
                return {"success": True, "items": [
                    {"id": account_id, "email": email, "active": account_id == self._central_account_id}
                    for account_id, email in accounts.items()
                ]}
            except Exception:
                return {"success": False, "items": []}

    def central_accounts_use_saved(self, account_id):
        with self._central_session_lock:
            if not self.central_accounts_available()["enabled"] or not isinstance(account_id, str):
                return {"success": False, "error": "Tài khoản không khả dụng."}
            from core.auth.central_client import AccountAPIError
            reauth = {"success": False, "reauthentication_required": True}
            try:
                store = self._central_account_store()
                if account_id not in store.load()["accounts"]:
                    return {"success": False, "error": "Tài khoản không có trong danh sách đã lưu."}
                client = self._new_central_client()
                client.session_store = store.session(account_id)
                if not client.restore_session():
                    return reauth
                try:
                    session = client.session()
                except AccountAPIError as error:
                    if error.status not in {401, 403}:
                        raise
                    session = {}
                user = self._verified_central_user(session, account_id)
                if user is None:
                    client.clear_saved_session()
                    return reauth
                return self._activate_central_session(client, user)
            except Exception:
                return {"success": False, "error": "Chưa xác minh được tài khoản đã lưu. Hãy thử lại."}

    def _login_central(self, email, password):
        if not self.central_accounts_available()["enabled"]:
            return {"success": False, "error": "Đăng nhập tập trung chưa được bật."}
        if not isinstance(email, str) or not isinstance(password, str):
            return {"success": False, "error": "Thông tin đăng nhập không hợp lệ."}
        from core.auth.central_client import AccountAPIError
        try:
            client = self._new_central_client()
            result = client.login(email, password)
            return self._accept_central_session(client, result)
        except AccountAPIError as error:
            return {"success": False, "error": "Sai tài khoản hoặc mật khẩu." if error.status == 401
                    else "Tạm giới hạn đăng nhập." if error.status == 429 else "Dịch vụ đăng nhập chưa sẵn sàng."}
        except (OSError, ValueError, TimeoutError):
            return {"success": False, "error": "Không thể kết nối máy chủ xác thực."}

    @staticmethod
    def _verified_central_user(session, expected_id=None):
        if not isinstance(session, dict) or session.get("authenticated") is not True:
            return None
        user = session.get("user")
        if (isinstance(user, dict) and isinstance(user.get("id"), str) and user["id"]
                and (expected_id is None or user["id"] == expected_id)
                and user.get("role") in {"ADMIN", "SUPPORT", "USER"}):
            return user
        return None

    def _accept_central_session(self, client, result):
        if not isinstance(result, dict) or not result.get("success") or not isinstance(result.get("user"), dict):
            return {"success": False, "error": "Không thể xác thực tài khoản."}
        user = result["user"]
        verified = self._verified_central_user(client.session(), user.get("id"))
        if not user.get("id") or verified is None or verified["role"] != user.get("role"):
            return {"success": False, "error": "Không xác minh được phiên đăng nhập Internet."}
        return self._activate_central_session(client, verified)

    def _activate_central_session(self, client, user):
        try:
            store = self._central_account_store()
            state = store.load()
            client.session_store = store.session(user["id"])
            remembered = client.remember_session() is True
            if not remembered:
                # After a manual login, an older cookie for the same user must not
                # become the active session when the new session cannot be saved.
                client.session_store.clear()
            email = user.get("email") or ""
            store.record(state, user["id"], email)
        except Exception:
            return {"success": False, "error": "Không thể cập nhật phiên đã lưu trên máy. Hãy thử lại."}
        try:
            self._central_session_store().clear()
        except Exception:
            pass  # The account index takes precedence over the legacy file.
        self._central_accounts = client
        self._central_account_id = user["id"]
        self._diagnostic_preview = None
        return {"success": True, "email": email,
                "id":user["id"], "role": user.get("role", ""), "remembered":remembered, "local_authorized": False}

    def central_accounts_register(self, email, password, full_name):
        with self._central_session_lock:
            return self._register_central(email, password, full_name)

    def _register_central(self, email, password, full_name):
        if not self.central_accounts_available()["enabled"]:
            return {"success": False, "error": "Đăng ký tài khoản Internet chưa được bật."}
        if (not isinstance(email, str) or not 3 <= len(email.strip()) <= 255
                or not isinstance(password, str) or not 10 <= len(password) <= 256
                or not isinstance(full_name, str) or len(full_name) > 255):
            return {"success": False, "error": "Email, mật khẩu hoặc họ tên không hợp lệ."}
        from core.auth.central_client import AccountAPIError
        try:
            client = self._new_central_client()
            result = client.register(email.strip(), password, full_name.strip() or None)
            return self._accept_central_session(client, result)
        except AccountAPIError as error:
            return {"success": False, "error": "Không thể đăng ký tài khoản. Kiểm tra email đã sử dụng." if error.status == 400
                    else "Tạm giới hạn đăng ký." if error.status == 429
                    else "Dịch vụ đăng ký chưa sẵn sàng."}
        except (OSError, ValueError, TimeoutError):
            return {"success": False, "error": "Không thể kết nối máy chủ xác thực."}

    def central_accounts_change_password(self, current_password, new_password):
        with self._central_session_lock:
            return self._change_central_password(current_password, new_password)

    def _change_central_password(self, current_password, new_password):
        if not self.central_accounts_available()["enabled"]:
            return {"success": False, "error": "Tài khoản AutoPost Pro chưa được bật."}
        if (not isinstance(current_password, str) or not 1 <= len(current_password) <= 256
                or not isinstance(new_password, str) or not 10 <= len(new_password) <= 256):
            return {"success": False, "error": "Mật khẩu mới phải có từ 10 đến 256 ký tự."}
        if current_password == new_password:
            return {"success": False, "error": "Mật khẩu mới phải khác mật khẩu hiện tại."}
        client = self._central_accounts
        if client is None:
            return {"success": False, "error": "Phiên đăng nhập đã hết. Hãy đăng nhập lại."}
        from core.auth.central_client import AccountAPIError
        try:
            result = client.change_password(current_password, new_password)
        except AccountAPIError as error:
            if error.status == 401:
                self._central_accounts = None
                self._diagnostic_preview = None
                self._clear_central_session()
                return {"success": False, "signed_out": True,
                        "error": "Phiên đăng nhập đã hết. Hãy đăng nhập lại."}
            return {"success": False, "error":
                    "Mật khẩu hiện tại không đúng hoặc mật khẩu mới trùng mật khẩu cũ." if error.status == 400
                    else "Mật khẩu mới phải có từ 10 đến 256 ký tự." if error.status == 422
                    else "Tạm giới hạn thao tác. Hãy thử lại sau." if error.status == 429
                    else "Dịch vụ tài khoản chưa sẵn sàng."}
        except (OSError, ValueError, TimeoutError):
            return {"success": False, "error": "Không thể kết nối máy chủ xác thực."}
        if not isinstance(result, dict) or not result.get("success"):
            return {"success": False, "error": "Máy chủ không xác nhận đổi mật khẩu."}
        # The server ended the session; sign out locally so the new password is used next time.
        self._central_accounts = None
        self._diagnostic_preview = None
        self._clear_central_session()
        return {"success": True, "reauthentication_required": True}

    def central_accounts_status(self):
        with self._central_session_lock:
            return self._central_status()

    def _central_status(self):
        if not self.central_accounts_available()["enabled"]:
            return {"authenticated": False, "local_authorized": False}
        client = self._central_accounts
        expected_id = self._central_account_id
        legacy = False
        try:
            if client is None:
                store = self._central_account_store()
                expected_id = store.load()["active"]
                client = self._new_central_client()
                legacy = expected_id is None
                if not legacy:
                    client.session_store = store.session(expected_id)
                if client.restore_session() is not True:
                    return {"authenticated": False, "local_authorized": False}
            user = self._verified_central_user(client.session(), expected_id)
            if user is not None:
                if legacy:
                    result = self._activate_central_session(client, user)
                    if not result["success"]:
                        return {"authenticated": False, "local_authorized": False,
                                "retry": True, "error": result["error"]}
                    return {**result, "authenticated": True}
                self._central_accounts = client
                self._central_account_id = user["id"]
                remembered = client.remember_session() is True
                return {"authenticated": True, "email": user.get("email", ""),
                        "id":user["id"], "role": user.get("role", ""), "remembered":remembered, "local_authorized": False}
        except Exception as error:
            from core.auth.central_client import AccountAPIError
            if isinstance(error, AccountAPIError) and error.status in {401,403} and client is not None:
                try:
                    client.clear_saved_session()
                except Exception:
                    pass
                self._central_accounts = None
                self._central_account_id = None
                return {"authenticated": False, "local_authorized": False}
            return {"authenticated": False, "local_authorized": False, "retry": True,
                    "error":"Chưa kết nối được máy chủ để xác minh phiên đã lưu. Hãy thử lại khi có mạng."}
        try:
            client.clear_saved_session()
        except Exception:
            pass
        self._central_accounts = None
        self._central_account_id = None
        return {"authenticated": False, "local_authorized": False}

    def _verified_central_admin(self):
        """Check fresh remote session before any admin action, never Local RBAC."""
        if not self.central_accounts_available()["enabled"]:
            return None
        client = self._central_accounts
        if client is None:
            return None
        try:
            session = client.session()
            user = session.get("user") or {}
            if session.get("authenticated") and user.get("role") == "ADMIN":
                return client
        except Exception:
            # Preserve no sensitive error details; session may have expired.
            return None
        return None

    def workspace_request(self, action, payload=None):
        """Owner identity comes from the central session, never from JavaScript payload."""
        from core.auth.central_client import AccountAPIError

        expired = {"success": False, "code": "session_required",
                   "error": "Phiên AutoPost đã hết hoặc bị thu hồi. Đăng nhập lại để tiếp tục lưu."}
        unavailable = {"success": False, "code": "session_unavailable",
                       "error": "Chưa xác minh được phiên AutoPost với máy chủ. Kiểm tra kết nối rồi thử lại."}
        with self._central_session_lock:
            client = self._central_accounts
            if not self.central_accounts_available()["enabled"] or client is None:
                return expired
            try:
                session = client.session()
            except AccountAPIError as error:
                if error.status != 401:
                    return unavailable
                session = {"authenticated": False}
            except (OSError, ValueError):
                return unavailable
            if not isinstance(session, dict) or not isinstance(session.get("authenticated"), bool):
                return unavailable
            if not session["authenticated"]:
                self._clear_central_session()
                self._central_accounts = None
                self._diagnostic_preview = None
                return expired
            user = session.get("user")
            if not isinstance(user, dict) or not user.get("id"):
                return unavailable
            if user.get("role") != "USER":
                return {"success": False, "code": "workspace_role",
                        "error": "Vai trò hiện tại không có quyền quản lý lô đăng.",
                        "account": {"id": user["id"], "role": user.get("role"), "email": user.get("email", "")}}
        try:
            if not isinstance(payload,dict):payload={}
            if action == "start":
                # Real posting needs a build that allows it and the user's own switch.
                from core import live_publishing
                live_publishing.require("central:"+str(user["id"]))
            from core.workspace_router import command
            return {"success":True,**command("central:"+str(user["id"]),action,payload)}
        except (ValueError,TypeError,KeyError) as error:
            return {"success":False,"error":str(error)}
        except Exception:
            return {"success":False,"error":"Không hoàn tất thao tác. Kiểm tra phiên hoặc kết nối và thử lại."}

    def central_support_request(self, action, payload=None):
        """Strictly scoped support API bridge; no Local auth or publishing rights."""
        if not self.central_accounts_available()["enabled"]:
            return {"success": False, "error": "Đăng nhập Internet chưa được bật."}
        client = self._central_accounts
        if client is None or not isinstance(payload, dict):
            return {"success": False, "error": "Vui lòng đăng nhập Internet."}
        try:
            import uuid
            session = client.session()
            principal = session.get("user") or {}
            role = principal.get("role")
            if not session.get("authenticated") or role not in {"USER", "SUPPORT", "ADMIN"}:
                return {"success": False, "error": "Phiên Internet hết hạn hoặc không hợp lệ."}
            ticket_id = payload.get("ticket_id")
            if action in {"detail", "reply", "status", "assign", "escalate", "takeover", "reopen"}:
                ticket_id = str(uuid.UUID(ticket_id)) if isinstance(ticket_id, str) else None
                if not ticket_id:
                    raise ValueError("Invalid ticket ID")
            if action == "list":
                return {"success": True, "role": role, "tickets": client.support_tickets()}
            if action == "detail":
                return {"success": True, "ticket": client.support_ticket(ticket_id)}
            if action == "staff":
                if role not in {"SUPPORT", "ADMIN"}:
                    raise PermissionError("Not a support staff account")
                return {"success": True, "items": client.support_staff()}
            if action == "takeover":
                if role != "ADMIN": raise PermissionError("ADMIN required")
                return {"success":True,"ticket":client.support_takeover(ticket_id)}
            if action == "reopen":
                raise ValueError('Không mở lại ticket. Hãy tạo yêu cầu mới.')
            if action in {"create", "incident"}:
                if (action == "create" and role != "USER") or (action == "incident" and role not in {"SUPPORT","ADMIN"}):
                    raise PermissionError("Ticket source does not match role")
                subject, description = payload.get("subject"), payload.get("description")
                category, priority = payload.get("category"), payload.get("priority")
                if (not isinstance(subject, str) or not 3 <= len(subject.strip()) <= 255
                        or not isinstance(description, str) or not 1 <= len(description.strip()) <= 12000
                        or category not in {"GENERAL_HELP", "ACCOUNT_SESSION", "AI_GENERATION", "SCHEDULER", "PUBLISHING", "PLATFORM_UI_CHANGED", "SELECTOR_FAILURE", "SYSTEM_LOGIC", "PERFORMANCE", "OTHER"}
                        or priority not in {"LOW", "NORMAL", "HIGH", "URGENT"}):
                    raise ValueError("Invalid support ticket")
                if action == "incident":
                    return {"success":True,"ticket":client.support_incident(subject.strip(),category,priority,description.strip())}
                diagnostic_context = {}
                token = payload.get("diagnostics_token")
                if token is not None:
                    snapshot = self._diagnostic_preview
                    self._diagnostic_preview = None  # One-use, no stale reuse.
                    if (not isinstance(token, str) or snapshot is None
                            or token != snapshot["token"]
                            or session["user"].get("id") != snapshot["user_id"]
                            or time.monotonic() - snapshot["created"] > 600):
                        raise ValueError("Invalid or expired diagnostics preview")
                    diagnostic_context = snapshot["context"]
                return {"success": True, "ticket": client.support_create(
                    subject.strip(), category, priority, description.strip(),
                    diagnostic_context=diagnostic_context)}
            if action == "reply":
                body = payload.get("body")
                visibility = payload.get("visibility", "CUSTOMER")
                if (not isinstance(body, str) or not 1 <= len(body.strip()) <= 12000
                        or visibility not in {"CUSTOMER", "INTERNAL"}):
                    raise ValueError("Invalid reply")
                if visibility == "INTERNAL" and role == "USER":
                    raise PermissionError("No internal notes for users")
                return {"success": True, "ticket": client.support_reply(ticket_id, body.strip(), visibility)}
            if action == "status":
                status = payload.get("status")
                allowed = (set() if role == "USER" else
                           {"IN_PROGRESS", "WAITING_USER", "VERIFYING", "RESOLVED", "CLOSED"} if role == "SUPPORT" else
                           {"FIX_IN_PROGRESS", "FIX_READY", "RESOLVED", "CLOSED"})
                if status not in allowed:
                    raise ValueError("Invalid status for account role")
                return {"success": True, "ticket": client.support_status(ticket_id, status)}
            if action == "assign":
                if role not in {"SUPPORT", "ADMIN"}:
                    raise PermissionError("Not staff")
                assignee = payload.get("user_id")
                if assignee is not None and not isinstance(assignee, str):
                    raise ValueError("Invalid assignee")
                return {"success": True, "ticket": client.support_assign(ticket_id, assignee)}
            if action == "escalate":
                if role not in {"SUPPORT", "ADMIN"}:
                    raise PermissionError("Not staff")
                note = payload.get("note", "")
                if not isinstance(note, str) or len(note) > 12000:
                    raise ValueError("Invalid note")
                return {"success": True, "ticket": client.support_escalate(ticket_id, note.strip())}
            raise ValueError("Unsupported support action")
        except (ValueError, TypeError, PermissionError):
            return {"success": False, "error": "Thao tác không hợp lệ hoặc không đủ quyền."}
        except Exception:
            return {"success": False, "error": "Yêu cầu CSKH thất bại. Vui lòng thử lại."}

    def central_support_diagnostics_preview(self, recent_errors=None):
        """Prepare a single-use, owner-previewed safe snapshot; no upload occurs."""
        if not self.central_accounts_available()["enabled"] or self._central_accounts is None:
            return {"success": False, "error": "Vui lòng đăng nhập AutoPost Pro."}
        try:
            import secrets
            from core.support.client_diagnostics import capture_native_diagnostics
            session = self._central_accounts.session()
            user = session.get("user") or {}
            if (not session.get("authenticated") or not isinstance(user.get("id"), str)
                    or user.get("role") not in {"USER", "SUPPORT", "ADMIN"}):
                return {"success": False, "error": "Phiên đăng nhập đã hết hạn."}
            context = capture_native_diagnostics(recent_errors)
            token = secrets.token_urlsafe(24)
            self._diagnostic_preview = {
                "token": token, "user_id": user["id"],
                "created": time.monotonic(), "context": context,
            }
            return {"success": True, "diagnostics_token": token, "diagnostic_context": context}
        except Exception:
            self._diagnostic_preview = None
            return {"success": False, "error": "Không thể thu thập dữ liệu chẩn đoán an toàn."}

    def central_accounts_admin_snapshot(self):
        client = self._verified_central_admin()
        if client is None:
            return {"success": False, "error": "Cần đăng nhập Internet với quyền ADMIN."}
        try:
            data = client.admin_snapshot()
            return {"success": True, **data}
        except Exception:
            return {"success": False, "error": "Không tải được dữ liệu quản trị từ server."}

    def central_accounts_admin_create_user(self, email, password, full_name, role):
        client = self._verified_central_admin()
        if client is None:
            return {"success": False, "error": "Không có phiên quản trị Internet hợp lệ."}
        if (not isinstance(email, str) or not isinstance(password, str)
                or not isinstance(full_name, str) or not isinstance(role, str)
                or role not in {"USER", "SUPPORT", "ADMIN"}
                or len(email) > 254 or len(password) < 10 or len(password) > 1024
                or len(full_name) > 255):
            return {"success": False, "error": "Thông tin tài khoản không hợp lệ."}
        try:
            client.admin_create_user(email.strip(), password, full_name.strip() or None, role)
            return {"success": True}
        except Exception:
            return {"success": False, "error": "Không thể tạo tài khoản. Kiểm tra dữ liệu hoặc quyền."}

    def central_accounts_admin_update_role(self, user_id, role):
        client = self._verified_central_admin()
        if client is None:
            return {"success": False, "error": "Không có phiên quản trị Internet hợp lệ."}
        if (not isinstance(user_id, str) or not isinstance(role, str)
                or role not in {"USER", "SUPPORT", "ADMIN"}):
            return {"success": False, "error": "Thông tin thay đổi không hợp lệ."}
        try:
            client.admin_update_role(user_id, role)
            return {"success": True}
        except Exception:
            return {"success": False, "error": "Không thể cập nhật vai trò tài khoản."}

    def central_accounts_admin_update_status(self, user_id, is_active):
        client = self._verified_central_admin()
        if client is None:
            return {"success": False, "error": "Không có phiên quản trị Internet hợp lệ."}
        if not isinstance(user_id, str) or not isinstance(is_active, bool):
            return {"success": False, "error": "Thông tin thay đổi không hợp lệ."}
        try:
            client.admin_update_status(user_id, is_active)
            return {"success": True}
        except Exception:
            return {"success": False, "error": "Không thể thay đổi trạng thái tài khoản."}

    def central_accounts_logout(self):
        with self._central_session_lock:
            return self._logout_central()

    def _logout_central(self):
        if not self._clear_central_session():
            return {"success":False,"error":"Chưa xóa được phiên đã lưu trên máy. Hãy thử đăng xuất lại."}
        client = self._central_accounts
        self._central_accounts = None
        self._diagnostic_preview = None
        if client is None:
            return {"success": True}
        try:
            client.logout()
        except Exception:
            pass
        return {"success": True}

    def cloud_login_available(self):
        """UI discovery is read-only and disabled unless explicitly opted in."""
        enabled = os.environ.get("AUTOPOST_NATIVE_CLOUD_LOGIN_ENABLED") == "1"
        url = os.environ.get("AUTOPOST_CLOUD_AUTH_URL", "")
        if not enabled or not url:
            return {"enabled": False}
        try:
            from core.auth.native_cloud_client import validate_cloud_base
            validate_cloud_base(url)
        except (ValueError, RuntimeError):
            return {"enabled": False}
        return {"enabled": True}

    def cloud_session_status(self):
        """Cloud identity alone never grants local RBAC or offline permissions."""
        cloud = self._cloud
        return {"cloud_authenticated": bool(cloud and cloud.access_token),
                "local_authorized": False, "offline_authorized": False}

    def cloud_login(self):
        if not self.cloud_login_available()["enabled"]:
            return {"success": False, "error": "Cloud Login chưa được bật."}
        cloud = None
        try:
            from core.auth.native_cloud_session import NativeCloudSession
            from core.auth.native_token_store import NativeTokenStore
            from core.runtime_paths import APP_DATA_ROOT
            import uuid
            cloud = NativeCloudSession(
                os.environ["AUTOPOST_CLOUD_AUTH_URL"],
                str(uuid.uuid5(uuid.NAMESPACE_URL, str(Path(APP_DATA_ROOT).resolve()))),
                NativeTokenStore(Path(APP_DATA_ROOT) / "cloud_auth"),
            )
            cloud.login()
            cloud.verify_identity()
            self._cloud = cloud
            return {"success": True,
                    "message": "Đã xác thực Cloud; quyền ứng dụng chưa được cấp.",
                    "local_authorized": False, "offline_authorized": False}
        except Exception:
            if cloud is not None:
                try:
                    cloud.logout_local()
                except Exception:
                    pass
            return {"success": False, "error": "Không thể xác thực Cloud. Kiểm tra kết nối và cấu hình."}

    def cloud_logout(self):
        cloud = self._cloud
        self._cloud = None
        if cloud is None:
            return {"success": False, "remote_revoked": False}
        try:
            revoked = cloud.logout()
            return {"success": True, "remote_revoked": revoked}
        except Exception:
            return {"success": False, "remote_revoked": False}

    def _attach(self, window, base_url=None):
        self._window = window
        self._close_confirmed = False

    def _confirm_titlebar_close(self):
        window = self._window
        if self._close_confirmed or window is None or not window.events.loaded.is_set():
            return

        def ask():
            try:
                handled = window.run_js(
                    "typeof window.AutoPostRequestShutdown === 'function' && "
                    "(window.AutoPostRequestShutdown(), true)"
                )
                if not handled:
                    self.request_close()
            except Exception:
                self.request_close()

        threading.Thread(target=ask, name="autopost-close-confirm", daemon=True).start()
        return False

    def _detach(self):
        self._window = None

    def request_close(self):
        """Invoked by pywebview's JS bridge after the UI confirmation."""
        window = self._window
        if window is None:
            return {"success": False}
        # This closes only the window owned by this native process. The
        # run_native_shell finally block then stops only its Uvicorn server.
        self._close_confirmed = True
        try:
            window.destroy()
        finally:
            self._close_confirmed = False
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

    def choose_whisper_model(self):
        """Select a local GGML .bin file using the native file dialog; no copy/import."""
        window = self._window
        if window is None:
            return {"success": False, "error": "Native window unavailable."}
        try:
            import webview
            selected = window.create_file_dialog(
                webview.OPEN_DIALOG, allow_multiple=False,
                file_types=("Whisper GGML model (*.bin)",),
            )
            return {"success": True, "path": str(selected[0]) if selected else ""}
        except (OSError, ValueError, RuntimeError):
            return {"success": False, "error": "Không thể mở hộp thoại chọn model."}


def run_native_shell():
    if not sys.platform.startswith("win"):
        raise RuntimeError("Native Beta supports Windows 10/11 only.")
    prepare_native_environment(full=os.environ.get("AUTOPOST_NATIVE_PREVIEW") != "1")

    # Lazy imports keep unit tests and existing browser/QA execution unchanged.
    import uvicorn
    import webview
    from core.runtime_paths import APP_DATA_ROOT
    import main

    with single_native_instance(APP_DATA_ROOT), native_webview_log(APP_DATA_ROOT) as webview_log:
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
                url=url + "/" + ("?native_central=1" if os.environ.get("AUTOPOST_CENTRAL_ACCOUNTS_ENABLED") == "1" else ""),
                js_api=bridge,
                width=1400, height=900,
                min_size=(980, 660),
                resizable=True,
                frameless=False,
                background_color="#0d1117",
            )
            bridge._attach(window, base_url=url)
            main.app.state.native_close_window = bridge.request_close
            storage_dir = str(Path(APP_DATA_ROOT) / "webview")

            def observe_webview():
                try:
                    observe_native_webview(window, webview_log)
                except Exception as error:
                    webview_log.warning("diagnostics_unavailable type=%s", type(error).__name__)

            window.events.before_show += observe_webview
            window.events.closing += bridge._confirm_titlebar_close
            webview_log.info("window_start disable_gpu_requested=%s",
                             "--disable-gpu" in os.environ.get("WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS", "").split())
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
    prepare_native_environment(full=os.environ.get("AUTOPOST_NATIVE_PREVIEW") != "1")
    from core.runtime_paths import is_frozen, resource_path, APP_DATA_ROOT
    if not is_frozen():
        raise RuntimeError("Native frozen smoke must use a packaged EXE.")
    import webview
    import main
    required = (
        resource_path("web", "index.html"),
        resource_path("web", "script.js"),
        resource_path("web", "style.css"),
        resource_path("web", "minimal.css"),
        resource_path("web", "publishing_workflow.js"),
        resource_path("web", "upload_flow_map.js"),
        resource_path("web", "native_support_portal.js"),
        resource_path("web", "native_admin_portal.js"),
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
    import av
    from zoneinfo import ZoneInfo
    from core import workspace_router
    from core.video_compatibility import inspect_video, assess, POLICY_VERSION
    ZoneInfo("Asia/Ho_Chi_Minh")
    fixture = APP_DATA_ROOT / "logs" / "native-smoke-video.mp4"
    fixture.parent.mkdir(parents=True, exist_ok=True)
    with av.open(str(fixture), "w") as output:
        stream = output.add_stream("mpeg4", rate=24)
        stream.width, stream.height, stream.pix_fmt = 320, 180, "yuv420p"
        for _ in range(24):
            frame = av.VideoFrame(320, 180, "yuv420p")
            for plane in frame.planes:
                plane.update(bytes(plane.buffer_size))
            for packet in stream.encode(frame):
                output.mux(packet)
        for packet in stream.encode():
            output.mux(packet)
    metadata = inspect_video(fixture)
    if metadata.get("status") != "ready" or metadata.get("orientation") != "horizontal":
        raise RuntimeError("Packaged media reader failed its isolated fixture.")
    if assess(metadata, "youtube", "youtube_shorts")["status"] != "blocked":
        raise RuntimeError("Packaged compatibility rules failed.")
    if not workspace_router.router or main.Config.PUBLISH_EXECUTION_ENABLED or main.Config.PUBLISH_RUNTIME_ENABLED:
        raise RuntimeError("Packaged workspace/preview configuration failed.")
    (fixture.parent / "native_frozen_smoke.json").write_text(json.dumps({
        "result": "PASS", "frozen": True, "policy_version": POLICY_VERSION,
        "media": metadata, "publishing_enabled": False,
        "resources": [Path(item).name for item in required],
    }, ensure_ascii=False, indent=2), encoding="utf-8")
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
