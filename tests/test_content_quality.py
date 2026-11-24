import unittest
from types import SimpleNamespace

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from starlette.middleware.sessions import SessionMiddleware

from core.auth.router import router as auth_router
from core.auth.service import bootstrap_admin, create_user, seed_rbac
from core.config import Config
from core.content.router import router as content_router
from core.content.service import create_content_item, create_product, get_content_item
from core.content_quality.algorithm import (
    evaluate_quality,
    keyword_coverage_score,
    tfidf_cosine_similarity,
)
from core.content_quality.router import router as quality_router
from core.content_quality.service import evaluate_content_version
from core.db.base import Base
from core.db.models import ContentQualityResult
from core.db.session import get_db


# Scores must not depend on the scripts saved on this machine (core/video_drafts.json):
# the library corpus is switched off here; tests that need one build it themselves.
_CORPUS_PATCHES = []
from core.content_quality.corpus import library_corpus as _real_library_corpus  # noqa: E402


def setUpModule():
    from unittest.mock import patch as _patch
    _CORPUS_PATCHES[:] = [_patch("core.content_quality.corpus.library_corpus", return_value=None),
                          _patch("core.content_quality.router.library_corpus", return_value=None)]
    for item in _CORPUS_PATCHES:
        item.start()


def tearDownModule():
    for item in _CORPUS_PATCHES:
        item.stop()



class ContentQualityAlgorithmTests(unittest.TestCase):
    def test_related_text_scores_higher_than_unrelated_text(self):
        source = "visceral fat can affect insulin sensitivity and metabolic health"
        related = "insulin sensitivity and visceral fat are important for metabolic health"
        unrelated = "camera lenses improve landscape photography in bright sunlight"

        related_score = tfidf_cosine_similarity(source, related)
        unrelated_score = tfidf_cosine_similarity(source, unrelated)

        self.assertGreater(related_score, unrelated_score)
        self.assertGreater(related_score, 0.25)

    def test_keyword_coverage_and_weight_renormalization(self):
        body = {
            "youtube": {
                "title": "Insulin and visceral fat",
                "description": "Learn how visceral fat affects insulin sensitivity.",
            }
        }
        result = evaluate_quality(
            "visceral fat insulin sensitivity metabolic health",
            body,
            keywords=["visceral fat", "insulin", "missing keyword"],
        )
        self.assertAlmostEqual(result.keyword_coverage, 66.67, places=2)
        self.assertIn("keyword_coverage", result.details["effective_weights"])
        self.assertGreaterEqual(result.platform_compliance, 75.0)

        no_keywords = evaluate_quality(
            "visceral fat insulin sensitivity metabolic health",
            body,
            keywords=[],
        )
        self.assertIsNone(no_keywords.keyword_coverage)
        self.assertNotIn("keyword_coverage", no_keywords.details["effective_weights"])

    def test_platform_compliance_penalizes_empty_platform_and_long_x_post(self):
        result = evaluate_quality(
            "sleep energy health",
            {
                "youtube": {"title": "Sleep energy", "description": "sleep health"},
                "tiktok": {"description": ""},
                "x": {"description": "sleep " + ("x" * 300)},
            },
        )
        details = result.details["platforms"]
        self.assertEqual(details["tiktok"]["score"], 0.0)
        self.assertFalse(details["x"]["within_internal_review_limit"])
        self.assertLess(result.platform_compliance, 100.0)

    def test_keyword_coverage_is_measured_per_platform(self):
        result = evaluate_quality(
            "cat video grooming advice",
            {"youtube": {"title": "cat grooming", "description": "grooming cats"},
             "tiktok": {"description": "funny animals"}},
            keywords=["cat", "grooming"],
        )
        self.assertEqual(result.keyword_coverage, 50.0)
        self.assertEqual(result.details["keyword_coverage_by_platform"]["youtube"], 100.0)
        self.assertEqual(result.details["keyword_coverage_by_platform"]["tiktok"], 0.0)
        self.assertEqual(result.details["score_bands"]["good_from"], 75)


class ContentQualityServiceTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite+pysqlite:///:memory:", future=True)
        Base.metadata.create_all(self.engine)
        self.SessionLocal = sessionmaker(
            bind=self.engine,
            autoflush=False,
            expire_on_commit=False,
            future=True,
        )
        self.db = self.SessionLocal()
        seed_rbac(self.db)
        self.admin = bootstrap_admin(
            self.db,
            "admin@example.com",
            "admin-password-123",
            "Admin",
        )

    def tearDown(self):
        self.db.close()
        self.engine.dispose()

    def _content(self):
        product = create_product(
            self.db,
            self.admin.id,
            name="Metabolic video",
            source_data={
                "script": "Visceral fat can reduce insulin sensitivity and affect metabolic health.",
                "keywords": ["visceral fat", "insulin sensitivity"],
            },
        )
        return create_content_item(
            self.db,
            self.admin.id,
            product,
            title="Generated marketing content",
            source_text="Visceral fat can reduce insulin sensitivity and affect metabolic health.",
            body={
                "youtube": {
                    "title": "Visceral fat and insulin sensitivity",
                    "description": "Understand how visceral fat may affect insulin sensitivity and metabolic health.",
                },
                "tiktok": {
                    "title": "",
                    "description": "Visceral fat and insulin sensitivity explained simply.",
                },
            },
        )

    def test_evaluation_is_persisted_and_idempotent(self):
        content = self._content()
        first = evaluate_content_version(self.db, self.admin.id, content)
        content = get_content_item(self.db, content.id)
        second = evaluate_content_version(self.db, self.admin.id, content)

        self.assertEqual(first.id, second.id)
        self.assertEqual(first.algorithm_name, "TFIDF_COSINE_CONTENT_RELEVANCE")
        self.assertEqual(first.algorithm_version, "1.3")
        self.assertGreater(float(first.relevance_score), 0.0)
        self.assertAlmostEqual(float(first.keyword_coverage), 100.0, places=2)
        self.assertIn(first.status, {"PASS", "NEEDS_REVIEW"})
        count = self.db.scalar(select(func.count()).select_from(ContentQualityResult))
        self.assertEqual(count, 1)

    def test_new_keyword_configuration_creates_new_evaluation(self):
        content = self._content()
        first = evaluate_content_version(
            self.db, self.admin.id, content, keywords=["visceral fat"]
        )
        content = get_content_item(self.db, content.id)
        second = evaluate_content_version(
            self.db, self.admin.id, content, keywords=["unrelated"]
        )
        self.assertNotEqual(first.id, second.id)


