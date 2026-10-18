"""Pure validator for official public AutoPost Pro Beta releases.

This module never downloads, runs, installs or replaces executables.
"""
import re
from urllib.parse import urlsplit

VERSION = re.compile(r"^0\.([0-9]+)\.([0-9]+)-beta\.([1-9][0-9]*)$")
REPO_PATH = "/Hadeverl4/AutoPost-Pro-Releases/releases/download/"
PUBLIC_RELEASE_REPO = "https://github.com/Hadeverl4/AutoPost-Pro-Releases"
PUBLIC_MANIFEST_URL = (
    "https://raw.githubusercontent.com/Hadeverl4/"
    "AutoPost-Pro-Releases/main/update/beta.json"
)


def version_tuple(value: str):
    matched = VERSION.fullmatch(value or "")
    if not matched:
        raise ValueError("Unsupported Beta version format.")
    return tuple(int(x) for x in matched.groups())


def inspect_beta_manifest(manifest: dict, installed_version: str):
    """Validate metadata; return update status, never fetch or install binaries."""
    if not isinstance(manifest, dict):
        raise ValueError("Update manifest must be an object.")
    if type(manifest.get("schema_version")) is not int or manifest["schema_version"] != 1:
        raise ValueError("Unsupported update manifest schema.")
    if manifest.get("channel") != "beta":
        raise ValueError("Update channel must be beta.")
    published = manifest.get("published")
    if published is False:
        return {
            "update_available": False,
            "release_published": False,
            "installed_version": installed_version,
            "message": "Chưa có bản Beta EXE được phát hành công khai.",
        }
    if published is not True:
        raise ValueError("Release publication state is invalid.")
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
    notes = manifest.get("notes", "")
    if not isinstance(notes, str) or len(notes) > 2000:
        raise ValueError("Invalid release notes.")
    return {
        "update_available": new_version > old_version,
        "release_published": True,
        "version": version,
        "installed_version": installed_version,
        "release_url": PUBLIC_RELEASE_REPO + "/releases/tag/v" + version,
        "download_url": url,
        "sha256": digest,
        "notes": notes,
        "requires_consent": True,
        "downloaded": False,
        "installed": False,
    }
