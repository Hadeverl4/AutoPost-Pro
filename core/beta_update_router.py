"""Read-only, user-triggered update lookup from a fixed PUBLIC GitHub manifest.

Never reads GitHub credentials, downloads executables, installs updates, writes
to user data or schedules background network requests.
"""
import json
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import urlsplit

from fastapi import APIRouter

from core.beta_update_manifest import (
    PUBLIC_MANIFEST_URL,
    PUBLIC_RELEASE_REPO,
    inspect_beta_manifest,
    version_tuple,
)
from core.runtime_paths import is_frozen, resource_path

router = APIRouter(prefix="/api/beta-update", tags=["beta-update"])
MAX_MANIFEST_BYTES = 16 * 1024


def installed_beta_version():
    """The version is baked into ONLY the approved frozen Beta build."""
    if not is_frozen():
        return None
    path = Path(resource_path("beta_version.json"))
    try:
        if not path.is_file() or path.stat().st_size > 512:
            return None
        payload = json.loads(path.read_text(encoding="utf-8"))
        if payload.get("channel") != "beta":
            return None
        value = payload.get("version")
        version_tuple(value)
        return value
    except (OSError, ValueError, TypeError, AttributeError):
        return None


def read_public_beta_manifest():
    """Exactly one HTTPS GET from an immutable URL; bounded JSON response."""
    request = urllib.request.Request(
        PUBLIC_MANIFEST_URL,
        headers={"User-Agent": "AutoPostPro-Beta-UpdateCheck/1.0", "Accept": "application/json"},
        method="GET",
    )
    with urllib.request.urlopen(request, timeout=4.0) as response:
        final_url = urlsplit(response.geturl())
        expected_url = urlsplit(PUBLIC_MANIFEST_URL)
        if (
            final_url.scheme != "https"
            or final_url.netloc != expected_url.netloc
            or final_url.path != expected_url.path
            or final_url.query
            or final_url.fragment
        ):
            raise ValueError("Unexpected update manifest redirect.")
        if response.status != 200:
            raise ValueError("Update server did not return HTTP 200.")
        raw = response.read(MAX_MANIFEST_BYTES + 1)
        if len(raw) > MAX_MANIFEST_BYTES:
            raise ValueError("Update manifest exceeds allowed size.")
    payload = json.loads(raw.decode("utf-8"))
    if not isinstance(payload, dict):
        raise ValueError("Update manifest must be an object.")
    return payload


@router.get("/status")
def beta_update_status():
    version = installed_beta_version()
    return {
        "enabled": bool(version),
        "channel": "beta" if version else None,
        "installed_version": version,
        "release_repository": PUBLIC_RELEASE_REPO,
        "manual_update_only": True,
    }


@router.get("/check")
def check_beta_update():
    """Called ONLY on user's click. A failure never triggers installation."""
    installed = installed_beta_version()
    if not installed:
        return {
            "enabled": False,
            "update_available": False,
            "message": "Kiểm tra cập nhật chỉ khả dụng trong bản Beta EXE.",
        }
    try:
        result = inspect_beta_manifest(read_public_beta_manifest(), installed)
        return {"enabled": True, **result}
    except (urllib.error.URLError, TimeoutError, OSError, ValueError, UnicodeError) as exc:
        # Never leak remote payload contents or tokens in error responses.
        return {
            "enabled": True,
            "update_available": False,
            "check_failed": True,
            "message": "Không thể kiểm tra phiên bản an toàn. Vui lòng thử lại sau.",
        }
