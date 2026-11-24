import json
import concurrent.futures
import threading
import time
import unittest
import httpx
from types import SimpleNamespace
from unittest.mock import patch

from google.genai import errors
from core import ai_runtime
from core.ai_jobs import AIJobs, JobCapacity, JobConflict
from core.ai_service import (AIGenerationError, _clear_model_cooldowns, _classify_ai_error,
                             _retry_after_seconds, _wait_for_future_or_stop, _daily_quota_models, generate_content_with_metrics)
from core.batch_control import BatchStoppedError
from core.models import VideoData

PAYLOAD = {key: {"title": "Title", "description": "Description"}
           for key in ["youtube", "tiktok", "facebook", "instagram", "x", "threads"]}


def response():
    return SimpleNamespace(text=json.dumps(PAYLOAD))


def terminal(jobs, owner, job_id):
    deadline = time.monotonic() + 4
    while time.monotonic() < deadline:
        value = jobs.get(owner, job_id)
        if value["status"] in {"completed", "failed", "stopped"}:
            return value
        time.sleep(.005)
    raise AssertionError("Job did not finish")


class AIJobTests(unittest.TestCase):
    def test_idempotency_active_dedup_owner_and_payload_conflict(self):
        gate = threading.Event()
        self.addCleanup(gate.set)
        calls = []
        def run(payload):
            calls.append(payload)
            gate.wait(3)
            return {"results": [PAYLOAD]}
        jobs = AIJobs(run)
        first = jobs.submit("one", "request", {"text": "input"})
        self.assertEqual(first["job_id"], jobs.submit("one", "request", {"text": "input"})["job_id"])
        self.assertEqual(first["job_id"], jobs.submit("one", "other-request", {"text": "input"})["job_id"])
        with self.assertRaises(JobConflict):
            jobs.submit("one", "request", {"text": "different"})
        with self.assertRaises(KeyError):
            jobs.get("two", first["job_id"])
        with self.assertRaises(KeyError):
            jobs.cancel("two", first["job_id"])
        gate.set()
        self.assertEqual(terminal(jobs, "one", first["job_id"])["status"], "completed")
        self.assertEqual(len(calls), 1)
        self.assertEqual(jobs.submit("one", "request", {"text": "input"})["status"], "completed")
        snapshot = jobs.get("one", first["job_id"])
        self.assertNotIn("digest", snapshot)
        self.assertNotIn("owner", snapshot)

    def test_per_job_cancel_discards_late_output_and_bounds_capacity(self):
        gate = threading.Event()
        self.addCleanup(gate.set)
        jobs = AIJobs(lambda payload: (gate.wait(3), {"results": [PAYLOAD]})[1], limit=1)
        job = jobs.submit("owner", "r", {"a": 1})
        with self.assertRaises(JobCapacity):
            jobs.submit("owner", "r2", {"a": 2})
        jobs.cancel("owner", job["job_id"])
        gate.set()
        result = terminal(jobs, "owner", job["job_id"])
        self.assertEqual(result["status"], "stopped")
        self.assertIsNone(result["result"])
        next_job = jobs.submit("owner", "r2", {"a": 2})
        self.assertNotEqual(next_job["job_id"], job["job_id"])
        terminal(jobs, "owner", next_job["job_id"])


