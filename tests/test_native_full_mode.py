import unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
import desktop_native
import main

class NativeFullModeTests(unittest.TestCase):
    def test_full_mode_preserves_database_and_authorization(self):
        env={"DATABASE_URL":"postgresql+psycopg://example@127.0.0.1:5432/app",
             "AUTH_ENFORCE":"true","GUEST_TOOL_ACCESS_ENABLED":"false",
             "PUBLISH_RUNTIME_ENABLED":"true","PUBLISH_EXECUTION_ENABLED":"true"}
        desktop_native.prepare_native_environment(env,full=True)
        self.assertEqual(env["AUTOPOST_LAUNCH_MODE"],"native_full")
        self.assertEqual(env["DATABASE_URL"],"postgresql+psycopg://example@127.0.0.1:5432/app")
        self.assertEqual(env["AUTH_ENFORCE"],"true")
        self.assertEqual(env["GUEST_TOOL_ACCESS_ENABLED"],"false")
        self.assertEqual(env["PUBLISH_RUNTIME_ENABLED"],"false")
        self.assertEqual(env["PUBLISH_EXECUTION_ENABLED"],"false")

    def test_full_mode_uses_existing_backend_routes(self):
        with patch.object(main,"LAUNCH_MODE","native_full"):
            response=TestClient(main.app).get("/api/runtime-info")
            self.assertEqual(response.status_code,200)
            self.assertEqual(response.json()["launch_mode"],"native_full")

    def test_full_mode_shutdown_only_closes_native_window(self):
        from unittest.mock import Mock
        closer=Mock()
        old=getattr(main.app.state,"native_close_window",None)
        main.app.state.native_close_window=closer
        try:
            with patch.object(main,"LAUNCH_MODE","native_full"), patch.object(main.threading,"Timer") as timer, patch.object(main,"shutdown_launched_session_tree") as tree:
                main.schedule_app_shutdown(delay_seconds=0)
                timer.call_args.args[1]()
                closer.assert_called_once()
                tree.assert_not_called()
        finally:
            main.app.state.native_close_window=old

if __name__=="__main__":
    unittest.main()
