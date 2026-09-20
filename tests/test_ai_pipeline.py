import json
import unittest
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from starlette.middleware.sessions import SessionMiddleware
from google.genai import errors as genai_errors

from core.ai_pipeline.router import router as ai_pipeline_router
from core.ai_pipeline.service import (
    PersistentAIPipelineError,
    create_content_and_generate_for_product,
    generate_for_content,
)
from core.ai_service import (
    AIGenerationError,
    AIGenerationResult,
    _clear_model_cooldowns,
    _create_client,
    generate_content_with_metrics,
)
from core.auth.router import router as auth_router
from core.auth.service import bootstrap_admin, create_user, seed_rbac
from core.config import Config
from core.content.service import approve_content
from core.db.base import Base
from core.db.models import (
    AIRequest,
    ActivityLog,
    ContentItem,
    ContentQualityResult,
    ContentVersion,
    GeneratedContent,
    Product,
)
from core.db.session import get_db
from core.domain_states import ContentStatus
from core.models import SocialContent, VideoData


SOCIAL_PAYLOAD = {
    "youtube": {"title": "YT title", "description": "YT description"},
    "tiktok": {"title": "TT title", "description": "TT description"},
    "facebook": {"title": "FB title", "description": "FB description"},
    "instagram": {"title": "IG title", "description": "IG description"},
    "x": {"title": "X title", "description": "X description"},
    "threads": {"title": "TH title", "description": "TH description"},
}


def fake_success_generator(video, prompt_template, client=None, ai_settings=None):
    final_prompt = prompt_template.replace("{video_script}", video.script or "")
    return AIGenerationResult(
        content=SocialContent(**SOCIAL_PAYLOAD),
        model_name=(ai_settings or {}).get("model", "fake-model"),
        final_prompt=final_prompt,
        attempt_count=2,
        latency_ms=321,
        input_tokens=1000,
        output_tokens=500,
    )


def fake_failed_generator(video, prompt_template, client=None, ai_settings=None):
    raise AIGenerationError("synthetic Gemini failure", 3, 1234)


class FakeGeminiResponse:
    def __init__(self):
        self.text = json.dumps(SOCIAL_PAYLOAD)
        self.usage_metadata = SimpleNamespace(
            prompt_token_count=111,
            candidates_token_count=222,
        )


class FakeGeminiModels:
    def generate_content(self, **kwargs):
        return FakeGeminiResponse()


class FakeGeminiClient:
    def __init__(self):
        self.models = FakeGeminiModels()


class FallbackGeminiModels:
    def __init__(self):
        self.calls = []

    def generate_content(self, **kwargs):
        model = kwargs.get("model")
        self.calls.append(model)
        if model == "broken-primary":
            raise genai_errors.ServerError(
                500,
                {"error": {"code": 500, "message": "internal", "status": "INTERNAL"}},
            )
        return FakeGeminiResponse()


class FallbackGeminiClient:
    def __init__(self):
        self.models = FallbackGeminiModels()


class ThreeStageFallbackGeminiModels:
    def __init__(self):
        self.calls = []

    def generate_content(self, **kwargs):
        model = kwargs.get("model")
        self.calls.append(model)
        if model in {"primary", "secondary"}:
            raise genai_errors.ServerError(
                503,
                {"error": {"code": 503, "message": "high demand", "status": "UNAVAILABLE"}},
            )
        return FakeGeminiResponse()


class ThreeStageFallbackGeminiClient:
    def __init__(self):
        self.models = ThreeStageFallbackGeminiModels()


class AuthFailGeminiModels:
    def __init__(self):
        self.calls = []

    def generate_content(self, **kwargs):
        self.calls.append(kwargs.get("model"))
        raise genai_errors.ClientError(
            403,
            {
                "error": {
                    "code": 403,
                    "message": "API key lacks permission",
                    "status": "PERMISSION_DENIED",
                }
            },
        )


class AuthFailGeminiClient:
    def __init__(self):
        self.models = AuthFailGeminiModels()


