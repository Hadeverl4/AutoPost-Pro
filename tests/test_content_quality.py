import unittest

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
        self.assertEqual(first.algorithm_version, "1.0")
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


if __name__ == "__main__":
    unittest.main()
