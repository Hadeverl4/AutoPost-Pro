import unittest

from sqlalchemy import create_engine
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from core.db.base import Base
from core.db.models import ContentItem, PlatformAccount, Product, PublishTask, Role, User
from core.domain_states import (
    ContentStatus,
    PlatformAccountStatus,
    PublishingMode,
    PublishTaskStatus,
)


EXPECTED_TABLES = {
    "activity_logs",
    "ai_requests",
    "content_items",
    "content_quality_results",
    "content_versions",
    "generated_contents",
    "media_assets",
    "permissions",
    "platform_accounts",
    "products",
    "publish_attempts",
    "publish_results",
    "publish_tasks",
    "role_permissions",
    "roles",
    "schedule_targets",
    "schedules",
    "support_messages",
    "support_tickets",
    "users",
}


class DatabaseSchemaTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite+pysqlite:///:memory:")
        Base.metadata.create_all(self.engine)
        self.session = Session(self.engine)

    def tearDown(self):
        self.session.close()
        self.engine.dispose()

    def test_expected_klcn_tables_are_registered(self):
        self.assertEqual(set(Base.metadata.tables), EXPECTED_TABLES)

    def test_core_workflow_entities_can_be_persisted(self):
        role = Role(name="admin")
        user = User(email="admin@example.test", password_hash="test-hash", role=role)
        product = Product(name="Demo product", created_by=user)
        content = ContentItem(product=product, title="Demo content")
        account = PlatformAccount(
            user=user,
            platform="youtube",
            external_account_id="demo-channel",
        )
        task = PublishTask(
            content_item=content,
            platform_account=account,
            idempotency_key="youtube:demo-content:v1",
        )

        self.session.add(task)
        self.session.commit()

        self.assertIsNotNone(task.id)
        self.assertEqual(content.status, ContentStatus.DRAFT.value)
        self.assertEqual(account.publishing_mode, PublishingMode.ASSISTED.value)
        self.assertEqual(account.status, PlatformAccountStatus.ACTIVE.value)
        self.assertEqual(account.health_details, {})
        self.assertEqual(account.consecutive_failures, 0)
        self.assertEqual(task.status, PublishTaskStatus.PENDING.value)
        self.assertEqual(task.attempt_count, 0)
        self.assertEqual(task.max_attempts, 3)

    def test_publish_task_idempotency_key_is_unique(self):
        role = Role(name="operator")
        user = User(email="operator@example.test", password_hash="test-hash", role=role)
        product = Product(name="Product", created_by=user)
        content = ContentItem(product=product)
        account = PlatformAccount(user=user, platform="youtube", external_account_id="channel")
        first = PublishTask(
            content_item=content,
            platform_account=account,
            idempotency_key="same-key",
        )

        self.session.add(first)
        self.session.commit()

        second = PublishTask(
            content_item=content,
            platform_account=account,
            idempotency_key="same-key",
        )
        self.session.add(second)
        with self.assertRaises(IntegrityError):
            self.session.commit()
        self.session.rollback()


if __name__ == "__main__":
    unittest.main()