class AIServiceMetricsTests(unittest.TestCase):
    def setUp(self):
        _clear_model_cooldowns()

    def tearDown(self):
        _clear_model_cooldowns()

    def test_generate_content_with_metrics_extracts_usage_and_preserves_prompt(self):
        result = generate_content_with_metrics(
            VideoData(filename="video.mp4", script="source script"),
            "Write from: {video_script}",
            client=FakeGeminiClient(),
            ai_settings={"api_key": "test-key", "model": "fake-model"},
        )
        self.assertEqual(result.content.youtube.title, "YT title")
        self.assertEqual(result.model_name, "fake-model")
        self.assertEqual(result.final_prompt, "Write from: source script")
        self.assertEqual(result.attempt_count, 1)
        self.assertEqual(result.input_tokens, 111)
        self.assertEqual(result.output_tokens, 222)
        self.assertGreaterEqual(result.latency_ms, 0)

    def test_server_error_switches_to_fallback_model(self):
        client = FallbackGeminiClient()
        result = generate_content_with_metrics(
            VideoData(filename="video.mp4", script="source script"),
            "Write from: {video_script}",
            client=client,
            ai_settings={
                "api_key": "test-key",
                "model": "broken-primary",
                "fallback_model": "healthy-fallback",
            },
        )
        self.assertEqual(client.models.calls, ["broken-primary", "healthy-fallback"])
        self.assertEqual(result.model_name, "healthy-fallback")
        self.assertEqual(result.attempt_count, 2)

    def test_next_video_skips_model_still_in_cooldown(self):
        client = FallbackGeminiClient()
        settings = {
            "api_key": "test-key",
            "model": "broken-primary",
            "fallback_model": "healthy-fallback",
            "tertiary_model": "third-model",
            "model_cooldown_seconds": 60,
        }

        first = generate_content_with_metrics(
            VideoData(filename="video-1.mp4", script="source script"),
            "Write from: {video_script}",
            client=client,
            ai_settings=settings,
        )
        second = generate_content_with_metrics(
            VideoData(filename="video-2.mp4", script="source script"),
            "Write from: {video_script}",
            client=client,
            ai_settings=settings,
        )

        self.assertEqual(first.model_name, "healthy-fallback")
        self.assertEqual(second.model_name, "healthy-fallback")
        self.assertEqual(second.attempt_count, 1)
        self.assertEqual(
            client.models.calls,
            ["broken-primary", "healthy-fallback", "healthy-fallback"],
        )

    def test_provider_errors_rotate_through_three_models(self):
        client = ThreeStageFallbackGeminiClient()
        result = generate_content_with_metrics(
            VideoData(filename="video.mp4", script="source script"),
            "Write from: {video_script}",
            client=client,
            ai_settings={
                "api_key": "test-key",
                "model": "primary",
                "fallback_model": "secondary",
                "tertiary_model": "tertiary",
            },
        )
        self.assertEqual(client.models.calls, ["primary", "secondary", "tertiary"])
        self.assertEqual(result.model_name, "tertiary")
        self.assertEqual(result.attempt_count, 3)

    def test_auth_error_stops_immediately_without_fallback(self):
        client = AuthFailGeminiClient()
        with self.assertRaises(AIGenerationError) as context:
            generate_content_with_metrics(
                VideoData(filename="video.mp4", script="source script"),
                "Write from: {video_script}",
                client=client,
                ai_settings={
                    "api_key": "test-key",
                    "model": "primary",
                    "fallback_model": "fallback",
                },
            )
        error = context.exception
        self.assertEqual(client.models.calls, ["primary"])
        self.assertEqual(error.attempt_count, 1)
        self.assertEqual(error.error_code, "AUTH_OR_PERMISSION")
        self.assertEqual(error.model_name, "primary")
        self.assertIn("API key", str(error))

    def test_created_sdk_client_disables_hidden_retries_and_sets_http_timeout(self):
        with patch("core.ai_service.genai.Client") as client_factory:
            _create_client("test-key")
        kwargs = client_factory.call_args.kwargs
        http_options = kwargs["http_options"]
        self.assertEqual(http_options.timeout, 35000)
        self.assertEqual(http_options.retry_options.attempts, 1)


