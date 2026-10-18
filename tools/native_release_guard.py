"""Read-only safety gate for the *separate* native Windows Beta spec."""
import argparse
import re
import sys
from pathlib import Path

from tools.beta_release_guard import (
    ROOT, check_beta_source,
)

NATIVE_SPEC = "AutoPost_Pro_Native_Beta.spec"
SOURCE_MARKERS = (
    '["desktop_native.py"]',
    '("web", "web")',
    '("packaging/danh_sach_video.xlsx", ".")',
    '("packaging/beta_version.json", ".")',
    'collect_all("webview")',
    'name="AutoPost_Pro_Native_Beta"',
    "console=False",
)


def check_native_source(root, version):
    root = Path(root)
    okay, errors, warnings = check_beta_source(root, version)
    spec = root / NATIVE_SPEC
    if not spec.is_file():
        errors.append("Native Beta spec is missing.")
    else:
        text = spec.read_text(encoding="utf-8")
        for marker in SOURCE_MARKERS:
            if marker not in text:
                errors.append("Native Beta spec is missing a required safe declaration.")
                break
        if re.search(r'\(\s*["\x27](?:\.env|danh_sach_video\.xlsx|browser_profile)["\x27]\s*,', text):
            errors.append("Native Beta spec may not bundle private data.")
    native_requirements = root / "requirements-native.txt"
    if not native_requirements.is_file() or (
        "pywebview==6.2.1" not in native_requirements.read_text(encoding="utf-8")
    ):
        errors.append("Pinned pywebview dependency is missing.")
    return not errors and okay, errors, warnings


def main(argv=None):
    parser = argparse.ArgumentParser(description="Read-only native Beta guard.")
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--version", default="0.1.0-beta.5")
    args = parser.parse_args(argv)
    okay, errors, warnings = check_native_source(args.root, args.version)
    for note in warnings:
        print("[NOTE]", note)
    for error in errors:
        print("[BLOCK]", error)
    print("[PASS] Native Beta packaging guard ready." if okay else "[BLOCK] Native Beta build forbidden.")
    return 0 if okay else 2


if __name__ == "__main__":
    sys.exit(main())
