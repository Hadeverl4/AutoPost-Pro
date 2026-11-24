import threading
import unittest
from unittest.mock import patch

from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient
from starlette.middleware.sessions import SessionMiddleware

from core import ai_job_router
from core.ai_jobs import AIJobs


class AIJobAPITests(unittest.TestCase):
    def setUp(self):
        self.app = FastAPI()
        self.app.add_middleware(SessionMiddleware, secret_key="isolated-test-only")
        self.app.include_router(ai_job_router.router)
        self.permission = ai_job_router.router.dependencies[0].dependency
        self.app.dependency_overrides[self.permission] = lambda: None
        self.client = TestClient(self.app)
        self.request = {"request_id":"same-request", "video":{"filename":"test.mp4","script":"source"}, "prompt":"prompt"}

    def test_submit_returns_while_provider_waits_and_reconnect_deduplicates(self):
        gate = threading.Event()
        self.addCleanup(gate.set)
        calls = []
        def run(payload):
            calls.append(payload); gate.wait(3)
            return {"results":[{"youtube":{"description":"Done"}}]}
        with patch.object(ai_job_router, "jobs", AIJobs(run)):
            first = self.client.post("/api/ai-jobs", json=self.request)
            self.assertEqual(first.status_code, 200)
            job_id = first.json()["job"]["job_id"]
            self.assertIn(first.json()["job"]["status"], {"queued","running"})
            self.assertEqual(self.client.post("/api/ai-jobs",json=self.request).json()["job"]["job_id"], job_id)
            self.assertEqual(self.client.get("/api/ai-jobs/"+job_id).status_code, 200)
            self.assertEqual(self.client.get("/api/ai-jobs/diagnostics").json()["scope"], "current_process")
            self.assertEqual(self.client.post("/api/ai-jobs/"+job_id+"/cancel").status_code, 200)
            gate.set()
            self.assertLessEqual(len(calls), 1)

    def test_permission_applies_to_submit_status_cancel_and_diagnostics(self):
        def denied():
            raise HTTPException(403,"Denied")
        self.app.dependency_overrides[self.permission] = denied
        with patch.object(ai_job_router, "jobs") as jobs:
            for method, path in [("post",""),("get","/unknown"),("post","/unknown/cancel"),("get","/diagnostics")]:
                kwargs = {"json":self.request} if not path else {}
                result = getattr(self.client, method)("/api/ai-jobs"+path, **kwargs)
                self.assertEqual(result.status_code, 403)
            jobs.submit.assert_not_called()

    def test_conflict_and_missing_job_do_not_create_new_generation(self):
        with patch.object(ai_job_router, "jobs", AIJobs(lambda data: {"results":[]})):
            self.client.post("/api/ai-jobs", json=self.request)
            altered = {**self.request,"prompt":"Changed"}
            self.assertEqual(self.client.post("/api/ai-jobs",json=altered).status_code, 409)
            self.assertEqual(self.client.get("/api/ai-jobs/unknown").status_code, 404)


if __name__ == "__main__":
    unittest.main()