class PersistentAIPipelineServiceTests(unittest.TestCase):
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
        self.old_input_rate = Config.AI_INPUT_COST_USD_PER_1M_TOKENS
        self.old_output_rate = Config.AI_OUTPUT_COST_USD_PER_1M_TOKENS
        Config.AI_INPUT_COST_USD_PER_1M_TOKENS = "2.00"
        Config.AI_OUTPUT_COST_USD_PER_1M_TOKENS = "4.00"

        self.product = Product(
            name="Imported Product",
            sku=None,
            description="Product description",
            source_data={
                "file_video": "video-source.mp4",
                "script": "legacy Excel script",
            },
        )
        self.db.add(self.product)
        self.db.commit()
        self.db.refresh(self.product)

    def tearDown(self):
        Config.AI_INPUT_COST_USD_PER_1M_TOKENS = self.old_input_rate
        Config.AI_OUTPUT_COST_USD_PER_1M_TOKENS = self.old_output_rate
        self.db.close()
        self.engine.dispose()

    def settings(self):
        return {"api_key": "test-key", "model": "fake-model"}

    def test_product_generation_persists_request_result_version_and_cost(self):
        outcome = create_content_and_generate_for_product(
            self.db,
            None,
            self.product,
            (
                "Product={product_name}; desc={product_description}; "
                "file={video_filename}; script={video_script}"
            ),
            generator=fake_success_generator,
            ai_settings=self.settings(),
        )

        self.assertEqual(outcome.content_item.status, ContentStatus.NEEDS_REVIEW.value)
        self.assertEqual(outcome.content_version.version_number, 1)
        self.assertTrue(outcome.content_version.is_current)
        self.assertEqual(outcome.content_version.model_name, "fake-model")
        self.assertEqual(outcome.generated_content.validation_status, "VALIDATED")
        self.assertEqual(outcome.generated_content.payload["youtube"]["title"], "YT title")

        request = outcome.ai_request
        self.assertEqual(request.status, "SUCCESS")
        self.assertEqual(request.attempt_count, 2)
        self.assertEqual(request.latency_ms, 321)
        self.assertEqual(request.input_tokens, 1000)
        self.assertEqual(request.output_tokens, 500)
        self.assertEqual(request.estimated_cost, Decimal("0.004000"))
        self.assertEqual(len(request.prompt_hash), 64)
        self.assertIn("Imported Product", request.prompt_text)
        self.assertIn("Product description", request.prompt_text)
        self.assertIn("video-source.mp4", request.prompt_text)
        self.assertIn("legacy Excel script", request.prompt_text)

        self.assertEqual(
            self.db.scalar(select(func.count()).select_from(AIRequest)), 1
        )
        self.assertEqual(
            self.db.scalar(select(func.count()).select_from(GeneratedContent)), 1
        )
        self.assertEqual(
            self.db.scalar(select(func.count()).select_from(ContentVersion)), 1
        )
        self.assertEqual(
            self.db.scalar(select(func.count()).select_from(ContentQualityResult)), 1
        )
        actions = set(self.db.scalars(select(ActivityLog.action)).all())
        self.assertIn("ai.content.create", actions)
        self.assertIn("ai.generate.success", actions)
        self.assertIn("content.quality.evaluate", actions)

    def test_quality_failure_does_not_reclassify_committed_ai_success(self):
        with patch(
            "core.ai_pipeline.service.evaluate_content_version",
            side_effect=RuntimeError("synthetic quality failure"),
        ):
            outcome = create_content_and_generate_for_product(
                self.db,
                None,
                self.product,
                "Prompt {video_script}",
                generator=fake_success_generator,
                ai_settings=self.settings(),
            )

        self.assertEqual(outcome.ai_request.status, "SUCCESS")
        self.assertEqual(outcome.content_item.status, ContentStatus.NEEDS_REVIEW.value)
        self.assertEqual(
            self.db.scalar(select(func.count()).select_from(ContentVersion)), 1
        )
        self.assertEqual(
            self.db.scalar(select(func.count()).select_from(ContentQualityResult)), 0
        )
        actions = set(self.db.scalars(select(ActivityLog.action)).all())
        self.assertIn("content.quality.skipped", actions)

    def test_regeneration_creates_new_version_and_invalidates_approval(self):
        first = create_content_and_generate_for_product(
            self.db,
            None,
            self.product,
            "First {video_script}",
            generator=fake_success_generator,
            ai_settings=self.settings(),
        )
        content = approve_content(self.db, None, first.content_item)
        self.assertEqual(content.status, ContentStatus.APPROVED.value)
        self.assertIsNotNone(content.approved_at)

        second = generate_for_content(
            self.db,
            None,
            content,
            "Second {video_script}",
            generator=fake_success_generator,
            ai_settings=self.settings(),
        )
        self.assertEqual(second.content_item.status, ContentStatus.NEEDS_REVIEW.value)
        self.assertIsNone(second.content_item.approved_at)
        versions = list(
            self.db.scalars(
                select(ContentVersion)
                .where(ContentVersion.content_item_id == content.id)
                .order_by(ContentVersion.version_number)
            ).all()
        )
        self.assertEqual([item.version_number for item in versions], [1, 2])
        self.assertEqual(
            [item.version_number for item in versions if item.is_current], [2]
        )

    def test_failed_generation_keeps_traceable_ai_request_without_version(self):
        with self.assertRaises(PersistentAIPipelineError) as context:
            create_content_and_generate_for_product(
                self.db,
                None,
                self.product,
                "Fail {video_script}",
                generator=fake_failed_generator,
                ai_settings=self.settings(),
            )

        error = context.exception
        self.assertEqual(error.request_status, "FAILED")
        request = self.db.get(AIRequest, error.ai_request_id)
        self.assertIsNotNone(request)
        self.assertEqual(request.status, "FAILED")
        self.assertEqual(request.attempt_count, 3)
        self.assertEqual(request.latency_ms, 1234)
        self.assertIn("synthetic Gemini failure", request.error_message)
        self.assertEqual(
            self.db.scalar(select(func.count()).select_from(ContentVersion)), 0
        )
        content = self.db.get(ContentItem, error.content_item_id)
        self.assertEqual(content.status, ContentStatus.DRAFT.value)

    def test_scheduled_content_is_rejected_before_ai_request_is_created(self):
        content = ContentItem(
            product_id=self.product.id,
            title="Locked",
            source_text="script",
            status=ContentStatus.SCHEDULED.value,
        )
        self.db.add(content)
        self.db.commit()
        with self.assertRaisesRegex(ValueError, "Scheduled or published"):
            generate_for_content(
                self.db,
                None,
                content,
                "Prompt {video_script}",
                generator=fake_success_generator,
                ai_settings=self.settings(),
            )
        self.assertEqual(
            self.db.scalar(select(func.count()).select_from(AIRequest)), 0
        )


