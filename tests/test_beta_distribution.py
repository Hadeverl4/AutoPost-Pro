import hashlib
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from core.beta_update_manifest import inspect_beta_manifest
from core import beta_update_router as update_router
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
        (self.root / "packaging/beta_version.json").write_text(
            '{"channel": "beta", "version": "0.1.0-beta.1"}',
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

    def test_packaged_version_mismatch_blocks_release(self):
        (self.root / "packaging/beta_version.json").write_text(
            '{"channel": "beta", "version": "0.1.0-beta.7"}',
            encoding="utf-8",
        )
        safe, errors, _ = guard.check_beta_source(self.root, "0.1.0-beta.1")
        self.assertFalse(safe)
        self.assertIn("does not match build version", " ".join(errors))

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
            "schema_version": 1,
            "channel": "beta",
            "published": True,
            "version": "0.1.0-beta.2",
            "download_url": ("https://github.com/Hadeverl4/AutoPost-Pro-Releases/"
                             "releases/download/v0.1.0-beta.2/AutoPost_Pro_Beta.exe"),
            "sha256": "f" * 64,
        }

    def test_valid_newer_version_does_not_download_or_install(self):
        result = inspect_beta_manifest(self.sample(), "0.1.0-beta.1")
        self.assertTrue(result["update_available"])
        self.assertTrue(result["requires_consent"])
        self.assertFalse(result["downloaded"])
        self.assertFalse(result["installed"])
        self.assertEqual(
            result["release_url"],
            "https://github.com/Hadeverl4/AutoPost-Pro-Releases/releases/tag/v0.1.0-beta.2",
        )

    def test_same_and_older_versions_do_not_offer_update(self):
        manifest = self.sample()
        self.assertFalse(inspect_beta_manifest(manifest, "0.1.0-beta.2")["update_available"])
        self.assertFalse(inspect_beta_manifest(manifest, "0.1.0-beta.3")["update_available"])

    def test_invalid_or_hostile_urls_are_rejected(self):
        manifest = self.sample()
        for url in (
            "http://github.com/Hadeverl4/AutoPost-Pro-Releases/releases/download/v0.1.0-beta.2/AutoPost_Pro_Beta.exe",
            "https://evil.test/payload.exe",
            "https://github.com.evil.test/Hadeverl4/AutoPost-Pro-Releases/releases/download/v0.1.0-beta.2/AutoPost_Pro_Beta.exe",
            "https://github.com/Hadeverl4/AutoPost-Pro-Releases/releases/download/v0.1.0-beta.2/other.exe",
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

    def test_no_release_is_safe_and_has_no_download(self):
        result = inspect_beta_manifest(
            {"schema_version": 1, "channel": "beta", "published": False},
            "0.1.0-beta.1",
        )
        self.assertFalse(result["release_published"])
        self.assertFalse(result["update_available"])
        self.assertNotIn("download_url", result)

    def test_wrong_manifest_schema_rejected(self):
        manifest = self.sample()
        manifest["schema_version"] = 9
        with self.assertRaises(ValueError):
            inspect_beta_manifest(manifest, "0.1.0-beta.1")


class BetaUpdateRouteTests(unittest.TestCase):
    def test_source_mode_never_contacts_external_server(self):
        with patch.object(update_router, "is_frozen", return_value=False), patch.object(
            update_router, "read_public_beta_manifest"
        ) as network:
            self.assertFalse(update_router.check_beta_update()["enabled"])
            self.assertFalse(update_router.beta_update_status()["enabled"])
            network.assert_not_called()

    def test_frozen_version_marker_is_checked(self):
        with tempfile.TemporaryDirectory() as temp:
            marker = Path(temp) / "beta_version.json"
            marker.write_text('{"channel":"beta","version":"0.1.0-beta.1"}', encoding="utf-8")
            with patch.object(update_router, "is_frozen", return_value=True), patch.object(
                update_router, "resource_path", return_value=str(marker)
            ):
                self.assertEqual(update_router.installed_beta_version(), "0.1.0-beta.1")
                marker.write_text('{"channel":"stable","version":"0.1.0-beta.1"}', encoding="utf-8")
                self.assertIsNone(update_router.installed_beta_version())

    def test_explicit_check_returns_newer_release_without_installing(self):
        candidate = BetaManifestTests().sample()
        with patch.object(update_router, "installed_beta_version", return_value="0.1.0-beta.1"), patch.object(
            update_router, "read_public_beta_manifest", return_value=candidate
        ):
            payload = update_router.check_beta_update()
            self.assertTrue(payload["update_available"])
            self.assertFalse(payload["installed"])
            self.assertFalse(payload["downloaded"])

    def test_invalid_manifest_does_not_produce_a_download(self):
        with patch.object(update_router, "installed_beta_version", return_value="0.1.0-beta.1"), patch.object(
            update_router, "read_public_beta_manifest", return_value={"channel": "other"}
        ):
            payload = update_router.check_beta_update()
            self.assertTrue(payload["check_failed"])
            self.assertFalse(payload["update_available"])
            self.assertNotIn("download_url", payload)

    def test_network_manifest_has_fixed_https_host_and_16kb_limit(self):
        class FakeResponse:
            status = 200
            def __init__(self, data, url):
                self.data = data
                self.url = url
            def __enter__(self):
                return self
            def __exit__(self, *_):
                return False
            def geturl(self):
                return self.url
            def read(self, size):
                return self.data[:size]
        from core.beta_update_manifest import PUBLIC_MANIFEST_URL
        with patch.object(
            update_router.urllib.request,
            "urlopen",
            return_value=FakeResponse(b'{"published":false}', PUBLIC_MANIFEST_URL),
        ):
            self.assertFalse(update_router.read_public_beta_manifest()["published"])
        with patch.object(
            update_router.urllib.request,
            "urlopen",
            return_value=FakeResponse(b" " * 17000, PUBLIC_MANIFEST_URL),
        ):
            with self.assertRaises(ValueError):
                update_router.read_public_beta_manifest()
        with patch.object(
            update_router.urllib.request,
            "urlopen",
            return_value=FakeResponse(b'{"published":true}', "https://evil.example/beta.json"),
        ):
            with self.assertRaises(ValueError):
                update_router.read_public_beta_manifest()