class AIReliabilityTests(unittest.TestCase):
    def setUp(self):
        _clear_model_cooldowns()
        governor = patch.object(ai_runtime, "GOVERNOR", ai_runtime.RequestGovernor(minimum=0))
        governor.start(); self.addCleanup(governor.stop)
        self.addCleanup(_clear_model_cooldowns)
        self.settings = {"api_key": "mock-only", "model": "primary", "fallback_model": "backup", "model_cooldown_seconds": 5}

    def generate(self, provider):
        return generate_content_with_metrics(VideoData(filename="test.mp4", script="source"), "{video_script}",
            client=SimpleNamespace(models=SimpleNamespace(generate_content=provider)), ai_settings=self.settings)

    def test_retry_after_retryinfo_daily_quota_and_billing(self):
        error = errors.ClientError(429, {"error": {"code":429, "message":"Too many requests", "details":[
            {"@type":"type.googleapis.com/google.rpc.RetryInfo", "retryDelay":"17.5s"}]}})
        self.assertEqual(_retry_after_seconds(error), 17.5)
        self.assertEqual(_classify_ai_error(error).code, "RATE_LIMIT")
        error.response = SimpleNamespace(headers={"Retry-After":"21"})
        self.assertEqual(_retry_after_seconds(error), 21)
        daily = errors.ClientError(429, {"error":{"code":429, "message":"Quota exceeded", "details":[
            {"quotaId":"GenerateRequestsPerDayPerProjectPerModel"}]}})
        self.assertEqual(_classify_ai_error(daily).code, "QUOTA_EXHAUSTED")
        self.assertFalse(_classify_ai_error(daily).retryable)
        billing = errors.ClientError(402, {"error":{"code":402, "message":"Payment required"}})
        self.assertEqual(_classify_ai_error(billing).code, "BILLING_REQUIRED")
        self.assertEqual(_classify_ai_error(httpx.ConnectError("offline")).code, "NETWORK")

    def test_429_honors_provider_delay_without_model_rotation(self):
        calls = []
        def provider(**kwargs):
            calls.append(kwargs["model"])
            if len(calls) == 1:
                raise errors.ClientError(429, {"error":{"code":429, "message":"Rate limit", "details":[{"retryDelay":"23s"}]}})
            return response()
        with patch("core.ai_service._sleep_with_stop") as sleep, patch("core.ai_service.random.uniform", return_value=0):
            self.generate(provider)
        self.assertEqual(calls, ["primary", "primary"])
        self.assertTrue(any(call.args[0] >= 22 for call in sleep.call_args_list))

    def test_daily_quota_fails_once_and_no_fallback(self):
        with patch("core.ai_service._sleep_with_stop") as sleep:
            def provider(**kwargs):
                raise errors.ClientError(429, {"error":{"code":429,"message":"Daily quota exhausted"}})
            with self.assertRaises(AIGenerationError) as caught:
                self.generate(provider)
        self.assertEqual(caught.exception.error_code, "QUOTA_EXHAUSTED")
        self.assertEqual(caught.exception.attempt_count, 1)
        sleep.assert_not_called()

    def test_repeated_429_increases_delay_with_jitter(self):
        calls = []
        def provider(**kwargs):
            calls.append(kwargs["model"])
            if len(calls) < 3:
                raise errors.ClientError(429, {"error":{"code":429,"message":"Minute limit"}})
            return response()
        with patch("core.ai_service._sleep_with_stop") as sleep, patch("core.ai_service.random.uniform", return_value=1):
            self.generate(provider)
        self.assertEqual(calls, ["primary"] * 3)
        delays = [call.args[0] for call in sleep.call_args_list]
        self.assertTrue(any(delay >= 10.9 for delay in delays), delays)

    @staticmethod
    def quota_error(model=True, daily=True, mixed=False):
        violation = {"quotaId": "GenerateRequestsPer" + ("Day" if daily else "Minute") + "PerProject" + ("PerModel" if model else "")}
        details = [{"@type": "type.googleapis.com/google.rpc.QuotaFailure", "violations": [violation]}]
        if mixed:
            details[0]["violations"].append({"quotaId": "GenerateRequestsPerDayPerProject"})
        return errors.ClientError(429, {"error": {"code":429, "message":"Quota exceeded", "details":details}})

    def test_job_retains_fallback_reason_after_calling_phase(self):
        def runner(payload):
            ai_runtime.report("switching_model",model="backup",reason="primary: QUOTA_EXHAUSTED")
            ai_runtime.report("calling",model="backup")
            return {"results":[PAYLOAD]}
        jobs=AIJobs(runner)
        job=jobs.submit("owner","fallback-check",{})
        result=terminal(jobs,"owner",job["job_id"])
        self.assertEqual(result["model"],"backup")
        self.assertEqual(result["fallback_reason"],"primary: QUOTA_EXHAUSTED")

    def test_model_daily_fallback_and_next_video_skips_exhausted_model(self):
        calls, progress = [], []
        token = ai_runtime.JOB_CONTEXT.set({"stop":threading.Event(), "report":lambda phase, **kw:progress.append((phase,kw))})
        def provider(**kwargs):
            calls.append(kwargs["model"])
            if kwargs["model"] == "primary":
                raise self.quota_error()
            return response()
        try:
            first = self.generate(provider)
            second = self.generate(provider)
        finally:
            ai_runtime.JOB_CONTEXT.reset(token)
        self.assertEqual(calls, ["primary", "backup", "backup"])
        self.assertEqual(first.model_name, "backup")
        self.assertEqual(second.model_name, "backup")
        self.assertIn(("switching_model", {"model":"backup", "reason":"primary: QUOTA_EXHAUSTED"}), progress)

    def test_model_quota_and_global_or_mixed_quota_scope(self):
        self.assertTrue(_classify_ai_error(self.quota_error()).fallback_eligible)
        self.assertTrue(_classify_ai_error(self.quota_error(daily=False)).fallback_eligible)
        self.assertFalse(_classify_ai_error(self.quota_error(model=False)).fallback_eligible)
        self.assertFalse(_classify_ai_error(self.quota_error(mixed=True)).fallback_eligible)
        dimensions = errors.ClientError(429, {"error":{"code":429,"message":"Quota", "details":[
            {"quotaMetric":"generate_content_free_tier_requests", "quotaId":"RequestsPerDay", "quotaDimensions":{"model":"primary"}}]}})
        self.assertTrue(_classify_ai_error(dimensions).model_quota)

    def test_project_daily_and_mixed_quota_do_not_rotate(self):
        for error in [self.quota_error(model=False), self.quota_error(mixed=True)]:
            calls=[]
            def provider(**kwargs):
                calls.append(kwargs["model"])
                raise error
            with self.assertRaises(AIGenerationError) as caught:
                self.generate(provider)
            self.assertEqual(calls, ["primary"])
            self.assertIn("primary", str(caught.exception))
            self.assertEqual(caught.exception.error_code, "QUOTA_EXHAUSTED")

    def test_all_models_daily_exhausted_stop_without_repeat_or_wait(self):
        self.settings["tertiary_model"]="third"
        calls=[]
        def provider(**kwargs):
            calls.append(kwargs["model"])
            raise self.quota_error()
        with patch("core.ai_service._sleep_with_stop") as sleep:
            for _ in range(2):
                with self.assertRaises(AIGenerationError) as caught:
                    self.generate(provider)
                self.assertEqual(caught.exception.error_code,"QUOTA_EXHAUSTED")
            sleep.assert_not_called()
        self.assertEqual(calls,["primary","backup","third"])

    def test_daily_cache_is_credential_scoped_and_resets_at_pacific_midnight(self):
        from datetime import datetime
        from zoneinfo import ZoneInfo
        zone=ZoneInfo("America/Los_Angeles")
        # DST transition: reset must be next local midnight, not now + 24 hours.
        now=datetime(2026,11,1,0,30,tzinfo=zone).timestamp()
        reset=datetime(2026,11,2,0,0,tzinfo=zone).timestamp()
        with patch("core.ai_service.time.time",return_value=now):
            self.assertEqual(_daily_quota_models("one","primary"),{"primary"})
            self.assertEqual(_daily_quota_models("two"),set())
        with patch("core.ai_service.time.time",return_value=reset-1):
            self.assertEqual(_daily_quota_models("one"),{"primary"})
        with patch("core.ai_service.time.time",return_value=reset):
            self.assertEqual(_daily_quota_models("one"),set())

    def test_model_minute_quota_switches_but_unknown_scope_retries(self):
        calls=[]
        def provider(**kwargs):
            calls.append(kwargs["model"])
            if len(calls)==1:
                raise self.quota_error(daily=False)
            return response()
        with patch("core.ai_service._sleep_with_stop"):
            self.generate(provider)
        self.assertEqual(calls,["primary","backup"])

    def test_global_slot_prevents_provider_overlap(self):
        first_entered, release = threading.Event(), threading.Event()
        self.addCleanup(release.set)
        lock = threading.Lock()
        running = 0
        maximum = 0
        results, failures = [], []
        def provider(**kwargs):
            nonlocal running, maximum
            with lock:
                running += 1; maximum = max(maximum, running)
            first_entered.set()
            release.wait(3)
            with lock: running -= 1
            return response()
        def run():
            try: results.append(self.generate(provider))
            except Exception as error: failures.append(error)
        threads = [threading.Thread(target=run) for _ in range(2)]
        for thread in threads: thread.start()
        self.assertTrue(first_entered.wait(2))
        release.set()
        for thread in threads: thread.join(4)
        self.assertEqual(maximum, 1)
        self.assertEqual(len(results), 2)
        self.assertFalse(failures)

    def test_cancel_job_interrupts_wait_without_global_stop(self):
        stop = threading.Event(); stop.set()
        token = ai_runtime.JOB_CONTEXT.set({"stop":stop,"report":lambda *a, **k: None})
        try:
            with self.assertRaises(BatchStoppedError):
                self.generate(lambda **kwargs: response())
        finally:
            ai_runtime.JOB_CONTEXT.reset(token)

    def test_slow_observer_keeps_same_future_instead_of_false_timeout(self):
        future = SimpleNamespace(result=unittest.mock.Mock(side_effect=[concurrent.futures.TimeoutError(), "late success"]), done=lambda: False)
        phases = []
        token = ai_runtime.JOB_CONTEXT.set({"stop":threading.Event(),"report":lambda phase, **fields: phases.append(phase)})
        try:
            with patch("core.ai_service.time.monotonic", side_effect=[0, 0, 2]):
                self.assertEqual(_wait_for_future_or_stop(future, 1), "late success")
        finally:
            ai_runtime.JOB_CONTEXT.reset(token)
        self.assertIn("waiting_provider", phases)
        self.assertEqual(future.result.call_count, 2)

    def test_completed_sdk_timeout_propagates_instead_of_polling_forever(self):
        future = concurrent.futures.Future()
        future.set_exception(concurrent.futures.TimeoutError("SDK deadline"))
        with self.assertRaisesRegex(concurrent.futures.TimeoutError, "SDK deadline"):
            _wait_for_future_or_stop(future, 1)

    def test_cancelled_observer_does_not_release_live_provider_slot(self):
        entered, release = threading.Event(), threading.Event()
        self.addCleanup(release.set)
        calls = []
        def provider(**kwargs):
            calls.append(kwargs["model"])
            entered.set()
            release.wait(3)
            return response()
        jobs = AIJobs(lambda payload: {"results":[self.generate(provider).content.model_dump()]})
        first = jobs.submit("owner", "first", {"n":1})
        self.assertTrue(entered.wait(2))
        jobs.cancel("owner", first["job_id"])
        self.assertEqual(terminal(jobs, "owner", first["job_id"])["status"], "stopped")
        second = jobs.submit("owner", "second", {"n":2})
        deadline = time.monotonic() + 2
        while time.monotonic() < deadline and jobs.get("owner", second["job_id"])["phase"] != "waiting_slot":
            time.sleep(.005)
        self.assertEqual(len(calls), 1)
        release.set()
        self.assertEqual(terminal(jobs, "owner", second["job_id"])["status"], "completed")
        self.assertEqual(len(calls), 2)


if __name__ == "__main__":
    unittest.main()