class ContentQualityApiTests(unittest.TestCase):
    def setUp(self):
        self.previous_auth_enforce = Config.AUTH_ENFORCE
        Config.AUTH_ENFORCE = True
        self.engine = create_engine(
            "sqlite+pysqlite:///:memory:",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
            future=True,
        )
        self.SessionLocal = sessionmaker(
            bind=self.engine,
            autoflush=False,
            expire_on_commit=False,
            future=True,
        )
        Base.metadata.create_all(self.engine)
        with self.SessionLocal() as db:
            seed_rbac(db)
            admin = bootstrap_admin(
                db, "admin@example.com", "admin-password-123", "Admin"
            )
            create_user(
                db,
                "viewer@example.com",
                "viewer-password-123",
                "VIEWER",
                "Viewer",
            )
            product = create_product(
                db,
                admin.id,
                name="Demo",
                source_data={"script": "healthy sleep improves daily energy"},
            )
            content = create_content_item(
                db,
                admin.id,
                product,
                source_text="healthy sleep improves daily energy",
                body={
                    "youtube": {
                        "title": "Healthy sleep and energy",
                        "description": "Better sleep can support daily energy.",
                    }
                },
            )
            self.content_id = str(content.id)

        app = FastAPI()
        app.add_middleware(
            SessionMiddleware,
            secret_key="quality-test-secret",
            session_cookie="quality_test",
            same_site="strict",
        )
        app.include_router(auth_router)
        app.include_router(content_router)
        app.include_router(quality_router)

        def override_get_db():
            db = self.SessionLocal()
            try:
                yield db
            finally:
                db.close()

        app.dependency_overrides[get_db] = override_get_db
        self.client = TestClient(app)

    def tearDown(self):
        self.client.close()
        self.engine.dispose()
        Config.AUTH_ENFORCE = self.previous_auth_enforce

    def _login(self, email, password):
        return self.client.post(
            "/api/auth/login",
            json={"email": email, "password": password},
        )

    def test_editor_or_admin_can_run_quality_check_and_result_appears_in_content(self):
        self.assertEqual(
            self._login("admin@example.com", "admin-password-123").status_code,
            200,
        )
        response = self.client.post(
            "/api/contents/{}/quality-check".format(self.content_id),
            json={"keywords": ["sleep", "energy"]},
        )
        self.assertEqual(response.status_code, 200, response.text)
        quality = response.json()["quality"]
        self.assertEqual(quality["algorithm_name"], "TFIDF_COSINE_CONTENT_RELEVANCE")
        self.assertEqual(quality["keyword_coverage"], 100.0)

        detail = self.client.get("/api/contents/{}".format(self.content_id))
        self.assertEqual(detail.status_code, 200, detail.text)
        current = [
            item
            for item in detail.json()["content"]["versions"]
            if item["is_current"]
        ][0]
        self.assertIsNotNone(current["quality"])
        self.assertEqual(current["quality"]["id"], quality["id"])

    def test_admin_can_evaluate_raw_batch_card_without_persisting_content(self):
        self.assertEqual(
            self._login("admin@example.com", "admin-password-123").status_code,
            200,
        )
        response = self.client.post(
            "/api/content-quality/evaluate",
            json={
                "source_text": "healthy sleep improves daily energy",
                "body": {
                    "youtube": {
                        "title": "Healthy sleep and energy",
                        "description": "Better sleep can support daily energy.",
                    }
                },
                "keywords": ["sleep", "energy"],
            },
        )
        self.assertEqual(response.status_code, 200, response.text)
        quality = response.json()["quality"]
        self.assertEqual(quality["algorithm_name"], "TFIDF_COSINE_CONTENT_RELEVANCE")
        self.assertEqual(quality["keyword_coverage"], 100.0)
        self.assertGreater(quality["relevance_score"], 0.0)

    def test_viewer_can_read_history_but_cannot_run_evaluation(self):
        self.assertEqual(
            self._login("viewer@example.com", "viewer-password-123").status_code,
            200,
        )
        run = self.client.post(
            "/api/contents/{}/quality-check".format(self.content_id),
            json={},
        )
        self.assertEqual(run.status_code, 403)
        history = self.client.get(
            "/api/contents/{}/quality-results".format(self.content_id)
        )
        self.assertEqual(history.status_code, 200)
        raw = self.client.post(
            "/api/content-quality/evaluate",
            json={
                "source_text": "source",
                "body": {"youtube": {"description": "source"}},
            },
        )
        self.assertEqual(raw.status_code, 403)



