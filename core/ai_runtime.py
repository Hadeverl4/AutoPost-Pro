"""Process-local AI pacing, safe counters and job progress context."""
import contextvars
import threading
import time
from collections import Counter
from contextlib import contextmanager

JOB_CONTEXT = contextvars.ContextVar("ai_job_context", default=None)
_COUNTS = Counter()
_COUNTS_LOCK = threading.Lock()


def report(phase, **fields):
    context = JOB_CONTEXT.get()
    if context:
        context["report"](phase, **fields)


def job_stopped():
    context = JOB_CONTEXT.get()
    return bool(context and context["stop"].is_set())


def count(name):
    with _COUNTS_LOCK:
        _COUNTS[name] += 1


def diagnostics():
    with _COUNTS_LOCK:
        counters = dict(_COUNTS)
    return {"counters": counters, "pacing_seconds": round(GOVERNOR.interval, 1),
            "scope": "current_process"}


class RequestGovernor:
    """One in-flight provider call across manual AI, Smart Batch and KLCN.

    The slot is held by the physical SDK call even if its caller stops waiting.
    It cannot infer project quotas; 429 feedback slows all calls conservatively.
    """
    def __init__(self, minimum=2.0):
        self.minimum = minimum
        self.interval = minimum
        self.next_at = 0.0
        self.lock = threading.Lock()

    @contextmanager
    def slot(self, sleep, check):
        while not self.lock.acquire(timeout=0.2):
            check()
            report("waiting_slot")
        try:
            check()
            remaining = max(0, self.next_at - time.monotonic())
            if remaining:
                report("waiting_quota", wait_seconds=round(remaining, 1))
                sleep(remaining)
            check()
            yield
        finally:
            self.next_at = max(self.next_at, time.monotonic() + self.interval)
            self.lock.release()

    def rate_limited(self, retry_after=0):
        self.interval = min(60.0, max(5.0, self.interval * 2))
        self.next_at = max(self.next_at, time.monotonic() + retry_after)

    def succeeded(self):
        self.interval = max(self.minimum, self.interval * 0.8)


GOVERNOR = RequestGovernor()
