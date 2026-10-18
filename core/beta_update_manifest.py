"""Pure validation for a *future* consent-based AutoPost Beta updater.

No HTTP, no downloads, no subprocesses, no modifications to installed files.
Private GitHub Release assets cannot be fetched anonymously; authentication
and distribution architecture must be selected before enabling an updater.
"""
import re
from urllib.parse import urlsplit

VERSION = re.compile(r"^0\.([0-9]+)\.([0-9]+)-beta\.([1-9][0-9]*)$")
REPO_PATH = "/Hadeverl4/AutoPost-Pro/releases/download/"


def version_tuple(value: str):
    matched = VERSION.fullmatch(value or "")
    if not matched:
        raise ValueError("Unsupported Beta version format.")
    return tuple(int(x) for x in matched.groups())


def inspect_beta_manifest(manifest: dict, installed_version: str):
    """Validate metadata; return update status, never fetch or install binaries."""
    if not isinstance(manifest, dict):
        raise ValueError("Update manifest must be an object.")
    if manifest.get("channel") != "beta":
        raise ValueError("Update channel must be beta.")
    version = manifest.get("version")
    new_version = version_tuple(version)
    old_version = version_tuple(installed_version)
    url = manifest.get("download_url")
    if not isinstance(url, str):
        raise ValueError("Missing download URL.")
    parsed = urlsplit(url)
    required_path = REPO_PATH + "v" + version + "/AutoPost_Pro_Beta.exe"
    if (
        parsed.scheme != "https"
        or parsed.netloc.lower() != "github.com"
        or parsed.path != required_path
        or parsed.query
        or parsed.fragment
        or parsed.username
        or parsed.password
    ):
        raise ValueError("Update download URL is not an expected GitHub Release asset.")
    digest = manifest.get("sha256")
    if not isinstance(digest, str) or not re.fullmatch(r"[a-f0-9]{64}", digest):
        raise ValueError("Update checksum is missing or invalid.")
    return {
        "update_available": new_version > old_version,
        "version": version,
        "installed_version": installed_version,
        "download_url": url,
        "sha256": digest,
        "requires_consent": True,
        "downloaded": False,
        "installed": False,
    }
