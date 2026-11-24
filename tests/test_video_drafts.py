import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from core import video_drafts

class PersistentDraftTests(unittest.TestCase):
    def test_save_reload_merge_and_explicit_clear(self):
        with tempfile.TemporaryDirectory() as directory:
            store = Path(directory) / "drafts.json"
            with patch.object(video_drafts, "STORE", store):
                video_drafts.save_draft("example.mp4", {"script": "xin chào", "yt_title": "SEO"})
                video_drafts.save_draft("example.mp4", {"tt_desc": "Tiktok", "selected": False,
                                                        "platforms": ["youtube"]})
                self.assertEqual(video_drafts.load_drafts()["example.mp4"]["script"], "xin chào")
                self.assertEqual(video_drafts.load_drafts()["example.mp4"]["yt_title"], "SEO")
                self.assertEqual(video_drafts.load_drafts()["example.mp4"]["tt_desc"], "Tiktok")
                video_drafts.clear_drafts()
                self.assertEqual(video_drafts.load_drafts(), {})

    def test_schedule_group_persists_and_clear_membership_keeps_schedule(self):
        with tempfile.TemporaryDirectory() as directory, patch.object(video_drafts, "STORE", Path(directory)/"drafts.json"):
            video_drafts.save_draft("ok.mp4", {"schedule_time":"2026-10-25T09:00", "schedule_group":"group-test"})
            self.assertEqual(video_drafts.load_drafts()["ok.mp4"]["schedule_group"],"group-test")
            video_drafts.save_draft("ok.mp4", {"schedule_group":""})
            self.assertEqual(video_drafts.load_drafts()["ok.mp4"],{"schedule_time":"2026-10-25T09:00","schedule_group":""})
            for value in [True,"a"*81,"bad\nname",{}]:
                with self.assertRaises(ValueError):
                    video_drafts.save_draft("ok.mp4",{"schedule_group":value})

    def test_rejects_path_traversal_and_non_fields(self):
        with tempfile.TemporaryDirectory() as directory, patch.object(video_drafts, "STORE", Path(directory) / "drafts.json"):
            for filename in ["../foo.mp4", "C:\\secret.mp4", "", "sub/foo.mp4"]:
                with self.subTest(filename=filename), self.assertRaises(ValueError):
                    video_drafts.save_draft(filename, {"script": "a"})
            with self.assertRaises(ValueError):
                video_drafts.save_draft("ok.mp4", {"selected": "true"})

if __name__ == "__main__":
    unittest.main()
