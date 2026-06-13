import os
import tempfile
import unittest

from core.locator_healer import (
    Candidate,
    LocatorHealer,
    LocatorIntent,
    box_in_region,
    normalize_text,
)


class DummyPage:
    viewport_size = {"width": 1000, "height": 800}


class LocatorHealerTests(unittest.TestCase):
    def test_normalize_text_removes_vietnamese_marks(self):
        self.assertEqual(normalize_text("  Lên   lịch  "), "len lich")
        self.assertEqual(normalize_text("CHIA SẺ"), "chia se")

    def test_viewport_regions_are_relative(self):
        footer_button = {"x": 700, "y": 650, "width": 120, "height": 40}
        content_option = {"x": 300, "y": 300, "width": 180, "height": 42}
        viewport = {"width": 1000, "height": 800}

        self.assertTrue(box_in_region(footer_button, viewport, "footer-right"))
        self.assertFalse(box_in_region(footer_button, viewport, "content"))
        self.assertTrue(box_in_region(content_option, viewport, "content"))

    def test_candidate_scoring_uses_independent_signals(self):
        intent = LocatorIntent(
            action="publish",
            selectors=["button"],
            texts=["Chia sẻ"],
            roles=["button"],
            aria_labels=["Chia sẻ"],
            region="footer-right",
            dangerous=True,
            threshold=55,
        )
        candidate = Candidate(
            locator=object(),
            selector="button",
            text="Chia sẻ",
            role="button",
            aria_label="Chia sẻ bài viết",
            context="Chia sẻ thước phim",
            box={"x": 700, "y": 650, "width": 120, "height": 40},
        )

        scored = LocatorHealer.score_candidate(candidate, intent, DummyPage.viewport_size)

        self.assertGreaterEqual(scored.score, intent.threshold)
        self.assertIn("exact-text", scored.signals)
        self.assertIn("role", scored.signals)
        self.assertIn("aria-label", scored.signals)
        self.assertIn("region", scored.signals)

    def test_dangerous_action_rejects_single_signal(self):
        intent = LocatorIntent(
            action="publish",
            selectors=["button"],
            texts=["Share"],
            dangerous=True,
            threshold=20,
        )
        candidate = Candidate(
            locator=object(),
            selector="button",
            text="Share",
            role="",
            aria_label="",
            context="",
            box={"x": 10, "y": 10, "width": 20, "height": 20},
        )

        with tempfile.TemporaryDirectory() as temp_dir:
            healer = LocatorHealer(
                DummyPage(),
                "Meta",
                memory_path=os.path.join(temp_dir, "memory.json"),
            )
            healer.collect_candidates = lambda _intent: [candidate]
            self.assertIsNone(healer.find(intent))

    def test_memory_tracks_success_and_failure(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            memory_path = os.path.join(temp_dir, "memory.json")
            healer = LocatorHealer(DummyPage(), "Meta", memory_path=memory_path)

            healer.remember_success("next", "button:has-text('Next')")
            healer.remember_success("next", "button:has-text('Next')")
            healer.remember_failure("next", "button:has-text('Next')")

            self.assertEqual(
                healer.remembered_selectors("next"),
                ["button:has-text('Next')"],
            )

    def test_find_prefers_footer_right_candidate(self):
        intent = LocatorIntent(
            action="publish",
            selectors=["button"],
            texts=["Post"],
            roles=["button"],
            aria_labels=["Post"],
            region="footer-right",
            dangerous=True,
            threshold=50,
        )
        low_candidate = Candidate(
            locator=object(),
            selector="button-low",
            text="Post",
            role="button",
            aria_label="Post",
            context="",
            box={"x": 10, "y": 10, "width": 120, "height": 40},
        )
        high_candidate = Candidate(
            locator=object(),
            selector="button-high",
            text="Post",
            role="button",
            aria_label="Post",
            context="",
            box={"x": 700, "y": 650, "width": 120, "height": 40},
        )

        with tempfile.TemporaryDirectory() as temp_dir:
            healer = LocatorHealer(
                DummyPage(),
                "X",
                memory_path=os.path.join(temp_dir, "memory.json"),
            )
            healer.collect_candidates = lambda _intent: [low_candidate, high_candidate]

            found = healer.find(intent)

        self.assertIsNotNone(found)
        self.assertEqual(found.selector, "button-high")

    def test_find_prefers_footer_right_for_next_action(self):
        intent = LocatorIntent(
            action="next_step",
            selectors=["button"],
            texts=["Next"],
            roles=["button"],
            aria_labels=["Next"],
            region="footer-right",
            negative_terms=["Back", "Cancel"],
            threshold=50,
        )
        content_candidate = Candidate(
            locator=object(),
            selector="button-content",
            text="Next",
            role="button",
            aria_label="Next",
            context="",
            box={"x": 120, "y": 120, "width": 120, "height": 40},
        )
        footer_candidate = Candidate(
            locator=object(),
            selector="button-footer",
            text="Next",
            role="button",
            aria_label="Next",
            context="",
            box={"x": 780, "y": 700, "width": 120, "height": 40},
        )

        with tempfile.TemporaryDirectory() as temp_dir:
            healer = LocatorHealer(
                DummyPage(),
                "YouTube",
                memory_path=os.path.join(temp_dir, "memory.json"),
            )
            healer.collect_candidates = lambda _intent: [content_candidate, footer_candidate]

            found = healer.find(intent)

        self.assertIsNotNone(found)
        self.assertEqual(found.selector, "button-footer")


if __name__ == "__main__":
    unittest.main()
