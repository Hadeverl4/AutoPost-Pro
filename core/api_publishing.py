"""Official API publishing: YouTube Data API v3 and Facebook Page Reels (Graph API).

Works with apps in Google "Testing" / Meta "Development" mode for the user's own channels and
Pages, so no business verification is needed. Client secrets, refresh tokens and Page tokens are
encrypted with Windows DPAPI and never returned to the UI. Browser automation stays the fallback
for accounts that are not connected through an API.
"""
import base64
import hashlib
import json
import os
import re
import secrets
import threading
import time
import uuid
import webbrowser
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlparse

GRAPH_VERSION = "v27.0"
GRAPH = f"https://graph.facebook.com/{GRAPH_VERSION}"
RUPLOAD = f"https://rupload.facebook.com/video-upload/{GRAPH_VERSION}"
GOOGLE_AUTH = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN = "https://oauth2.googleapis.com/token"
YOUTUBE_API = "https://www.googleapis.com/youtube/v3"
YOUTUBE_UPLOAD = "https://www.googleapis.com/upload/youtube/v3/videos"
YOUTUBE_SCOPES = ("https://www.googleapis.com/auth/youtube.upload", "https://www.googleapis.com/auth/youtube.readonly")
CHUNK_SIZE = 8 * 1024 * 1024
AUTH_TIMEOUT = 300
REQUEST_TIMEOUT = (30, 120)
UPLOAD_TIMEOUT = (30, 900)

_lock = threading.RLock()
_access_cache = {}      # (owner, account_id) -> (access_token, expires_monotonic)
_pending_pages = {}     # owner -> (expires_monotonic, {page_id: {"name", "token"}})


class ApiError(ValueError):
    """A user-facing message; never contains a secret.

    kind tells the publishing gateway what to do next: "retry" (temporary),
    "auth" (reconnect the account), "quota" (platform limit reached) or "failed".
    """

    def __init__(self, message, kind="failed"):
        super().__init__(message)
        self.kind = kind


# ---------------------------------------------------------------- transport and storage

def _request(method, url, **kwargs):
    import requests
    kwargs.setdefault("timeout", REQUEST_TIMEOUT)
    try:
        return requests.request(method, url, **kwargs)
    except requests.RequestException as error:
        raise ApiError("Không kết nối được máy chủ API. Kiểm tra mạng rồi thử lại.", "retry") from error


def _json(response):
    try:
        value = response.json()
    except ValueError:
        return {}
    return value if isinstance(value, dict) else {}


def _protect(text):
    from core.auth.native_dpapi import encrypt_token
    return base64.b64encode(encrypt_token(text)).decode("ascii")


def _reveal(value):
    from core.auth.native_dpapi import decrypt_token
    return decrypt_token(base64.b64decode(value))


def _path(owner):
    from core.runtime_paths import data_path
    return Path(data_path("api_connections")) / (hashlib.sha256(str(owner).encode()).hexdigest() + ".json")


