"""Upload route integration checks; isolated temporary directory only."""
import asyncio
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi import HTTPException
import main


class FakeRequest:
    def __init__(self, name, data):
        from urllib.parse import quote
        self.headers = {"x-video-filename": quote(name), "content-length": str(len(data))}
        self.payload = data

    async def stream(self):
        for offset in range(0, len(self.payload), 3):
            yield self.payload[offset:offset + 3]


class VideoUploadTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def upload(self, name, data):
        with patch("core.config.UPLOADS_DIR", str(self.root)):
            return asyncio.run(main.upload_local_video(FakeRequest(name, data)))

    def test_library_signature_tracks_video_names_only(self):
        with patch("core.excel_utils.UPLOADS_DIR", str(self.root)):
            empty = main.get_videos_signature()
            (self.root / "a.mp4").write_bytes(b"1")
            (self.root / "notes.txt").write_bytes(b"ignored")
            one = main.get_videos_signature()
            (self.root / "a.mp4").write_bytes(b"grown while copying")  # Size changes alone never rescan.
            self.assertEqual(main.get_videos_signature(), one)
            (self.root / "b.MOV").write_bytes(b"2")
            two = main.get_videos_signature()
            with patch("main.load_drafts", return_value={}), patch("core.excel_utils.load_video_scripts", return_value={}):
                listed = main.get_videos()
        self.assertEqual((empty["count"], one["count"], two["count"]), (0, 1, 2))
        self.assertEqual(len({empty["signature"], one["signature"], two["signature"]}), 3)
        self.assertEqual(listed["signature"], two["signature"])

    def test_upload_creates_file_without_touching_excel(self):
        result = self.upload("video 01.mp4", b"abc123")
        self.assertEqual(result["bytes"], 6)
        self.assertEqual((self.root / "video 01.mp4").read_bytes(), b"abc123")

    def test_duplicate_refused_without_overwriting(self):
        (self.root / "video.mp4").write_bytes(b"original")
        with self.assertRaises(HTTPException) as context:
            self.upload("video.mp4", b"new")
        self.assertEqual(context.exception.status_code, 409)
        self.assertEqual((self.root / "video.mp4").read_bytes(), b"original")

    def test_rejects_traversal_and_nonvideo(self):
        for name in ["../bad.mp4", "nested/xx.mp4", "..\\secret.mp4", "note.txt", "a:bad.mp4"]:
            with self.subTest(name=name), self.assertRaises(HTTPException):
                self.upload(name, b"abc")
        self.assertEqual(list(self.root.iterdir()), [])

    def test_empty_file_is_removed(self):
        with self.assertRaises(HTTPException):
            self.upload("empty.mp4", b"")
        self.assertFalse((self.root / "empty.mp4").exists())

    def test_delete_preserves_media_and_refuses_a_saved_route(self):
        from core import workspace_router

        uploads = self.root / "uploads"
        uploads.mkdir()
        video = uploads / "clip.mp4"
        video.write_bytes(b"fixture")
        with (
            patch.object(workspace_router, "UPLOADS_DIR", uploads),
            patch.object(workspace_router.store, "target_drafts", return_value={}),
            patch.object(workspace_router.store, "batch_settings",
                         return_value={"route_groups": [{"files": [video.name]}]}) as settings,
        ):
            with self.assertRaisesRegex(ValueError, "khỏi ô đăng"):
                workspace_router.command("test-owner", "delete_video", {"filename": video.name})
            self.assertTrue(video.is_file())
            settings.return_value = {}
            with self.assertRaises(ValueError):
                workspace_router.command("test-owner", "delete_video", {"filename": "../clip.mp4"})
            workspace_router.command("test-owner", "delete_video", {"filename": video.name})
        self.assertFalse(video.exists())
        archived, = (self.root / "deleted-videos").glob("*/clip.mp4")
        self.assertEqual(archived.read_bytes(), b"fixture")


if __name__ == "__main__":
    unittest.main()
