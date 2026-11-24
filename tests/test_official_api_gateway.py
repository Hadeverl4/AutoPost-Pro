"""Official API mode of the Publishing Gateway, with faked platform calls (no network)."""
import os
import tempfile
import unittest
import uuid
from types import SimpleNamespace

from sqlalchemy import select

from core import api_publishing as api
from core.db.models import PlatformAccount, PublishResult, PublishTask
from core.domain_states import PlatformAccountStatus, PublishingMode, PublishTaskStatus
from core.publishing.gateway import (
    OfficialApiPublishingAdapter,
    PublishJob,
    PublishOutcomeKind,
    PublishingGateway,
    official_api_credential_ref,
    parse_official_api_credential_ref,
)
from core.publishing.service import create_publish_task
from core.publishing.worker import PublishWorker
from tests.test_publishing_runtime import PublishingRuntimeFixture


class FakePublisher:
    def __init__(self, result=None, error=None):
        self.result = result or {"status": "published", "id": "vid-1", "url": "https://youtu.be/vid-1"}
        self.error = error
        self.calls = []

    def __call__(self, owner, target, path):
        self.calls.append((owner, target, path))
        if self.error is not None:
            raise self.error
        return self.result


class OfficialApiAdapterTests(unittest.TestCase):
    def setUp(self):
        handle, self.video = tempfile.mkstemp(suffix=".mp4")
        os.write(handle, b"video")
        os.close(handle)

    def tearDown(self):
        os.remove(self.video)

    def _job(self, platform="youtube", reference=None, options=None, content=None):
        return PublishJob(
            task_id="task-1",
            content_item_id="content-1",
            platform_account_id="account-1",
            platform=platform,
            publishing_mode=PublishingMode.OFFICIAL_API.value,
            payload={
                "video_path": self.video,
                "content": content or {"youtube": {"title": "T", "description": "D"},
                                       "meta": {"description": "Reel text"}},
                "scheduled_for": "2099-01-01T10:00:00+07:00",
                "target_options": options or {},
            },
            credential_ref=official_api_credential_ref("owner:1", "acc_9") if reference is None else reference,
        )

    def test_credential_reference_round_trip_and_rejects_bad_values(self):
        reference = official_api_credential_ref("owner:1", "acc_9")
        self.assertEqual(parse_official_api_credential_ref(reference), ("owner:1", "acc_9"))
        for bad in (None, "", "browser_profile", "api_publishing:", "api_publishing:owner:",
                    "api_publishing::acc", "api_publishing:owner:a/b"):
            self.assertIsNone(parse_official_api_credential_ref(bad), bad)
        with self.assertRaises(ValueError):
            official_api_credential_ref("owner", "../x")

    def test_publishes_now_through_publisher_and_returns_platform_ids(self):
        publisher = FakePublisher()
        outcome = OfficialApiPublishingAdapter(publisher).publish(self._job())

        self.assertEqual(outcome.kind, PublishOutcomeKind.PUBLISHED)
        self.assertEqual(outcome.external_post_id, "vid-1")
        self.assertEqual(outcome.external_url, "https://youtu.be/vid-1")
        self.assertEqual(outcome.verification_data["verification_level"], "platform_api_response")
        owner, target, path = publisher.calls[0]
        self.assertEqual((owner, path), ("owner:1", self.video))
        self.assertEqual(target["account_id"], "acc_9")
        self.assertEqual(target["content"], {"youtube": {"title": "T", "description": "D"}})
        self.assertIsNone(target["scheduled_for"])  # The durable scheduler already waited.

    def test_meta_platform_maps_to_facebook_and_native_schedule_is_opt_in(self):
        publisher = FakePublisher({"status": "scheduled", "id": "reel-1", "url": "https://www.facebook.com/reel/reel-1"})
        outcome = OfficialApiPublishingAdapter(publisher).publish(self._job(
            platform="meta",
            options={"native_schedule": True, "native_schedule_time": "2099-01-02T08:00:00+07:00"},
        ))

        self.assertEqual(outcome.kind, PublishOutcomeKind.PUBLISHED)
        self.assertEqual(outcome.verification_data["api_status"], "scheduled")
        _owner, target, _path = publisher.calls[0]
        self.assertEqual(target["platform"], "facebook")
        self.assertEqual(target["content"], {"facebook": {"description": "Reel text"}})
        self.assertEqual(target["scheduled_for"], "2099-01-02T08:00:00+07:00")

    def test_fails_safe_without_reference_file_or_supported_platform(self):
        publisher = FakePublisher()
        adapter = OfficialApiPublishingAdapter(publisher)

        self.assertEqual(adapter.publish(self._job(reference="")).error_code, "OFFICIAL_API_NOT_CONFIGURED")
        self.assertEqual(adapter.publish(self._job(platform="tiktok")).error_code,
                         "OFFICIAL_API_UNSUPPORTED_PLATFORM")
        missing = self._job()
        missing.payload["video_path"] = self.video + ".missing"
        self.assertEqual(adapter.publish(missing).error_code, "MISSING_VIDEO_ASSET")
        self.assertEqual(publisher.calls, [])

    def test_api_error_kinds_map_to_gateway_outcomes(self):
        cases = {
            "retry": (PublishOutcomeKind.RETRY, "OFFICIAL_API_TEMPORARY"),
            "auth": (PublishOutcomeKind.AUTH_REQUIRED, "AUTH_REQUIRED"),
            "quota": (PublishOutcomeKind.FAILED, "OFFICIAL_API_QUOTA"),
            "failed": (PublishOutcomeKind.FAILED, "OFFICIAL_API_REJECTED"),
        }
        for kind, (expected, code) in cases.items():
            outcome = OfficialApiPublishingAdapter(FakePublisher(error=api.ApiError("Thông báo", kind))).publish(self._job())
            self.assertEqual((outcome.kind, outcome.error_code), (expected, code), kind)
            self.assertEqual(outcome.message, "Thông báo")

    def test_unexpected_error_does_not_leak_details(self):
        outcome = OfficialApiPublishingAdapter(FakePublisher(error=RuntimeError("token=secret"))).publish(self._job())
        self.assertEqual(outcome.error_code, "OFFICIAL_API_ERROR")
        self.assertNotIn("secret", repr(outcome))


