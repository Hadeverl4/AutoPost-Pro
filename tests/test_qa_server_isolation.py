import contextlib
import io
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from tools import run_qa_server as qa


class QaServerIsolationTests(unittest.TestCase):
    def test_qa_environment_is_locked_to_safe_instance(self):
        env = qa.qa_server_env("qa-demo-password")
        self.assertEqual(env["DATABASE_URL"], qa.QA_URL_NO_PASSWORD)
        self.assertNotIn("autopost_pro", env["DATABASE_URL"])
        self.assertNotIn("qa-demo-password", env["DATABASE_URL"])
        self.assertEqual(env["PGPASSWORD"], "qa-demo-password")
        self.assertEqual(env["AUTH_ENFORCE"], "true")
        self.assertEqual(env["GUEST_TOOL_ACCESS_ENABLED"], "false")
        self.assertEqual(env["PUBLISH_RUNTIME_ENABLED"], "false")
        self.assertEqual(env["PUBLISH_EXECUTION_ENABLED"], "false")
        self.assertEqual(env["AUTOPOST_PORT"], "8001")
        self.assertGreaterEqual(len(env["AUTH_SESSION_SECRET"]), 32)

    def test_preflight_refuses_missing_revision(self):
        state = {"public_objects": 21, "other_schemas": 0, "revisions": []}
        with patch.object(qa, "qa_state", return_value=state), \
             patch.object(qa, "expected_heads", return_value=("d91a7c5e4b20",)):
            with self.assertRaises(ValueError):
                qa.verify_migrated_state("qa-demo-password")

    def test_preflight_accepts_exact_qa_head(self):
        state = {"public_objects": 21, "other_schemas": 0, "revisions": ["d91a7c5e4b20"]}
        with patch.object(qa, "qa_state", return_value=state), \
             patch.object(qa, "expected_heads", return_value=("d91a7c5e4b20",)):
            self.assertEqual(qa.verify_migrated_state("qa-demo-password"), state)

    def test_busy_port_prevents_password_prompt_and_server_start(self):
        with patch.object(qa, "port_occupied", return_value=True), \
             patch.object(qa.getpass, "getpass") as prompt, \
             patch.object(qa.subprocess, "run") as run:
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(qa.main(), 2)
        prompt.assert_not_called()
        run.assert_not_called()

    def test_empty_password_prevents_server_start(self):
        with patch.object(qa, "port_occupied", return_value=False), \
             patch.object(qa.getpass, "getpass", return_value=""), \
             patch.object(qa.subprocess, "run") as run:
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(qa.main(), 2)
        run.assert_not_called()

    def test_server_uses_localhost_fixed_port_and_no_password_argv(self):
        seen = {}
        def record(*args, **kwargs):
            seen["args"] = list(args[0])
            seen["env"] = dict(kwargs["env"])
            return SimpleNamespace(returncode=0)
        with patch.object(qa, "port_occupied", return_value=False), \
             patch.object(qa.getpass, "getpass", return_value="qa-demo-password"), \
             patch.object(qa, "verify_migrated_state", return_value={"public_objects": 21}), \
             patch.object(qa.subprocess, "run", side_effect=record) as run:
            with contextlib.redirect_stdout(io.StringIO()) as output:
                self.assertEqual(qa.main(), 0)
        run.assert_called_once()
        self.assertEqual(seen["args"][-4:], ["--host", "127.0.0.1", "--port", "8001"])
        self.assertEqual(seen["env"]["PUBLISH_EXECUTION_ENABLED"], "false")
        self.assertEqual(seen["env"]["PUBLISH_RUNTIME_ENABLED"], "false")
        self.assertEqual(seen["env"]["AUTH_ENFORCE"], "true")
        self.assertEqual(seen["env"]["PGPASSWORD"], "qa-demo-password")
        self.assertNotIn("qa-demo-password", " ".join(seen["args"]))
        self.assertNotIn("qa-demo-password", output.getvalue())


if __name__ == "__main__":
    unittest.main()