class ScoringReviewRegressionTests(unittest.TestCase):
    """Fixes from the 2026-11-10 scoring review: NFC, whole-word keywords, limits, gate parity."""
    SCRIPT = "Hướng dẫn nấu nồi chiên không dầu cho món gà giòn tại nhà, mẹo giữ thịt mềm"
    TEXT = "Gà giòn bằng nồi chiên không dầu tại nhà, giữ thịt mềm với mẹo đơn giản #nauan"

    def test_decomposed_vietnamese_scores_like_composed(self):
        import unicodedata
        from core.content_quality.algorithm import tokenize
        self.assertEqual(tokenize(unicodedata.normalize("NFD", "Việt Nam sức khỏe")), ["việt", "nam", "sức", "khỏe"])
        composed = evaluate_quality(self.SCRIPT, {"tiktok": {"description": self.TEXT}}, ["gà giòn"])
        decomposed = evaluate_quality(unicodedata.normalize("NFD", self.SCRIPT),
                                      {"tiktok": {"description": unicodedata.normalize("NFD", self.TEXT)}},
                                      [unicodedata.normalize("NFD", "gà giòn")])
        self.assertEqual(composed.overall_score, decomposed.overall_score)

    def test_keywords_match_whole_words_only(self):
        from core.content_quality.algorithm import keyword_coverage_score
        self.assertEqual(keyword_coverage_score("Hẹn gặp lại các bạn vào ngày mai", ["ai"]), 0.0)
        self.assertEqual(keyword_coverage_score("Dùng AI để viết mô tả", ["ai"]), 100.0)

    def test_platform_limits_and_required_fields(self):
        threads = evaluate_quality(self.SCRIPT, {"threads": {"description": self.TEXT + " x" * 300}})
        self.assertEqual(threads.platform_compliance, 75.0)
        title = evaluate_quality(self.SCRIPT, {"youtube": {"title": "t" * 101, "description": self.TEXT}})
        self.assertEqual(title.platform_compliance, 75.0)
        # Non-YouTube posts carry an empty title in the content model; it is not a missing field.
        tiktok = evaluate_quality(self.SCRIPT, {"tiktok": {"title": "", "description": self.TEXT}})
        self.assertEqual(tiktok.platform_compliance, 100.0)

    def test_editor_and_approval_gate_agree(self):
        from core.content_review import quality
        content = {name: {"title": "", "description": self.TEXT if name == "tiktok" else ""}
                   for name in ("youtube", "tiktok", "facebook", "instagram", "x", "threads")}
        editor = evaluate_quality(self.SCRIPT, {"tiktok": {"description": self.TEXT}}, ["nồi chiên không dầu"])
        gate = quality(self.SCRIPT, content, ["tiktok"], ["nồi chiên không dầu"])
        self.assertEqual(round(editor.overall_score, 1), gate["overall"])
        self.assertEqual(editor.platform_compliance, gate["platform"])

    def test_gate_band_uses_the_rounded_score(self):
        from unittest.mock import patch
        from core import content_review
        fake = SimpleNamespace(overall_score=49.96, relevance_score=50.0, keyword_coverage=None,
                               platform_compliance=100.0, details={})
        with patch.object(content_review, "evaluate_quality", return_value=fake):
            result = content_review.quality("script", {"tiktok": {"description": "x"}})
        self.assertEqual((result["overall"], result["band"]), (50.0, "fair"))