class ApiErrorKindTests(unittest.TestCase):
    @staticmethod
    def _response(status, body):
        return SimpleNamespace(status_code=status, json=lambda: body)

    def test_google_errors(self):
        quota = {"error": {"errors": [{"reason": "quotaExceeded"}]}}
        self.assertEqual(api._google_error(self._response(403, quota), "x").kind, "quota")
        grant = {"error": "invalid_grant"}
        self.assertEqual(api._google_error(self._response(400, grant), "x").kind, "auth")
        self.assertEqual(api._google_error(self._response(503, {}), "x").kind, "retry")
        self.assertEqual(api._google_error(self._response(400, {}), "x").kind, "failed")

    def test_graph_errors(self):
        self.assertEqual(api._graph_error(self._response(400, {"error": {"code": 190}}), "x").kind, "auth")
        self.assertEqual(api._graph_error(self._response(400, {"error": {"code": 2}}), "x").kind, "retry")
        self.assertEqual(api._graph_error(self._response(400, {"error": {"code": 100}}), "x").kind, "failed")

    def test_missing_connection_is_auth(self):
        with tempfile.TemporaryDirectory() as folder:
            original = api._path
            api._path = lambda owner: api.Path(folder) / "store.json"
            try:
                with self.assertRaises(api.ApiError) as raised:
                    api._account("me", "nope", "youtube")
            finally:
                api._path = original
        self.assertEqual(raised.exception.kind, "auth")


class OfficialApiWorkerTests(PublishingRuntimeFixture):
    def setUp(self):
        super().setUp()
        handle, self.video = tempfile.mkstemp(suffix=".mp4")
        os.close(handle)
        self.channel = PlatformAccount(
            user=self.user, platform="youtube", external_account_id="UC-api",
            display_name="API channel", publishing_mode=PublishingMode.OFFICIAL_API.value,
            credential_ref=official_api_credential_ref(str(self.user.id), "acc_api"), status="ACTIVE",
        )
        self.db.add(self.channel)
        self.media.file_path = self.video
        self.db.commit()

    def tearDown(self):
        super().tearDown()
        os.remove(self.video)

    def _run(self, publisher):
        task = create_publish_task(self.db, self.user.id, self.content, self.channel)
        gateway = PublishingGateway()
        gateway.register(PublishingMode.OFFICIAL_API.value, OfficialApiPublishingAdapter(publisher))
        result = PublishWorker(self.SessionFactory, gateway, worker_id="worker-api").run_once()
        self.db.expire_all()
        return task, result

    def test_worker_publishes_through_official_api_and_stores_platform_result(self):
        publisher = FakePublisher({"status": "published", "id": "yt-9", "url": "https://youtu.be/yt-9"})
        task, result = self._run(publisher)

        self.assertEqual(result["status"], PublishTaskStatus.PUBLISHED.value)
        self.assertEqual(publisher.calls[0][1]["content"]["youtube"]["title"], "Demo title")
        stored = self.db.scalar(select(PublishResult).where(PublishResult.task_id == task.id))
        self.assertEqual((stored.external_post_id, stored.external_url), ("yt-9", "https://youtu.be/yt-9"))

    def test_worker_marks_account_auth_required_when_token_revoked(self):
        _task, result = self._run(FakePublisher(error=api.ApiError("Hãy Kết nối lại.", "auth")))

        self.assertEqual(result["status"], PublishTaskStatus.AUTH_REQUIRED.value)
        self.assertEqual(self.db.get(PlatformAccount, self.channel.id).status,
                         PlatformAccountStatus.AUTH_REQUIRED.value)
        self.assertEqual(self.db.get(PublishTask, uuid.UUID(result["task_id"])).status,
                         PublishTaskStatus.AUTH_REQUIRED.value)


if __name__ == "__main__":
    unittest.main()
