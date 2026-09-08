import os
import tempfile
import unittest
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from starlette.middleware.sessions import SessionMiddleware

from core.auth.router import router as auth_router
from core.auth.service import bootstrap_admin, create_user, seed_rbac
from core.config import Config
from core.data_import.router import router as data_import_router
from core.data_import.service import import_legacy_video_rows
from core.db.base import Base
from core.db.models import MediaAsset, Product
from core.db.session import get_db
from core.excel_utils import LegacyExcelVideoRow


class ExcelImportServiceTests(unittest.TestCase):
    def setUp(self):
        self.tempdir = tempfile.TemporaryDirectory()
        self.project_root = self.tempdir.name
        self.uploads_dir = os.path.join(self.project_root, "uploads")
        os.makedirs(self.uploads_dir, exist_ok=True)
        self.workbook_path = os.path.join(self.project_root, "danh_sach_video.xlsx")
        with open(self.workbook_path, "wb") as handle:
            handle.write(b"excel-import-test-fixture")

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

        self.service_patchers = [
            patch("core.data_import.service.PROJECT_ROOT", self.project_root),
            patch("core.data_import.service.UPLOADS_DIR", self.uploads_dir),
        ]
        for patcher in self.service_patchers:
            patcher.start()

    def tearDown(self):
        for patcher in reversed(self.service_patchers):
            patcher.stop()
        self.db.close()
        self.engine.dispose()
        self.tempdir.cleanup()

    def rows(self, script="Script v1"):
        return [
            LegacyExcelVideoRow(
                row_number=2,
                filename="video-one.mp4",
                script=script,
            )
        ]

    def create_upload(self, filename="video-one.mp4", payload=b"video-data"):
        path = os.path.join(self.uploads_dir, filename)
        with open(path, "wb") as handle:
            handle.write(payload)
        return path

    def test_dry_run_reports_changes_without_writing_database(self):
        self.create_upload()
        result = import_legacy_video_rows(
            self.db,
            self.admin.id,
            self.rows(),
            self.workbook_path,
            dry_run=True,
            sync_media=True,
        )

        self.assertEqual(result["products_created"], 1)
        self.assertEqual(result["media_created"], 1)
        self.assertEqual(self.db.scalar(select(func.count()).select_from(Product)), 0)
        self.assertEqual(self.db.scalar(select(func.count()).select_from(MediaAsset)), 0)

    def test_repeated_import_is_idempotent_and_script_change_updates_product(self):
        self.create_upload()
        first = import_legacy_video_rows(
            self.db,
            self.admin.id,
            self.rows(),
            self.workbook_path,
            dry_run=False,
            sync_media=True,
        )
        self.assertEqual(first["products_created"], 1)
        self.assertEqual(first["media_created"], 1)

        second = import_legacy_video_rows(
            self.db,
            self.admin.id,
            self.rows(),
            self.workbook_path,
            dry_run=False,
            sync_media=True,
        )
        self.assertEqual(second["products_unchanged"], 1)
        self.assertEqual(second["media_unchanged"], 1)
        self.assertEqual(self.db.scalar(select(func.count()).select_from(Product)), 1)
        self.assertEqual(self.db.scalar(select(func.count()).select_from(MediaAsset)), 1)

        changed = import_legacy_video_rows(
            self.db,
            self.admin.id,
            self.rows(script="Script v2"),
            self.workbook_path,
            dry_run=False,
            sync_media=True,
        )
        self.assertEqual(changed["products_updated"], 1)
        product = self.db.scalar(select(Product))
        self.assertEqual(product.source_data["script"], "Script v2")
        self.assertIsNone(product.sku)
        self.assertEqual(product.name, "video-one")

    def test_duplicate_rows_are_skipped_and_missing_media_is_reported(self):
        rows = [
            LegacyExcelVideoRow(2, "missing.mp4", "first"),
            LegacyExcelVideoRow(3, "missing.mp4", "second"),
            LegacyExcelVideoRow(4, "", "empty filename"),
        ]
        result = import_legacy_video_rows(
            self.db,
            self.admin.id,
            rows,
            self.workbook_path,
            dry_run=False,
            sync_media=True,
        )

        self.assertEqual(result["rows_total"], 3)
        self.assertEqual(result["rows_valid"], 1)
        self.assertEqual(result["rows_skipped"], 2)
        self.assertEqual(result["products_created"], 1)
        self.assertEqual(result["media_missing"], 1)
        codes = {issue["code"] for issue in result["issues"]}
        self.assertEqual(
            codes,
            {"DUPLICATE_FILE_VIDEO", "MISSING_FILE_VIDEO", "MEDIA_FILE_MISSING"},
        )


class ExcelImportApiTests(unittest.TestCase):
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
                "viewer@example.com",
                "viewer-password-123",
                "VIEWER",
                "Viewer",
            )

        app = FastAPI()
        app.add_middleware(
            SessionMiddleware,
            secret_key="excel-import-test-secret",
            session_cookie="excel_import_test",
            same_site="strict",
        )
        app.include_router(auth_router)
        app.include_router(data_import_router)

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

    def test_viewer_cannot_import_excel(self):
        self.assertEqual(
            self.login("viewer@example.com", "viewer-password-123").status_code,
            200,
        )
        response = self.client.post(
            "/api/import/excel",
            json={"dry_run": True, "sync_media": False},
        )
        self.assertEqual(response.status_code, 403)


if __name__ == "__main__":
    unittest.main()