def _load(owner):
    try:
        data = json.loads(_path(owner).read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {"accounts": {}}
    if not isinstance(data, dict):
        raise ApiError("Kho kết nối API không hợp lệ.")
    data.setdefault("accounts", {})
    return data


def _save(owner, data):
    path = _path(owner)
    path.parent.mkdir(parents=True, exist_ok=True)
    staging = path.with_name(f"{path.stem}.{uuid.uuid4().hex}.tmp")
    staging.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    os.replace(staging, path)


def status(owner):
    """What the UI may know: configured or not, and which accounts use an API. No secrets."""
    with _lock:
        data = _load(owner)
    youtube, facebook = data.get("youtube_client") or {}, data.get("facebook_app") or {}
    return {
        "youtube_client": bool(youtube), "youtube_client_id": youtube.get("client_id", ""),
        "facebook_app": bool(facebook), "facebook_app_id": facebook.get("app_id", ""),
        "accounts": {key: {"platform": value.get("platform"), "target_name": value.get("title", ""),
                           "connected_at": value.get("connected_at", "")}
                     for key, value in data["accounts"].items()},
    }


def save_youtube_client(owner, client_id, client_secret):
    client_id = (client_id or "").strip() if isinstance(client_id, str) else ""
    client_secret = (client_secret or "").strip() if isinstance(client_secret, str) else ""
    if not re.fullmatch(r"[\w.-]{8,200}\.apps\.googleusercontent\.com", client_id):
        raise ApiError("Client ID phải có dạng ….apps.googleusercontent.com (loại ứng dụng Desktop).")
    if not 8 <= len(client_secret) <= 200:
        raise ApiError("Client secret không hợp lệ.")
    with _lock:
        data = _load(owner)
        data["youtube_client"] = {"client_id": client_id, "client_secret": _protect(client_secret)}
        _save(owner, data)
    return status(owner)


def save_facebook_app(owner, app_id, app_secret):
    app_id = (app_id or "").strip() if isinstance(app_id, str) else ""
    app_secret = (app_secret or "").strip() if isinstance(app_secret, str) else ""
    if not re.fullmatch(r"\d{6,25}", app_id):
        raise ApiError("App ID chỉ gồm chữ số.")
    if not re.fullmatch(r"[0-9a-fA-F]{16,64}", app_secret):
        raise ApiError("App secret không hợp lệ.")
    with _lock:
        data = _load(owner)
        data["facebook_app"] = {"app_id": app_id, "app_secret": _protect(app_secret)}
        _save(owner, data)
    return status(owner)


def forget_account(owner, account_id):
    with _lock:
        data = _load(owner)
        if data["accounts"].pop(account_id, None) is not None:
            _save(owner, data)
        _access_cache.pop((str(owner), account_id), None)


def _account(owner, account_id, platform):
    with _lock:
        entry = _load(owner)["accounts"].get(account_id)
    if not entry or entry.get("platform") != platform:
        raise ApiError("Tài khoản chưa kết nối API. Hãy kết nối lại trong phần tài khoản.", "auth")
    return entry


def _publish_time(scheduled_for):
    if not scheduled_for:
        return None
    moment = datetime.fromisoformat(scheduled_for)
    if moment.tzinfo is None:
        raise ApiError("Giờ đăng thiếu múi giờ.")
    return moment.astimezone(timezone.utc)


# ---------------------------------------------------------------- YouTube

def _google_error(response, fallback, kind="failed"):
    error = _json(response).get("error")
    reason = ""
    if isinstance(error, dict):
        reason = next((item.get("reason", "") for item in error.get("errors", []) if isinstance(item, dict)), "")
        reason = reason or error.get("status", "")
    elif isinstance(error, str):
        reason = error
    messages = {
        "quotaExceeded": "Đã hết hạn mức YouTube API hôm nay. Thử lại sau khi hạn mức được làm mới.",
        "uploadLimitExceeded": "Kênh đã chạm giới hạn tải lên của YouTube. Thử lại sau.",
        "youtubeSignupRequired": "Tài khoản Google này chưa có kênh YouTube.",
        "invalid_grant": "Quyền YouTube đã hết hạn hoặc bị thu hồi (ứng dụng chế độ Testing cấp quyền 7 ngày). Hãy Kết nối lại.",
        "forbidden": "YouTube từ chối thao tác này với kênh đã kết nối.",
    }
    kinds = {"quotaExceeded": "quota", "uploadLimitExceeded": "quota", "invalid_grant": "auth"}
    if reason in kinds:
        kind = kinds[reason]
    elif response.status_code >= 500 or response.status_code == 429:
        kind = "retry"
    elif response.status_code == 401:
        kind = "auth"
    return ApiError(messages.get(reason, fallback), kind)


def youtube_authorize(owner, open_browser=webbrowser.open, timeout=AUTH_TIMEOUT):
    """Desktop OAuth with loopback redirect and PKCE, in the user's own default browser."""
    with _lock:
        client = _load(owner).get("youtube_client")
    if not client:
        raise ApiError("Hãy lưu Client ID và Client secret của ứng dụng Google trước.")
    verifier = secrets.token_urlsafe(64)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    state, result = secrets.token_urlsafe(24), {}

    class Callback(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):
            query = parse_qs(urlparse(self.path).query)
            if urlparse(self.path).path != "/" or not query:
                self.send_response(404)
                self.end_headers()
                return
            result.update({key: values[0] for key, values in query.items()})
            ok = result.get("state") == state and "code" in result
            body = ("Đã cấp quyền cho AutoPost Pro. Bạn có thể đóng tab này." if ok else
                    "Không hoàn tất cấp quyền. Quay lại AutoPost Pro để thử lại.").encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    server = HTTPServer(("127.0.0.1", 0), Callback)
    server.timeout = 0.5
    redirect_uri = f"http://127.0.0.1:{server.server_address[1]}"
    try:
        url = GOOGLE_AUTH + "?" + urlencode({
            "client_id": client["client_id"], "redirect_uri": redirect_uri, "response_type": "code",
            "scope": " ".join(YOUTUBE_SCOPES), "access_type": "offline", "prompt": "consent select_account",
            "code_challenge": challenge, "code_challenge_method": "S256", "state": state,
        })
        open_browser(url)
        deadline = time.monotonic() + timeout
        while not result and time.monotonic() < deadline:
            server.handle_request()
    finally:
        server.server_close()
    if not result:
        raise ApiError("Hết thời gian chờ cấp quyền YouTube. Hãy thử lại.")
    if result.get("state") != state:
        raise ApiError("Phản hồi cấp quyền không hợp lệ. Hãy thử lại.")
    if "code" not in result:
        raise ApiError("Bạn đã từ chối cấp quyền hoặc tài khoản chưa được thêm làm Test user.")
    response = _request("POST", GOOGLE_TOKEN, data={
        "code": result["code"], "client_id": client["client_id"], "client_secret": _reveal(client["client_secret"]),
        "redirect_uri": redirect_uri, "grant_type": "authorization_code", "code_verifier": verifier,
    })
    tokens = _json(response)
    if response.status_code != 200 or not tokens.get("access_token"):
        raise _google_error(response, "Không đổi được mã cấp quyền YouTube.")
    if not tokens.get("refresh_token"):
        raise ApiError("Google không trả refresh token. Gỡ quyền cũ của ứng dụng trong tài khoản Google rồi kết nối lại.")
    channel = _request("GET", f"{YOUTUBE_API}/channels", params={"part": "snippet", "mine": "true"},
                       headers={"Authorization": f"Bearer {tokens['access_token']}"})
    items = _json(channel).get("items") or []
    if channel.status_code != 200 or not items:
        raise _google_error(channel, "Tài khoản Google này chưa có kênh YouTube.")
    snippet = items[0].get("snippet") or {}
    return {"channel_id": items[0]["id"], "title": snippet.get("title") or items[0]["id"],
            "handle": snippet.get("customUrl", ""), "refresh_token": tokens["refresh_token"],
            "access_token": tokens["access_token"], "expires_in": int(tokens.get("expires_in") or 3600)}


def store_youtube_account(owner, account_id, auth):
    with _lock:
        data = _load(owner)
        data["accounts"][account_id] = {
            "platform": "youtube", "channel_id": auth["channel_id"], "title": auth["title"],
            "refresh_token": _protect(auth["refresh_token"]),
            "connected_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        }
        _save(owner, data)
        _access_cache[(str(owner), account_id)] = (auth["access_token"], time.monotonic() + auth["expires_in"] - 60)


def _youtube_access(owner, account_id, refresh=False):
    key = (str(owner), account_id)
    cached = _access_cache.get(key)
    if cached and not refresh and cached[1] > time.monotonic():
        return cached[0]
    entry = _account(owner, account_id, "youtube")
    with _lock:
        client = _load(owner).get("youtube_client")
    if not client:
        raise ApiError("Thiếu thông tin ứng dụng Google. Hãy lưu lại Client ID và Client secret.", "auth")
    response = _request("POST", GOOGLE_TOKEN, data={
        "client_id": client["client_id"], "client_secret": _reveal(client["client_secret"]),
        "refresh_token": _reveal(entry["refresh_token"]), "grant_type": "refresh_token",
    })
    tokens = _json(response)
    if response.status_code != 200 or not tokens.get("access_token"):
        raise _google_error(response, "Không làm mới được quyền YouTube. Hãy Kết nối lại.", "auth")
    _access_cache[key] = (tokens["access_token"], time.monotonic() + int(tokens.get("expires_in") or 3600) - 60)
    return tokens["access_token"]


def _youtube_text(value, limit):
    # YouTube rejects angle brackets in titles and descriptions.
    text = re.sub(r"[<>\x00-\x08\x0b\x0c\x0e-\x1f]", "", value or "").strip()
    return text[:limit]


def youtube_upload(owner, account_id, path, title, description, scheduled_for):
    path = Path(path)
    size = path.stat().st_size
    status_block = {"privacyStatus": "public", "selfDeclaredMadeForKids": False}
    publish_at = _publish_time(scheduled_for)
    scheduled = bool(publish_at and publish_at > datetime.now(timezone.utc) + timedelta(minutes=2))
    if scheduled:
        status_block.update(privacyStatus="private", publishAt=publish_at.strftime("%Y-%m-%dT%H:%M:%SZ"))
    metadata = {"snippet": {"title": _youtube_text(title, 100) or path.stem[:100],
                            "description": _youtube_text(description, 5000), "categoryId": "22"},
                "status": status_block}

    def start(token):
        return _request("POST", YOUTUBE_UPLOAD, params={"uploadType": "resumable", "part": "snippet,status"},
                        json=metadata, headers={"Authorization": f"Bearer {token}",
                                                "X-Upload-Content-Type": "video/*",
                                                "X-Upload-Content-Length": str(size)})

    token = _youtube_access(owner, account_id)
    response = start(token)
    if response.status_code == 401:
        token = _youtube_access(owner, account_id, refresh=True)
        response = start(token)
    location = response.headers.get("Location") if response.status_code == 200 else None
    if not location:
        raise _google_error(response, "YouTube từ chối khởi tạo tải lên.")
    offset, failures = 0, 0
    with path.open("rb") as stream:
        while True:
            stream.seek(offset)
            chunk = stream.read(CHUNK_SIZE)
            end = offset + len(chunk) - 1
            response = _request("PUT", location, data=chunk, timeout=UPLOAD_TIMEOUT,
                                headers={"Authorization": f"Bearer {token}", "Content-Length": str(len(chunk)),
                                         "Content-Range": f"bytes {offset}-{end}/{size}"})
            if response.status_code in (200, 201):
                video = _json(response)
                if not video.get("id"):
                    raise ApiError("YouTube không trả mã video sau khi tải lên.")
                return {"status": "scheduled" if scheduled else "published", "id": video["id"],
                        "url": f"https://youtu.be/{video['id']}"}
            if response.status_code == 308:
                received = re.match(r"bytes=0-(\d+)", response.headers.get("Range", ""))
                offset, failures = (int(received[1]) + 1 if received else 0), 0
                continue
            if response.status_code == 401:
                token = _youtube_access(owner, account_id, refresh=True)
                continue
            if response.status_code >= 500 and failures < 5:
                failures += 1
                time.sleep(min(30, 2 ** failures))
                probe = _request("PUT", location, headers={"Authorization": f"Bearer {token}",
                                                           "Content-Length": "0", "Content-Range": f"bytes */{size}"})
                received = re.match(r"bytes=0-(\d+)", probe.headers.get("Range", ""))
                offset = int(received[1]) + 1 if probe.status_code == 308 and received else 0
                continue
            raise _google_error(response, "YouTube từ chối tải video lên.")


# ---------------------------------------------------------------- Facebook Page Reels

def _graph_error(response, fallback):
    error = _json(response).get("error") or {}
    code = error.get("code") if isinstance(error, dict) else None
    if code == 190:
        return ApiError("Token Facebook đã hết hạn hoặc bị thu hồi. Hãy kết nối lại trang.", "auth")
    if code in (10, 200, 230) or (isinstance(code, int) and 200 <= code < 300):
        return ApiError("Thiếu quyền đăng lên trang (cần pages_manage_posts và quyền tạo nội dung trên trang).",
                        "auth")
    message = error.get("message") if isinstance(error, dict) else ""
    transient = (code in (1, 2, 4, 17, 32, 341, 613) or response.status_code >= 500
                 or (isinstance(error, dict) and error.get("is_transient") is True))
    return ApiError(f"{fallback} ({message[:160]})" if message else fallback, "retry" if transient else "failed")


def facebook_pages(owner, user_token):
    """Exchange a short-lived user token, list Pages; Page tokens stay server-side."""
    user_token = (user_token or "").strip() if isinstance(user_token, str) else ""
    if len(user_token) < 20:
        raise ApiError("Dán User access token lấy từ Graph API Explorer.")
    with _lock:
        app = _load(owner).get("facebook_app")
    if not app:
        raise ApiError("Hãy lưu App ID và App secret của ứng dụng Meta trước.")
    response = _request("GET", f"{GRAPH}/oauth/access_token", params={
        "grant_type": "fb_exchange_token", "client_id": app["app_id"],
        "client_secret": _reveal(app["app_secret"]), "fb_exchange_token": user_token})
    long_lived = _json(response).get("access_token")
    if response.status_code != 200 or not long_lived:
        raise _graph_error(response, "Không đổi được token Facebook")
    pages, url, params = {}, f"{GRAPH}/me/accounts", {"fields": "id,name,access_token,tasks", "limit": 100,
                                                      "access_token": long_lived}
    for _ in range(10):
        listing = _request("GET", url, params=params)
        body = _json(listing)
        if listing.status_code != 200:
            raise _graph_error(listing, "Không đọc được danh sách trang")
        for page in body.get("data") or []:
            if page.get("id") and page.get("access_token"):
                pages[page["id"]] = {"name": page.get("name") or page["id"], "token": page["access_token"],
                                     "can_post": "CREATE_CONTENT" in (page.get("tasks") or ["CREATE_CONTENT"])}
        url, params = (body.get("paging") or {}).get("next"), None
        if not url:
            break
    with _lock:
        _pending_pages[str(owner)] = (time.monotonic() + 900, pages)
    return [{"id": key, "name": value["name"], "can_post": value["can_post"]} for key, value in pages.items()]


def take_facebook_page(owner, page_id):
    with _lock:
        expires, pages = _pending_pages.get(str(owner), (0, {}))
    if expires < time.monotonic() or page_id not in pages:
        raise ApiError("Danh sách trang đã hết hạn. Hãy lấy lại danh sách trang.")
    page = pages[page_id]
    if not page["can_post"]:
        raise ApiError("Bạn không có quyền tạo nội dung trên trang này.")
    return {"page_id": page_id, "title": page["name"], "token": page["token"]}


def store_facebook_page(owner, account_id, page):
    with _lock:
        data = _load(owner)
        data["accounts"][account_id] = {
            "platform": "facebook", "page_id": page["page_id"], "title": page["title"],
            "page_token": _protect(page["token"]),
            "connected_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        }
        _save(owner, data)
        # One Page list can connect several Pages; each Page token is used once.
        _pending_pages.get(str(owner), (0, {}))[1].pop(page["page_id"], None)


def facebook_reel(owner, account_id, path, description, title, scheduled_for):
    path = Path(path)
    entry = _account(owner, account_id, "facebook")
    token, page_id, size = _reveal(entry["page_token"]), entry["page_id"], path.stat().st_size
    publish_at = _publish_time(scheduled_for)
    finish = {"access_token": token, "upload_phase": "finish", "video_state": "PUBLISHED",
              "description": (description or "").strip()[:2200]}
    if title and title.strip():
        finish["title"] = title.strip()[:255]
    if publish_at:
        lead = publish_at - datetime.now(timezone.utc)
        if lead > timedelta(days=29):
            raise ApiError("Facebook chỉ cho hẹn giờ Reels tối đa 29 ngày tới.")
        if lead >= timedelta(minutes=11):  # Meta requires more than 10 minutes.
            finish.update(video_state="SCHEDULED", scheduled_publish_time=int(publish_at.timestamp()))
    started = _request("POST", f"{GRAPH}/{page_id}/video_reels", json={"upload_phase": "start", "access_token": token})
    video_id = _json(started).get("video_id")
    if started.status_code != 200 or not video_id:
        raise _graph_error(started, "Facebook từ chối khởi tạo Reels")
    with path.open("rb") as stream:
        uploaded = _request("POST", f"{RUPLOAD}/{video_id}", data=stream, timeout=UPLOAD_TIMEOUT,
                            headers={"Authorization": f"OAuth {token}", "offset": "0", "file_size": str(size),
                                     "Content-Type": "application/octet-stream"})
    if uploaded.status_code != 200 or not _json(uploaded).get("success"):
        raise _graph_error(uploaded, "Tải video lên Facebook thất bại")
    done = _request("POST", f"{GRAPH}/{page_id}/video_reels", params=finish)
    if done.status_code != 200 or not _json(done).get("success"):
        raise _graph_error(done, "Facebook không hoàn tất Reels")
    return {"status": "scheduled" if finish["video_state"] == "SCHEDULED" else "published", "id": video_id,
            "url": f"https://www.facebook.com/reel/{video_id}"}


# ---------------------------------------------------------------- dispatch

def publish_target(owner, target, path):
    content = (target.get("content") or {}).get(target["platform"]) or {}
    if target["platform"] == "youtube":
        return youtube_upload(owner, target["account_id"], path, content.get("title", ""),
                              content.get("description", ""), target.get("scheduled_for"))
    if target["platform"] == "facebook":
        return facebook_reel(owner, target["account_id"], path, content.get("description", ""),
                             content.get("title", ""), target.get("scheduled_for"))
    raise ApiError("Nền tảng này chưa hỗ trợ đăng qua API.")
