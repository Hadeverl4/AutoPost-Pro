import hashlib
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from core.beta_update_manifest import inspect_beta_manifest
from tools import beta_release_guard as guard


ROOT = Path(__file__).resolve().parents[1]


class SafeBetaReleaseTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        (self.root / "packaging").mkdir()
        (self.root / guard.SAFE_SPEC).write_text(
            (ROOT / guard.SAFE_SPEC).read_text(encoding="utf-8"),
            encoding="utf-8",
        )

    def test_missing_approved_workbook_blocks_release(self):
        safe, errors, _ = guard.check_beta_source(self.root, "0.1.0-beta.1")
        self.assertFalse(safe)
        self.assertIn("Missing approved empty Beta workbook", " ".join(errors))

    def test_unknown_workbook_contents_are_rejected(self):
        (self.root / guard.SAFE_WORKBOOK).write_bytes(b"personal-workbook")
        safe, errors, _ = guard.check_beta_source(self.root, "0.1.0-beta.1")
        self.assertFalse(safe)
        self.assertIn("checksum mismatch", " ".join(errors))
        self.assertNotIn("personal-workbook", " ".join(errors))

    def test_known_approved_template_is_allowed(self):
        safe_content = b"synthetic approved test workbook bytes"
        (self.root / guard.SAFE_WORKBOOK).write_bytes(safe_content)
        with patch.object(guard, "SAFE_WORKBOOK_SHA256", hashlib.sha256(safe_content).hexdigest()):
            safe, errors, _ = guard.check_beta_source(self.root, "0.1.0-beta.1")
        self.assertTrue(safe, errors)

    def test_legacy_workbook_source_in_spec_fails_closed(self):
        spec = self.root / guard.SAFE_SPEC
        spec.write_text(spec.read_text(encoding="utf-8") +
                        '\ndatas += [("danh_sach_video.xlsx", ".")]\n', encoding="utf-8")
        safe, errors, _ = guard.check_beta_source(self.root, "0.1.0-beta.1")
        self.assertFalse(safe)
        self.assertIn("live working Excel", " ".join(errors))

    def test_private_env_and_profile_sources_block(self):
        spec = self.root / guard.SAFE_SPEC
        spec.write_text(spec.read_text(encoding="utf-8") +
                        '\ndatas += [(".env", "."), ("browser_profile", ".")]\n', encoding="utf-8")
        safe, errors, _ = guard.check_beta_source(self.root, "0.1.0-beta.1")
        self.assertFalse(safe)
        self.assertIn("private .env", " ".join(errors))
        self.assertIn("browser session/profile", " ".join(errors))

    def test_invalid_version_blocks_release(self):
        safe, errors, _ = guard.check_beta_source(self.root, "../outside")
        self.assertFalse(safe)
        self.assertIn("Version", " ".join(errors))

    def test_privacy_guard_is_read_only(self):
        (self.root / ".env").write_text("SENTINEL_PRIVATE_VALUE=do-not-read", encoding="utf-8")
        guard.check_beta_source(self.root, "0.1.0-beta.1")
        self.assertEqual((self.root / ".env").read_text(encoding="utf-8"),
                         "SENTINEL_PRIVATE_VALUE=do-not-read")

    def test_manual_ci_has_no_auto_release_or_push(self):
        workflow = (ROOT / ".github/workflows/beta-windows.yml").read_text(encoding="utf-8")
        self.assertIn("workflow_dispatch:", workflow)
        self.assertIn("PREPARE_QA_BETA", workflow)
        self.assertIn("permissions:\n  contents: read", workflow)
        self.assertNotIn("\n  push:", workflow)
        self.assertNotIn("gh release create", workflow)
        self.assertNotIn("create-release", workflow)
        self.assertIn("tools.beta_release_guard", workflow)
        self.assertIn("actions/upload-artifact@v4", workflow)


class BetaManifestTests(unittest.TestCase):
    def sample(self):
        return {
            "channel": "beta",
            "version": "0.1.0-beta.2",
            "download_url": ("https://github.com/Hadeverl4/AutoPost-Pro/"
                             "releases/download/v0.1.0-beta.2/AutoPost_Pro_Beta.exe"),
            "sha256": "f" * 64,
        }

    def test_valid_newer_version_does_not_download_or_install(self):
        result = inspect_beta_manifest(self.sample(), "0.1.0-beta.1")
        self.assertTrue(result["update_available"])
        self.assertTrue(result["requires_consent"])
        self.assertFalse(result["downloaded"])
        self.assertFalse(result["installed"])

    def test_same_and_older_versions_do_not_offer_update(self):
        manifest = self.sample()
        self.assertFalse(inspect_beta_manifest(manifest, "0.1.0-beta.2")["update_available"])
        self.assertFalse(inspect_beta_manifest(manifest, "0.1.0-beta.3")["update_available"])

    def test_invalid_or_hostile_urls_are_rejected(self):
        manifest = self.sample()
        for url in (
            "http://github.com/Hadeverl4/AutoPost-Pro/releases/download/v0.1.0-beta.2/AutoPost_Pro_Beta.exe",
            "https://evil.test/payload.exe",
            "https://github.com.evil.test/Hadeverl4/AutoPost-Pro/releases/download/v0.1.0-beta.2/AutoPost_Pro_Beta.exe",
            "https://github.com/Hadeverl4/AutoPost-Pro/releases/download/v0.1.0-beta.2/other.exe",
            manifest["download_url"] + "?token=secret",
        ):
            manifest["download_url"] = url
            with self.subTest(url=url), self.assertRaises(ValueError):
                inspect_beta_manifest(manifest, "0.1.0-beta.1")

    def test_digest_and_channel_are_strict(self):
        manifest = self.sample()
        manifest["sha256"] = "0" * 63
        with self.assertRaises(ValueError):
            inspect_beta_manifest(manifest, "0.1.0-beta.1")
        manifest = self.sample()
        manifest["channel"] = "stable"
        with self.assertRaises(ValueError):
            inspect_beta_manifest(manifest, "0.1.0-beta.1")
