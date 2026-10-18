"""Read-only gate before *any* AutoPost Pro Beta build/distribution.

This guard deliberately refuses to package the project's tracked working
Excel. It permits only a known, independently generated *empty* workbook.
It does not inspect .env, run PyInstaller, delete folders or use the network.
"""

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SAFE_WORKBOOK = Path("packaging/danh_sach_video.xlsx")
SAFE_WORKBOOK_SHA256 = "578b6d39b4c50b14f5f65b5e8da8570c73fadc7d16f143ea9fe562f5e03a6733"
SAFE_SPEC = Path("AutoPost_Pro_Beta.spec")
BETA_VERSION_PATTERN = re.compile(r"^0\.[0-9]+\.[0-9]+-beta\.[1-9][0-9]*$")
SAFE_DATA_DECLARATION = '("packaging/danh_sach_video.xlsx", ".")'
VERSION_DATA_DECLARATION = '("packaging/beta_version.json", ".")'


def check_beta_source(root: Path, version: str):
    """Return safe-to-build flag and human-readable, credential-free messages."""
    errors = []
    warnings = []
    if not BETA_VERSION_PATTERN.fullmatch(version or ""):
        errors.append("Version must look like 0.1.0-beta.1.")
    spec_path = root / SAFE_SPEC
    if not spec_path.is_file():
        errors.append("Dedicated Beta spec does not exist.")
    else:
        spec = spec_path.read_text(encoding="utf-8")
        if SAFE_DATA_DECLARATION not in spec:
            errors.append("Beta spec must bundle only the approved empty workbook.")
        if VERSION_DATA_DECLARATION not in spec:
            errors.append("Beta spec must bundle the exact Beta version marker.")
        # Intentionally forbid the developer's working workbook as a source.
        if re.search(r'\(\s*["\x27]danh_sach_video\.xlsx["\x27]\s*,', spec):
            errors.append("Beta spec references the live working Excel.")
        if re.search(r'\(\s*["\x27]\.env["\x27]\s*,', spec):
            errors.append("Beta spec includes private .env.")
        if re.search(r'\(\s*["\x27]browser_profile', spec):
            errors.append("Beta spec includes browser session/profile data.")
        if "name=\"AutoPost_Pro_Beta\"" not in spec:
            errors.append("Beta spec has an unexpected EXE name.")

    template = root / SAFE_WORKBOOK
    if not template.is_file():
        errors.append("Missing approved empty Beta workbook: packaging/danh_sach_video.xlsx.")
    else:
        digest = hashlib.sha256(template.read_bytes()).hexdigest()
        if digest != SAFE_WORKBOOK_SHA256:
            errors.append("Beta workbook checksum mismatch; refusing unknown Excel contents.")

    version_file = root / "packaging/beta_version.json"
    if not version_file.is_file():
        errors.append("Missing packaged Beta version marker.")
    else:
        try:
            version_data = json.loads(version_file.read_text(encoding="utf-8"))
            if (
                version_data.get("channel") != "beta"
                or version_data.get("version") != version
            ):
                errors.append("Packaged Beta version does not match build version.")
        except (ValueError, OSError, AttributeError):
            errors.append("Invalid packaged Beta version marker.")

    if (root / ".env").exists():
        warnings.append("Local .env exists but is not opened or included in the Beta spec.")
    warnings.append("Updates use the separate public GitHub Releases repository.")
    warnings.append("Full RBAC/CSKH needs a separate online support backend; local EXE alone is insufficient.")
    warnings.append("Browser automation needs a compatible Chrome and authorized session.")
    return not errors, errors, warnings


def main(argv=None):
    parser = argparse.ArgumentParser(description="Read-only Beta source and packaging safety gate.")
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--version", default="0.1.0-beta.1")
    args = parser.parse_args(argv)
    safe, errors, warnings = check_beta_source(args.root, args.version)
    for warning in warnings:
        print("[NOTE]", warning)
    for error in errors:
        print("[BLOCK]", error)
    print("[PASS] Beta preflight ready." if safe else "[BLOCK] No build or release is permitted.")
    return 0 if safe else 2


if __name__ == "__main__":
    sys.exit(main())