class TfidfV13Tests(unittest.TestCase):
    """Syllable pairs, library IDF and the copy check (algorithm 1.3)."""
    SCRIPT = ("Hôm nay mình hướng dẫn các bạn làm gà chiên giòn bằng nồi chiên không dầu tại nhà, "
              "mẹo giữ thịt mềm và da giòn lâu")
    GOOD = "Gà chiên giòn bằng nồi chiên không dầu: mẹo giữ thịt mềm, da giòn lâu ngay tại nhà #nauan"
    LIBRARY = ["Hướng dẫn các bạn nấu ăn tại nhà hôm nay", "Các bạn ơi hôm nay mình làm bánh",
               "Hôm nay các bạn cùng mình đi chợ", "Mẹo nấu ăn nhanh cho các bạn", "Hôm nay mình review nồi cơm điện"]

    def test_terms_add_syllable_pairs_within_a_phrase(self):
        from core.content_quality.algorithm import terms
        found = terms("Nồi chiên không dầu, #nồi_chiên giòn")
        self.assertIn("nồi chiên", found)
        self.assertIn("không dầu", found)
        self.assertNotIn("dầu nồi", found)  # The comma and # end the phrase.
        self.assertNotIn("không", found)    # Stop word alone is dropped; the pair keeps it.
        self.assertNotIn("của các", terms("của các"))  # A pair of stop words is dropped.

    def test_library_idf_used_from_five_scripts(self):
        from core.content_quality.algorithm import Corpus
        small = evaluate_quality(self.SCRIPT, {"tiktok": {"description": self.GOOD}}, corpus=Corpus(self.LIBRARY[:3]))
        self.assertEqual(small.details["idf_source"], {"mode": "pair", "documents": 2})
        library = evaluate_quality(self.SCRIPT, {"tiktok": {"description": self.GOOD}}, corpus=Corpus(self.LIBRARY))
        self.assertEqual(library.details["idf_source"], {"mode": "library", "documents": 6})
        # Words every script shares ("hôm nay", "các bạn") weigh less, so on-topic text scores higher.
        self.assertGreater(library.relevance_score, small.relevance_score)
        off = evaluate_quality(self.SCRIPT, {"tiktok": {"description": "Cá kho tộ đậm đà chuẩn vị miền Tây #nauan"}},
                               corpus=Corpus(self.LIBRARY))
        self.assertEqual(off.relevance_score, 0.0)

    def test_copied_script_is_flagged_but_not_rescored(self):
        copy = "Hôm nay mình hướng dẫn các bạn làm gà chiên giòn bằng nồi chiên không dầu tại nhà"
        result = evaluate_quality(self.SCRIPT, {"tiktok": {"description": copy}})
        self.assertEqual(result.details["copied_platforms"], ["tiktok"])
        self.assertIn("COPIED_FROM_SCRIPT", result.details["warnings"])
        own = evaluate_quality(self.SCRIPT, {"tiktok": {"description": self.GOOD}})
        self.assertEqual(own.details["copied_platforms"], [])
        short = evaluate_quality(self.SCRIPT, {"tiktok": {"description": "gà chiên giòn"}})
        self.assertIsNone(short.details["script_overlap_by_platform"]["tiktok"])  # Too short to judge.

    def test_library_corpus_reads_drafts_and_rebuilds_on_change(self):
        import json
        import tempfile
        from pathlib import Path
        from unittest.mock import patch
        from core import video_drafts
        from core.content_quality import corpus as corpus_module
        store = Path(tempfile.mkdtemp()) / "video_drafts.json"
        store.write_text(json.dumps({"a.mp4": {"script": "một"}, "b.mp4": {"script": " "}, "c.mp4": {"yt_title": "x"}}), encoding="utf-8")
        with patch.object(video_drafts, "STORE", store), patch.dict(corpus_module._cache, {"key": None, "corpus": None}):
            first = _real_library_corpus()
            self.assertEqual(first.size, 1)
            self.assertIs(_real_library_corpus(), first)  # Cached while the file is unchanged.
            store.write_text(json.dumps({"a.mp4": {"script": "một"}, "b.mp4": {"script": "hai"}}), encoding="utf-8")
            self.assertEqual(_real_library_corpus().size, 2)

    def test_approval_asks_to_confirm_copied_content(self):
        from unittest.mock import patch
        from core import content_review
        copied = {"overall": 80.0, "relevance": 90.0, "keywords": None, "platform": 100.0, "band": "good",
                  "warnings": ["COPIED_FROM_SCRIPT"], "copied": True}
        video = {"filename": "clip.mp4", "script": "s",
                 "content": {name: {"title": "", "description": "d"} for name in ("youtube", "tiktok", "facebook", "instagram", "x", "threads")}}
        with patch.object(content_review, "quality", return_value=copied), \
             patch.object(content_review, "_load", return_value={}), patch.object(content_review, "_save"), \
             patch.object(content_review, "_with_platforms", side_effect=lambda owner, videos: [(v, set()) for v in videos]):
            with self.assertRaisesRegex(ValueError, "chép nguyên kịch bản"):
                content_review.approve("me", [video])
            content_review.approve("me", [video], confirm_low=["clip.mp4"])


if __name__ == "__main__":
    unittest.main()