class AIPipelineRbacTests(unittest.TestCase):
    def setUp(self):
        self.old_auth = Config.AUTH_ENFORCE
        Config.AUTH_ENFORCE = True
        self.engine = create_engine(
            "sqlite+pysqlite:///:memory:",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
            future=True,
        )
        Base.metadata.create_all(self.engine)
        self.SessionLocal = sessionmaker(
            bind=self.engine,
            autoflush=False,
            expire_on_commit=False,
            future=True,
        )
        with self.SessionLocal() as db:
            seed_rbac(db)
            bootstrap_admin(db, "admin@example.com", "admin-password-123", "Admin")
            create_user(
                db,
                "viewer@example.com",
                "viewer-password-123",
                "VIEWER",
                "Viewer",
            )
            product = Product(
                name="RBAC Product",
                source_data={"file_video": "rbac.mp4", "script": "script"},
            )
            db.add(product)
            db.commit()
            self.product_id = product.id

        app = FastAPI()
        app.add_middleware(
            SessionMiddleware,
            secret_key="ai-pipeline-test-secret",
            session_cookie="ai_pipeline_test",
            same_site="strict",
        )
        app.include_router(auth_router)
        app.include_router(ai_pipeline_router)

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
        Config.AUTH_ENFORCE = self.old_auth

    def test_viewer_cannot_trigger_ai_generation(self):
        login = self.client.post(
            "/api/auth/login",
            json={"email": "viewer@example.com", "password": "viewer-password-123"},
        )
        self.assertEqual(login.status_code, 200)
        response = self.client.post(
            "/api/products/{}/ai-generate".format(self.product_id),
            json={"prompt": "Prompt {video_script}"},
        )
        self.assertEqual(response.status_code, 403)


if __name__ == "__main__":
    unittest.main()
