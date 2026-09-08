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
from core.content.service import (
    append_content_version,
    approve_content,
    create_content_item,
    create_media_asset,
    create_product,
    delete_product,
    get_content_item,
    get_product,
    update_product,
)
from core.db.base import Base
from core.db.models import ActivityLog
from core.db.session import get_db
from core.domain_states import ContentStatus


class ContentDomainServiceTests(unittest.TestCase):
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

    def test_product_media_content_version_lifecycle(self):
        product = create_product(
            self.db,
            self.admin.id,
            name="  Test Product  ",
            sku=" sku-001 ",
            description="  Source description  ",
            source_data={"source": "unit-test"},
        )
        self.assertEqual(product.name, "Test Product")
        self.assertEqual(product.sku, "SKU-001")

        asset = create_media_asset(
            self.db,
            self.admin.id,
            product,
            kind="IMAGE",
            source_url="https://example.com/image.jpg",
            sha256="a" * 64,
            metadata={"position": 1},
        )
        self.assertEqual(asset.kind, "image")
        self.assertEqual(asset.product_id, product.id)

        content = create_content_item(
            self.db,
            self.admin.id,
            product,
            title="Launch post",
            body={"caption": "Version 1"},
        )
        self.assertEqual(content.status, ContentStatus.DRAFT.value)
        self.assertEqual(len(content.versions), 1)
        self.assertTrue(content.versions[0].is_current)
        self.assertEqual(content.versions[0].version_number, 1)

        content = approve_content(self.db, self.admin.id, content)
        self.assertEqual(content.status, ContentStatus.APPROVED.value)
        self.assertEqual(content.approved_by_user_id, self.admin.id)

        content = append_content_version(
            self.db,
            self.admin.id,
            content,
            body={"caption": "Version 2"},
            model_name="manual-edit",
        )
        self.assertEqual(content.status, ContentStatus.NEEDS_REVIEW.value)
        self.assertIsNone(content.approved_by_user_id)
        self.assertIsNone(content.approved_at)
        self.assertEqual([v.version_number for v in content.versions], [1, 2])
        current = [v for v in content.versions if v.is_current]
        self.assertEqual(len(current), 1)
        self.assertEqual(current[0].version_number, 2)

        activity_count = self.db.scalar(select(func.count()).select_from(ActivityLog))
        self.assertGreaterEqual(activity_count, 5)

    def test_duplicate_sku_and_media_hash_are_rejected(self):
        product = create_product(self.db, self.admin.id, name="A", sku="sku-duplicate")
        with self.assertRaisesRegex(ValueError, "SKU"):
            create_product(self.db, self.admin.id, name="B", sku="SKU-DUPLICATE")

        create_media_asset(
            self.db,
            self.admin.id,
            product,
            kind="image",
            file_path="C:/tmp/a.jpg",
            sha256="b" * 64,
        )
        with self.assertRaisesRegex(ValueError, "already exists"):
            create_media_asset(
                self.db,
                self.admin.id,
                product,
                kind="image",
                file_path="C:/tmp/b.jpg",
                sha256="b" * 64,
            )

    def test_product_update_and_safe_delete_policy(self):
        product = create_product(self.db, self.admin.id, name="Original", sku="old")
        product = update_product(
            self.db,
            self.admin.id,
            product,
            {"name": "Renamed", "sku": "new", "source_data": {"x": 1}},
        )
        self.assertEqual(product.name, "Renamed")
        self.assertEqual(product.sku, "NEW")
        self.assertEqual(product.source_data, {"x": 1})

        create_content_item(
            self.db,
            self.admin.id,
            product,
            title="Content",
            body={"text": "hello"},
        )
        product = get_product(self.db, product.id)
        with self.assertRaisesRegex(ValueError, "content items"):
            delete_product(self.db, self.admin.id, product)

    def test_scheduled_content_is_edit_locked(self):
        product = create_product(self.db, self.admin.id, name="Locked")
        content = create_content_item(
            self.db,
            self.admin.id,
            product,
            body={"text": "v1"},
        )
        content.status = ContentStatus.SCHEDULED.value
        self.db.commit()
        content = get_content_item(self.db, content.id)

        with self.assertRaisesRegex(ValueError, "Scheduled or published"):
            append_content_version(
                self.db,
                self.admin.id,
                content,
                body={"text": "v2"},
            )


class ContentDomainApiTests(unittest.TestCase):
    def setUp(self):
        self.previous_auth_enforce = Config.AUTH_ENFORCE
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
                "editor@example.com",
                "editor-password-123",
                "EDITOR",
                "Editor",
            )
            create_user(
                db,
                "viewer@example.com",
                "viewer-password-123",
                "VIEWER",
                "Viewer",
            )

        app = FastAPI()
        app.add_middleware(
            SessionMiddleware,
            secret_key="content-domain-test-secret",
            session_cookie="content_domain_test",
            same_site="strict",
        )
        app.include_router(auth_router)
        app.include_router(content_router)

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

    def login(self, email, password):
        return self.client.post(
            "/api/auth/login",
            json={"email": email, "password": password},
        )

    def test_editor_can_manage_and_approve_content(self):
        self.assertEqual(
            self.login("editor@example.com", "editor-password-123").status_code,
            200,
        )
        product_response = self.client.post(
            "/api/products",
            json={"sku": "api-1", "name": "API Product", "source_data": {"row": 1}},
        )
        self.assertEqual(product_response.status_code, 201, product_response.text)
        product_id = product_response.json()["product"]["id"]

        content_response = self.client.post(
            "/api/products/{}/contents".format(product_id),
            json={"title": "Post", "body": {"caption": "v1"}},
        )
        self.assertEqual(content_response.status_code, 201, content_response.text)
        content_id = content_response.json()["content"]["id"]

        approve = self.client.post("/api/contents/{}/approve".format(content_id))
        self.assertEqual(approve.status_code, 200, approve.text)
        self.assertEqual(approve.json()["content"]["status"], "APPROVED")

        new_version = self.client.post(
            "/api/contents/{}/versions".format(content_id),
            json={"body": {"caption": "v2"}},
        )
        self.assertEqual(new_version.status_code, 201, new_version.text)
        payload = new_version.json()["content"]
        self.assertEqual(payload["status"], "NEEDS_REVIEW")
        self.assertEqual(len(payload["versions"]), 2)
        self.assertEqual(
            [item["version_number"] for item in payload["versions"] if item["is_current"]],
            [2],
        )

    def test_viewer_is_read_only(self):
        self.assertEqual(
            self.login("viewer@example.com", "viewer-password-123").status_code,
            200,
        )
        self.assertEqual(self.client.get("/api/products").status_code, 200)
        create = self.client.post(
            "/api/products",
            json={"name": "Viewer cannot create"},
        )
        self.assertEqual(create.status_code, 403)

    def test_unauthenticated_request_is_rejected_when_auth_enforced(self):
        self.assertEqual(self.client.get("/api/products").status_code, 401)


if __name__ == "__main__":
    unittest.main()
