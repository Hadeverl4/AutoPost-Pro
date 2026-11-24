"""Small, privacy-preserving AutoPost Pro Native ticket diagnostics.

This module never reads logs, database tables, .env values, browser profiles,
video files, process arguments, hostnames or network identifiers.
Only fixed allowlisted metrics and coarse frontend error classifications pass.
"""
import os
import platform
import re
import sys
from datetime import datetime, timezone

SCHEMA = "autopost.native-diagnostics.v1"
APP_UI_VERSION = "3.2"  # Corresponds to the version shown by web/index.html.
ERROR_TYPES = frozenset((
    "TypeError", "ReferenceError", "SyntaxError", "RangeError",
    "NetworkError", "AbortError", "SecurityError", "UnknownError",
))
ERROR_CODES = frozenset((
    "NETWORK", "TIMEOUT", "AUTHORIZATION", "RATE_LIMIT",
    "MISSING_ELEMENT", "RUNTIME_EXCEPTION", "UNKNOWN",
))
COMPONENTS = frozenset((
    "script.js", "auth_dialog.js", "native_admin_portal.js",
    "native_support_portal.js", "schedule_planner.js",
    "stt_batch_queue.js", "ai_content_queue.js",
    "ai_job_client.js", "video_detail_layout.js",
    "workspace_enhancements.js", "other",
))


def _safe_flag(env, name):
    return str(env.get(name, "")).lower() in {"1", "true", "yes", "on"}


def _bucket(number, bounds):
    if not isinstance(number, (int, float)) or number < 0:
        return "unavailable"
    for limit in bounds:
        if number <= limit:
            return "<=" + str(limit)
    return ">" + str(bounds[-1])


def _safe_errors(errors):
    """Copy only fixed enums, not raw JS error messages or stack traces."""
    result = []
    if not isinstance(errors, list):
        return result
    for item in errors[-5:]:
        if not isinstance(item, dict):
            continue
        kind, code, component = (item.get(key) for key in ("type", "code", "component"))
        result.append({
            "type": kind if isinstance(kind, str) and kind in ERROR_TYPES else "UnknownError",
            "code": code if isinstance(code, str) and code in ERROR_CODES else "UNKNOWN",
            "component": component if isinstance(component, str) and component in COMPONENTS else "other",
        })
    return result


def capture_native_diagnostics(recent_errors=None, *, env=None, system=None):
    """Return bounded allowlisted context only; all fields are safe to preview."""
    env = os.environ if env is None else env
    system = platform if system is None else system
    launch_mode = env.get("AUTOPOST_LAUNCH_MODE")
    if launch_mode not in ("native", "native_full"):
        launch_mode = "unknown"
    os_family = system.system()
    if os_family not in ("Windows", "Linux", "Darwin"):
        os_family = "Other"
    architecture = system.machine().lower()
    bits = "64-bit" if architecture in ("amd64", "x86_64", "arm64", "aarch64") else (
        "32-bit" if architecture in ("x86", "i386", "i686") else "other"
    )
    # Only the Windows major release, not build number, user or device name.
    os_major = str(system.release()) if os_family == "Windows" else ""
    if not re.fullmatch(r"\d{1,2}", os_major):
        os_major = "other"
    cpu = os.cpu_count()
    result = {
        "schema": SCHEMA,
        "collected_utc": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
        "app": {
            "name": "AutoPost Pro",
            "ui_version": APP_UI_VERSION,
            "mode": launch_mode,
            "frozen_executable": bool(getattr(sys, "frozen", False)),
            "python_major_minor": "{}.{}".format(sys.version_info.major, sys.version_info.minor),
        },
        "system": {
            "family": os_family,
            "major_release": os_major,
            "architecture": bits,
            "logical_cpu_count_bucket": _bucket(cpu, (4, 8, 16, 32)),
        },
        "features": {
            "publishing_worker_configured": _safe_flag(env, "PUBLISH_RUNTIME_ENABLED"),
            "publishing_execution_configured": _safe_flag(env, "PUBLISH_EXECUTION_ENABLED"),
            "central_sign_in_configured": _safe_flag(env, "AUTOPOST_CENTRAL_ACCOUNTS_ENABLED"),
            "preview_profile": env.get("AUTOPOST_NATIVE_PREVIEW") == "1",
        },
        "recent_frontend_error_categories": _safe_errors(recent_errors),
    }

    # Optional, read-only PROCESS memory figure. No process list or PID.
    try:
        import psutil
        rss_mb = psutil.Process().memory_info().rss / (1024 * 1024)
        result["system"]["app_memory_mb_bucket"] = _bucket(rss_mb, (128, 256, 512, 1024, 2048))
    except (ImportError, OSError, AttributeError):
        result["system"]["app_memory_mb_bucket"] = "unavailable"
    return result
