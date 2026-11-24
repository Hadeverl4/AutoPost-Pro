"""Official API publishing: OAuth, uploads, scheduling, secrets and job dispatch. All HTTP is faked."""
import base64
import hashlib
import json
import sys
import tempfile
import threading
import unittest
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch
from urllib.parse import parse_qs, urlparse

from core import api_publishing as api
from core import workspace_accounts as store
from core import workspace_router


class Reply:
    def __init__(self, status=200, body=None, headers=None):
        self.status_code, self._body, self.headers = status, body, headers or {}

    def json(self):
        if self._body is None:
            raise ValueError("no json")
        return self._body


class FakeHTTP:
    """Scripted replies in order; every call is recorded for assertions."""

    def __init__(self, *replies):
        self.replies, self.calls = list(replies), []

    def __call__(self, method, url, **kwargs):
        if "data" in kwargs and hasattr(kwargs["data"], "read"):
            kwargs = {**kwargs, "data": kwargs["data"].read()}
        self.calls.append(SimpleNamespace(method=method, url=url, **kwargs))
        reply = self.replies.pop(0)
        return reply(method, url, kwargs) if callable(reply) else reply


class ApiTestCase(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        for target, value in [("_path", lambda owner: self.root / "api" / f"{owner}.json"),
                              ("_protect", lambda text: "enc:" + base64.b64encode(text.encode()).decode()),
                              ("_reveal", lambda value: base64.b64decode(value[4:]).decode())]:
            patcher = patch.object(api, target, side_effect=value)
            patcher.start()
            self.addCleanup(patcher.stop)
        api._access_cache.clear()
        api._pending_pages.clear()
        self.video = self.root / "clip.mp4"
        self.video.write_bytes(b"0123456789")

    def http(self, *replies):
        fake = FakeHTTP(*replies)
        patcher = patch.object(api, "_request", side_effect=fake)
        patcher.start()
        self.addCleanup(patcher.stop)
        return fake


class StorageTests(ApiTestCase):
    def test_secrets_are_encrypted_and_status_never_returns_them(self):
        api.save_youtube_client("me", "123456789012-abcdefghijk.apps.googleusercontent.com", "GOCSPX-supersecret")
        api.save_facebook_app("me", "1234567890", "a" * 32)
        raw = (self.root / "api" / "me.json").read_text(encoding="utf-8")
        self.assertNotIn("GOCSPX-supersecret", raw)
        self.assertNotIn("a" * 32, raw)
        status = api.status("me")
        self.assertTrue(status["youtube_client"] and status["facebook_app"])
        self.assertNotIn("secret", json.dumps(status).lower().replace("client_secret", ""))
        for bad in [("no-suffix", "x" * 10), ("123.apps.googleusercontent.com", "")]:
            with self.assertRaises(api.ApiError):
                api.save_youtube_client("me", *bad)
        with self.assertRaises(api.ApiError):
            api.save_facebook_app("me", "abc", "a" * 32)

    @unittest.skipUnless(sys.platform.startswith("win"), "DPAPI is Windows-only")
    def test_real_dpapi_round_trip(self):
        patch.stopall()
        sealed = api._protect("refresh-token-value")
        self.assertNotIn("refresh-token-value", sealed)
        self.assertEqual(api._reveal(sealed), "refresh-token-value")


class YouTubeTests(ApiTestCase):
    def setUp(self):
        super().setUp()
        api.save_youtube_client("me", "123456789012-abcdefghijk.apps.googleusercontent.com", "GOCSPX-secret")

    def test_desktop_oauth_uses_loopback_pkce_and_reads_the_channel(self):
        seen = {}

        def token(method, url, kwargs):
            seen["token"] = kwargs["data"]
            return Reply(200, {"access_token": "at", "refresh_token": "rt", "expires_in": 3599})

        fake = self.http(token, Reply(200, {"items": [{"id": "UC123", "snippet": {"title": "Bếp Nhà An", "customUrl": "@bep"}}]}))

        def browser(url):
            query = parse_qs(urlparse(url).query)
            seen["auth"] = query
            target = f"{query['redirect_uri'][0]}/?code=CODE&state={query['state'][0]}"
            threading.Thread(target=lambda: urllib.request.urlopen(target, timeout=5).read(), daemon=True).start()

        auth = api.youtube_authorize("me", open_browser=browser, timeout=10)
        self.assertEqual((auth["channel_id"], auth["title"], auth["handle"], auth["refresh_token"]), ("UC123", "Bếp Nhà An", "@bep", "rt"))
        challenge = base64.urlsafe_b64encode(hashlib.sha256(seen["token"]["code_verifier"].encode()).digest()).rstrip(b"=").decode()
        self.assertEqual(seen["auth"]["code_challenge"][0], challenge)
        self.assertEqual(seen["auth"]["code_challenge_method"][0], "S256")
        self.assertTrue(seen["auth"]["redirect_uri"][0].startswith("http://127.0.0.1:"))
        self.assertEqual(seen["token"]["client_secret"], "GOCSPX-secret")
        self.assertEqual(fake.calls[1].headers["Authorization"], "Bearer at")

    def test_oauth_rejects_a_forged_state(self):
        self.http()

        def browser(url):
            query = parse_qs(urlparse(url).query)
            target = f"{query['redirect_uri'][0]}/?code=CODE&state=forged"
            threading.Thread(target=lambda: urllib.request.urlopen(target, timeout=5).read(), daemon=True).start()

        with self.assertRaises(api.ApiError):
            api.youtube_authorize("me", open_browser=browser, timeout=10)

    def connect(self):
        api.store_youtube_account("me", "acc", {"channel_id": "UC1", "title": "Kênh", "refresh_token": "rt",
                                                "access_token": "old", "expires_in": 0})

    def test_resumable_upload_in_chunks_schedules_with_publish_at(self):
        self.connect()
        when = (datetime.now(timezone.utc) + timedelta(hours=3)).replace(microsecond=0)
        fake = self.http(Reply(200, {"access_token": "fresh", "expires_in": 3600}),
                         Reply(200, headers={"Location": "https://upload.example/session"}),
                         Reply(308, headers={"Range": "bytes=0-3"}), Reply(308, headers={"Range": "bytes=0-7"}),
                         Reply(201, {"id": "vid42"}))
        with patch.object(api, "CHUNK_SIZE", 4):
            result = api.youtube_upload("me", "acc", self.video, "<b>Món ngon</b>", "Mô tả", when.isoformat())
        self.assertEqual(result, {"status": "scheduled", "id": "vid42", "url": "https://youtu.be/vid42"})
        start = fake.calls[1]
        self.assertEqual(start.json["status"]["privacyStatus"], "private")
        self.assertEqual(start.json["status"]["publishAt"], when.strftime("%Y-%m-%dT%H:%M:%SZ"))
        self.assertEqual(start.json["snippet"]["title"], "bMón ngon/b")
        self.assertEqual(start.headers["X-Upload-Content-Length"], "10")
        self.assertEqual([call.headers["Content-Range"] for call in fake.calls[2:]],
                         ["bytes 0-3/10", "bytes 4-7/10", "bytes 8-9/10"])
        self.assertEqual(b"".join(call.data for call in fake.calls[2:]), b"0123456789")

    def test_near_time_publishes_immediately_and_server_errors_resume(self):
        self.connect()
        fake = self.http(Reply(200, {"access_token": "fresh", "expires_in": 3600}),
                         Reply(200, headers={"Location": "https://upload.example/session"}),
                         Reply(503), Reply(308, headers={"Range": "bytes=0-4"}), Reply(200, {"id": "v1"}))
        with patch.object(api.time, "sleep"):
            result = api.youtube_upload("me", "acc", self.video, "T", "D",
                                        (datetime.now(timezone.utc) + timedelta(seconds=30)).isoformat())
        self.assertEqual(result["status"], "published")
        self.assertNotIn("publishAt", fake.calls[1].json["status"])
        self.assertEqual(fake.calls[3].headers["Content-Range"], "bytes */10")
        self.assertEqual(fake.calls[4].headers["Content-Range"], "bytes 5-9/10")

    def test_quota_and_expired_grant_give_actionable_messages(self):
        self.connect()
        self.http(Reply(200, {"access_token": "fresh", "expires_in": 3600}),
                  Reply(403, {"error": {"errors": [{"reason": "quotaExceeded"}]}}))
        with self.assertRaisesRegex(api.ApiError, "hạn mức"):
            api.youtube_upload("me", "acc", self.video, "T", "D", None)
        api._access_cache.clear()
        self.http(Reply(400, {"error": "invalid_grant"}))
        with self.assertRaisesRegex(api.ApiError, "Kết nối lại"):
            api.youtube_upload("me", "acc", self.video, "T", "D", None)


class FacebookTests(ApiTestCase):
    def setUp(self):
        super().setUp()
        api.save_facebook_app("me", "1234567890", "a" * 32)

    def connect_page(self):
        self.http(Reply(200, {"access_token": "long-user"}),
                  Reply(200, {"data": [{"id": "111", "name": "Bếp Nhà An", "access_token": "page-tok", "tasks": ["CREATE_CONTENT"]},
                                       {"id": "222", "name": "Chỉ xem", "access_token": "p2", "tasks": ["ANALYZE"]}]}))
        pages = api.facebook_pages("me", "short-user-token-xxxxxxxx")
        self.assertEqual(pages, [{"id": "111", "name": "Bếp Nhà An", "can_post": True},
                                 {"id": "222", "name": "Chỉ xem", "can_post": False}])
        with self.assertRaises(api.ApiError):
            api.take_facebook_page("me", "222")
        api.store_facebook_page("me", "acc", api.take_facebook_page("me", "111"))

    def test_pages_need_create_content_and_tokens_stay_server_side(self):
        self.connect_page()
        raw = (self.root / "api" / "me.json").read_text(encoding="utf-8")
        self.assertNotIn("page-tok", raw)
        self.assertEqual(api.status("me")["accounts"]["acc"]["target_name"], "Bếp Nhà An")
        with self.assertRaises(api.ApiError):
            api.take_facebook_page("me", "111")  # Each Page token is used once.
        self.assertIn("222", api._pending_pages["me"][1])  # The other Pages stay connectable from one list.

    def test_reel_three_phases_and_scheduling_rules(self):
        self.connect_page()
        fake = self.http(Reply(200, {"video_id": "v9"}), Reply(200, {"success": True}), Reply(200, {"success": True}))
        when = datetime.now(timezone.utc) + timedelta(hours=1)
        result = api.facebook_reel("me", "acc", self.video, "Mô tả #reels", "", when.isoformat())
        self.assertEqual(result, {"status": "scheduled", "id": "v9", "url": "https://www.facebook.com/reel/v9"})
        start, upload, finish = fake.calls
        self.assertEqual(start.json, {"upload_phase": "start", "access_token": "page-tok"})
        self.assertTrue(upload.url.endswith("/video-upload/v27.0/v9"))
        self.assertEqual((upload.headers["Authorization"], upload.headers["offset"], upload.headers["file_size"]),
                         ("OAuth page-tok", "0", "10"))
        self.assertEqual(upload.data, b"0123456789")
        self.assertEqual((finish.params["video_state"], finish.params["scheduled_publish_time"]), ("SCHEDULED", int(when.timestamp())))
        fake = self.http(Reply(200, {"video_id": "v10"}), Reply(200, {"success": True}), Reply(200, {"success": True}))
        soon = api.facebook_reel("me", "acc", self.video, "D", "", (datetime.now(timezone.utc) + timedelta(minutes=5)).isoformat())
        self.assertEqual((soon["status"], fake.calls[2].params["video_state"]), ("published", "PUBLISHED"))
        self.assertNotIn("scheduled_publish_time", fake.calls[2].params)
        fake = self.http()
        with self.assertRaisesRegex(api.ApiError, "29 ngày"):
            api.facebook_reel("me", "acc", self.video, "D", "", (datetime.now(timezone.utc) + timedelta(days=40)).isoformat())
        self.assertEqual(fake.calls, [])

    def test_expired_page_token_asks_to_reconnect(self):
        self.connect_page()
        self.http(Reply(400, {"error": {"code": 190, "message": "Session has expired"}}))
        with self.assertRaisesRegex(api.ApiError, "kết nối lại"):
            api.facebook_reel("me", "acc", self.video, "D", "", None)


class IntegrationTests(ApiTestCase):
    def setUp(self):
        super().setUp()
        patcher = patch.object(store, "ROOT", self.root / "accounts")
        patcher.start()
        self.addCleanup(patcher.stop)
        from core import publish_history
        patcher = patch.object(publish_history, "_path", side_effect=lambda owner: self.root / "history" / "h.jsonl")
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_api_account_is_ready_without_profile_and_upgrades_browser_account(self):
        browser = store.add_account("me", "youtube")[-1]
        with store.LOCK:
            items = store.accounts("me", True)
            items[0]["channel_id"] = "UC1"
            store._save("me", items)
        items, account_id = store.connect_api_account("me", "youtube", {"channel_id": "UC1", "title": "Kênh A"})
        self.assertEqual(account_id, browser["id"])
        value = store.account("me", account_id)
        self.assertEqual((value["connection"], value["session_status"], value["name"]), ("api", "user_confirmed", "Kênh A"))
        _, page_account = store.connect_api_account("me", "facebook", {"page_id": "111", "title": "Trang"})
        self.assertNotEqual(page_account, account_id)
        self.assertEqual(store.connect_api_account("me", "facebook", {"page_id": "111", "title": "Trang mới"})[1], page_account)
        store.update_account("me", page_account, confirm=True)  # No browser profile folder needed.
        with self.assertRaises(ValueError):
            store.connect_api_account("me", "youtube", {"channel_id": "", "title": "x"})

    def test_job_dispatches_api_accounts_and_reports_confirmed_results(self):
        plan = [{"filename": "clip.mp4", "profile": "p", "platform": "youtube", "account_id": "a", "account_name": "A",
                 "schedule_time": "x", "scheduled_for": "2030-01-01T09:00:00+07:00", "content": {}, "connection": "api",
                 "file_fingerprint": {"size": self.video.stat().st_size, "mtime_ns": self.video.stat().st_mtime_ns}}]
        plan.append({**plan[0], "account_id": "b"})
        job = {"status": "running", "targets": []}
        results = [{"status": "scheduled", "id": "v", "url": "https://youtu.be/v"}, api.ApiError("Đã hết hạn mức")]
        with patch.dict(sys.modules, {"main": SimpleNamespace(set_batch_state=Mock())}), \
             patch("core.batch_control.is_stop_requested", return_value=False), \
             patch.object(workspace_router, "safe_video", return_value=self.video), \
             patch("core.api_publishing.publish_target", side_effect=results) as publish, \
             patch("core.batch_manager.run_batch_task_v2") as browser,              patch.object(workspace_router, "_online", return_value=True):
            workspace_router._run(job, plan, "me")
        browser.assert_not_called()
        self.assertEqual(publish.call_args_list[0].args[0], "me")
        self.assertEqual([(row["status"], row.get("error", "")) for row in job["targets"]],
                         [("scheduled", ""), ("failed", "Đã hết hạn mức")])
        self.assertEqual(job["targets"][0]["url"], "https://youtu.be/v")
        self.assertEqual(job["status"], "completed_with_errors")
        from core import publish_history
        events = [e for e in publish_history.load("me") if e["type"] == "target"]
        self.assertEqual([e["type"] for e in publish_history.load("me")], ["start", "target", "start", "target"])
        self.assertEqual([(e["status"], e["connection"]) for e in events], [("scheduled", "api"), ("failed", "api")])
        self.assertNotIn("content", events[0])

    def test_router_connects_youtube_and_forgets_secrets_on_delete(self):
        api.save_youtube_client("me", "123456789012-abcdefghijk.apps.googleusercontent.com", "GOCSPX-secret")
        secret = {"channel_id": "UC9", "title": "Kênh API", "handle": "@api", "refresh_token": "rt",
                  "access_token": "at", "expires_in": 3600}
        with patch.object(api, "youtube_authorize", return_value=secret):
            data = workspace_router.command("me", "api_connect_youtube", {})
        self.assertIn("Kênh API", data["message"])
        self.assertIn(data["connected_id"], data["api"]["accounts"])
        self.assertNotIn("rt", json.dumps(data))
        workspace_router.command("me", "delete_account", {"id": data["connected_id"]})
        self.assertNotIn(data["connected_id"], api.status("me")["accounts"])
        with self.assertRaises(ValueError):
            workspace_router.command("me", "api_unknown", {})


if __name__ == "__main__":
    unittest.main()
