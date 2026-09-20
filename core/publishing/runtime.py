import threading
from datetime import datetime, timezone
from typing import Any, Dict, Optional

from core.config import Config
from core.db.session import get_session_factory
from core.domain_states import PublishingMode
from core.publishing.browser_adapter import BrowserAutomationAdapter
from core.publishing.gateway import (
    AssistedPublishingAdapter,
    OfficialApiPublishingAdapter,
    PublishingGateway,
)
from core.publishing.scheduler import dispatch_due_schedules
from core.publishing.worker import PublishWorker


class PublishingRuntime:
    def __init__(
        self,
        worker: PublishWorker,
        session_factory,
        interval_seconds: int = 5,
        stale_after_seconds: int = 300,
        max_tasks_per_tick: int = 10,
        execution_enabled: bool = False,
    ):
        self.worker = worker
        self.session_factory = session_factory
        self.interval_seconds = max(1, int(interval_seconds))
        self.stale_after_seconds = max(30, int(stale_after_seconds))
        self.max_tasks_per_tick = max(1, int(max_tasks_per_tick))
        self.execution_enabled = bool(execution_enabled)
        self._stop_event = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._state_lock = threading.Lock()
        self._last_tick_at: Optional[str] = None
        self._last_error: Optional[str] = None
        self._last_result: Dict[str, Any] = {}

    def tick(self, execute_tasks: Optional[bool] = None) -> Dict[str, Any]:
        should_execute = self.execution_enabled if execute_tasks is None else bool(execute_tasks)
        if should_execute and not self.execution_enabled:
            should_execute = False

        with self.session_factory() as db:
            dispatch = dispatch_due_schedules(db)

        recovery = self.worker.recover_stale(self.stale_after_seconds)
        worker_result: Dict[str, Any] = {
            "worker_id": self.worker.worker_id,
            "processed": 0,
            "results": [],
            "execution_enabled": self.execution_enabled,
            "execution_requested": bool(execute_tasks),
        }
        if should_execute:
            worker_result = self.worker.run_until_idle(self.max_tasks_per_tick)
            worker_result["execution_enabled"] = True
            worker_result["execution_requested"] = True

        result = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "dispatch": dispatch,
            "recovery": recovery,
            "worker": worker_result,
        }
        with self._state_lock:
            self._last_tick_at = result["timestamp"]
            self._last_error = None
            self._last_result = result
        return result

    def _loop(self) -> None:
        while not self._stop_event.is_set():
            try:
                self.tick()
            except Exception as error:
                with self._state_lock:
                    self._last_tick_at = datetime.now(timezone.utc).isoformat()
                    self._last_error = str(error) or error.__class__.__name__
            self._stop_event.wait(self.interval_seconds)

    def start(self) -> bool:
        if self._thread and self._thread.is_alive():
            return False
        self._stop_event.clear()
        self._thread = threading.Thread(
            target=self._loop,
            name="autopost-publishing-runtime",
            daemon=True,
        )
        self._thread.start()
        return True

    def stop(self, timeout_seconds: float = 3.0) -> bool:
        thread = self._thread
        if thread is None:
            return False
        self._stop_event.set()
        thread.join(timeout=max(0.0, timeout_seconds))
        return True

    def status(self) -> Dict[str, Any]:
        with self._state_lock:
            return {
                "running": bool(self._thread and self._thread.is_alive()),
                "worker_id": self.worker.worker_id,
                "interval_seconds": self.interval_seconds,
                "stale_after_seconds": self.stale_after_seconds,
                "max_tasks_per_tick": self.max_tasks_per_tick,
                "execution_enabled": self.execution_enabled,
                "last_tick_at": self._last_tick_at,
                "last_error": self._last_error,
                "last_result": dict(self._last_result),
            }


def build_default_gateway() -> PublishingGateway:
    gateway = PublishingGateway()
    gateway.register(
        PublishingMode.ASSISTED.value,
        AssistedPublishingAdapter(),
    )
    gateway.register(
        PublishingMode.OFFICIAL_API.value,
        OfficialApiPublishingAdapter(),
    )
    gateway.register(
        PublishingMode.BROWSER_AUTOMATION.value,
        BrowserAutomationAdapter(),
    )
    return gateway


def build_default_runtime() -> PublishingRuntime:
    session_factory = get_session_factory()
    worker = PublishWorker(
        session_factory=session_factory,
        gateway=build_default_gateway(),
        account_failure_threshold=Config.PUBLISH_ACCOUNT_FAILURE_THRESHOLD,
    )
    return PublishingRuntime(
        worker=worker,
        session_factory=session_factory,
        interval_seconds=Config.PUBLISH_RUNTIME_INTERVAL_SECONDS,
        stale_after_seconds=Config.PUBLISH_STALE_AFTER_SECONDS,
        max_tasks_per_tick=Config.PUBLISH_MAX_TASKS_PER_TICK,
        execution_enabled=Config.PUBLISH_EXECUTION_ENABLED,
    )


_DEFAULT_RUNTIME: Optional[PublishingRuntime] = None
_DEFAULT_RUNTIME_LOCK = threading.Lock()


def get_default_runtime() -> PublishingRuntime:
    global _DEFAULT_RUNTIME
    with _DEFAULT_RUNTIME_LOCK:
        if _DEFAULT_RUNTIME is None:
            _DEFAULT_RUNTIME = build_default_runtime()
        return _DEFAULT_RUNTIME
