import contextlib
import io
import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from tools import bootstrap_qa_admin as qa


class QaAdminBootstrapSafetyTests(unittest.TestCase):
    def test_fixed_test_identity_and_no_production_url(self):
        self.assertEqual(qa.QA_DATABASE, "autopost_klcn_qa")
        self.assertEqual(qa.QA_ADMIN_EMAIL, "qa-admin-01@example.invalid")
        self.assertNotIn("autopost_pro", qa.QA_URL_NO_PASSWORD)

    def test_admin_password_requirement(self):
        qa.validate_admin_password("newStrongAdminPass!2026", "newStrongAdminPass!2026", "dbOnly")
        for pw, confirm, dbpw in (
            ("short", "short", "different"),
            ("A"*257, "A"*257, "different"),
            ("A"*16, "B"*16, "different"),
            ("A"*16, "A"*16, "A"*16),
        ):
            with self.subTest(pw_length=len(pw)), self.assertRaises(ValueError):
                qa.validate_admin_password(pw, confirm, dbpw)

    def test_identity_guard_delegates_to_exact_qa_validation(self):
        db = MagicMock()
        db.execute.return_value.one.return_value = (
            "autopost_qa", "autopost_pro", "autopost_qa", False
        )
        with self.assertRaises(ValueError):
            qa.verify_qa_session(db)

    def test_preflight_rejects_missing_or_underprivileged_role(self):
        db = MagicMock()
        with patch.object(qa, "verify_qa_session"), \
             patch.object(qa, "get_user_by_email", return_value=None):
            db.scalar.return_value = None
            with self.assertRaises(ValueError):
                qa.preflight_admin_state(db)
            db.scalar.return_value = SimpleNamespace(permissions=[])
            with self.assertRaises(ValueError):
                qa.preflight_admin_state(db)

    def test_preflight_preserves_existing_user_and_admin(self):
        db = MagicMock()
        role = SimpleNamespace(permissions=[
            SimpleNamespace(code=code) for code in qa.ROLE_PERMISSIONS["ADMIN"]
        ])
        db.scalar.side_effect = [role, role, role, "another-admin-user-id"]
        with patch.object(qa, "verify_qa_session"), \
             patch.object(qa, "get_user_by_email", side_effect=[
                 SimpleNamespace(role=SimpleNamespace(name="USER"), is_active=True),
                 SimpleNamespace(role=SimpleNamespace(name="ADMIN"), is_active=True),
                 None,
            ]):
            with self.assertRaises(ValueError):
                qa.preflight_admin_state(db)
            self.assertEqual(qa.preflight_admin_state(db), "existing")
            with self.assertRaises(ValueError):
                qa.preflight_admin_state(db)

    def test_confirmation_refusal_causes_no_account_creation(self):
        engine = MagicMock()
        with patch.object(qa.getpass, "getpass", side_effect=[
                "postgres-qa-only", "MyAdminPassword123!", "MyAdminPassword123!"
             ]), \
             patch.object(qa, "verify_migrated_state", return_value={"public_objects": 21}), \
             patch.object(qa, "create_engine", return_value=engine), \
             patch.object(qa, "preflight_admin_state", return_value="ready"), \
             patch("builtins.input", return_value="NO"), \
             patch.object(qa, "create_qa_admin") as create:
            with contextlib.redirect_stdout(io.StringIO()) as output:
                self.assertEqual(qa.main(), 2)
        create.assert_not_called()
        self.assertNotIn("postgres-qa-only", output.getvalue())
        self.assertNotIn("MyAdminPassword123!", output.getvalue())

    def test_invalid_password_shows_safe_reason_without_secret_or_db_write(self):
        cases = (
            ("short", "short", "must be 16-256 characters"),
            ("UniqueAdminSecret123!", "OtherAdminSecret123!", "do not match"),
            ("postgres-qa-only", "postgres-qa-only", "Do not reuse"),
        )
        for password, confirmation, expected_reason in cases:
            with self.subTest(expected_reason=expected_reason), \
                 patch.object(qa.getpass, "getpass", side_effect=[
                     "postgres-qa-only", password, confirmation,
                 ]), \
                 patch.object(qa, "verify_migrated_state", return_value={"public_objects": 21}), \
                 patch.object(qa, "create_engine", return_value=MagicMock()), \
                 patch.object(qa, "preflight_admin_state", return_value="ready"), \
                 patch("builtins.input") as input_confirm, \
                 patch.object(qa, "create_qa_admin") as create:
                with contextlib.redirect_stdout(io.StringIO()) as output:
                    self.assertEqual(qa.main(), 2)
                printed = output.getvalue()
                self.assertIn(expected_reason, printed)
                self.assertIn("No account was created.", printed)
                self.assertNotIn(password, printed)
                self.assertNotIn("postgres-qa-only", printed)
                input_confirm.assert_not_called()
                create.assert_not_called()

    def test_existing_admin_prevents_new_password_prompt_and_write(self):
        with patch.object(qa.getpass, "getpass", return_value="postgres-qa-only") as pw, \
             patch.object(qa, "verify_migrated_state", return_value={"public_objects": 21}), \
             patch.object(qa, "create_engine", return_value=MagicMock()), \
             patch.object(qa, "preflight_admin_state", return_value="existing"), \
             patch.object(qa, "create_qa_admin") as create:
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(qa.main(), 0)
        pw.assert_called_once()
        create.assert_not_called()

    def test_user_creation_has_fixed_email_role_and_password_no_url(self):
        engine = MagicMock()
        admin = SimpleNamespace(role=SimpleNamespace(name="ADMIN"), is_active=True)
        verified = SimpleNamespace(role=SimpleNamespace(name="ADMIN"), is_active=True)
        with patch.object(qa, "create_engine", return_value=engine) as connect, \
             patch.object(qa, "Session") as session_factory, \
             patch.object(qa, "preflight_admin_state", return_value="ready"), \
             patch.object(qa, "verify_qa_session"), \
             patch.object(qa, "create_user", return_value=admin) as create, \
             patch.object(qa, "get_user_by_email", return_value=verified):
            session_factory.return_value.__enter__.return_value = MagicMock()
            self.assertEqual(qa.create_qa_admin("secret-db", "NewAdminPassword123!"), "created")
        kwargs = connect.call_args
        self.assertEqual(kwargs.args[0], qa.QA_URL_NO_PASSWORD)
        self.assertEqual(kwargs.kwargs["connect_args"]["password"], "secret-db")
        self.assertNotIn("secret-db", kwargs.args[0])
        self.assertEqual(create.call_args.args[1:], (
            "qa-admin-01@example.invalid", "NewAdminPassword123!", "ADMIN", "QA Administrator"
        ))
        engine.dispose.assert_called_once()

    def test_migration_preflight_failure_cannot_attempt_create(self):
        with patch.object(qa.getpass, "getpass", return_value="wrong-db-pass"), \
             patch.object(qa, "verify_migrated_state", side_effect=ValueError("not QA")), \
             patch.object(qa, "create_engine") as connect, \
             patch.object(qa, "create_qa_admin") as create:
            with contextlib.redirect_stdout(io.StringIO()) as output:
                self.assertEqual(qa.main(), 2)
        connect.assert_not_called()
        create.assert_not_called()
        self.assertNotIn("wrong-db-pass", output.getvalue())


if __name__ == "__main__":
    unittest.main()
