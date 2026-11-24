"""Bounded, idempotent in-memory jobs. No provider call on the ASGI event loop."""
import copy
import hashlib
import json
import threading
import time
import uuid

from core.ai_runtime import JOB_CONTEXT
from core.batch_control import BatchStoppedError


class JobConflict(ValueError):
    pass


class JobCapacity(ValueError):
    pass


class AIJobs:
    def __init__(self, runner, limit=32, retention=1800):
        self.runner = runner
        self.limit = limit
        self.retention = retention
        self.jobs = {}
        self.lock = threading.RLock()

    def submit(self, owner, request_id, payload):
        digest = hashlib.sha256(json.dumps(payload, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
        with self.lock:
            for key, job in list(self.jobs.items()):
                if job["finished"] and time.monotonic() - job["finished"] > self.retention:
                    del self.jobs[key]
            for job in self.jobs.values():
                if job["owner"] != owner:
                    continue
                if job["request_id"] == request_id:
                    if job["digest"] != digest:
                        raise JobConflict("Mã yêu cầu đã được dùng cho nội dung khác.")
                    return self._public(job)
                if not job["finished"] and job["digest"] == digest:
                    return self._public(job)
            if len(self.jobs) >= self.limit:
                # Retain active jobs; evict only the oldest terminal record.
                terminal = [job for job in self.jobs.values() if job["finished"]]
                if not terminal:
                    raise JobCapacity("Hàng đợi AI đang đầy. Vui lòng chờ các tác vụ hiện tại.")
                del self.jobs[min(terminal, key=lambda job: job["finished"])["job_id"]]
            job_id = uuid.uuid4().hex
            job = dict(job_id=job_id, owner=owner, request_id=request_id, digest=digest,
                       status="queued", phase="queued", stop=threading.Event(), finished=0,
                       created=time.monotonic(), result=None, error=None, error_code=None)
            self.jobs[job_id] = job
            threading.Thread(target=self._run, args=(job, copy.deepcopy(payload)), daemon=True).start()
            return self._public(job)

    def _public(self, job):
        return copy.deepcopy({key: value for key, value in job.items()
                              if key not in {"owner", "request_id", "digest", "stop", "finished", "created"}})

    def get(self, owner, job_id):
        with self.lock:
            job = self.jobs.get(job_id)
            if not job or job["owner"] != owner:
                raise KeyError(job_id)
            return self._public(job)

    def cancel(self, owner, job_id):
        with self.lock:
            self.get(owner, job_id)
            self.jobs[job_id]["stop"].set()
            return self._public(self.jobs[job_id])

    def _run(self, job, payload):
        def report(phase, **fields):
            with self.lock:
                if phase == "switching_model":
                    job["fallback_reason"] = fields.get("reason", "")
                job.update(phase=phase, **{key: value for key, value in fields.items()
                                         if key in {"attempt", "model", "wait_seconds", "reason"}})
        token = JOB_CONTEXT.set({"stop": job["stop"], "report": report})
        try:
            with self.lock:
                job.update(status="running", phase="starting")
            if job["stop"].is_set():
                raise BatchStoppedError()
            result = self.runner(payload)
            with self.lock:
                if job["stop"].is_set():
                    job.update(status="stopped", phase="stopped")
                else:
                    job.update(status="completed", phase="completed", result=result)
        except BatchStoppedError:
            with self.lock:
                job.update(status="stopped", phase="stopped")
        except Exception as error:
            with self.lock:
                job.update(status="failed", phase="failed", error=str(error),
                           error_code=getattr(error, "error_code", None) or "UNKNOWN")
        finally:
            with self.lock:
                job["finished"] = time.monotonic()
            JOB_CONTEXT.reset(token)
