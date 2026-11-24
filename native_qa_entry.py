"""Safe, isolated Windows QA entrypoint for AutoPost Pro Native.

For QA builds only. Sets all isolation/preview flags BEFORE importing
desktop_native, main, or core.runtime_paths. Never uses normal app data.
"""
import os
from pathlib import Path

def configure_qa_environment(env=None):
    environment = os.environ if env is None else env
    # Frozen resource smoke may use a temporary explicitly isolated path.
    smoke = environment.get("AUTOPOST_NATIVE_SMOKE_TEST") == "1"
    if not smoke or not environment.get("AUTOPOST_DATA_DIR"):
        local = environment.get("LOCALAPPDATA")
        if not local:
            local = str(Path.home() / "AppData" / "Local")
        environment["AUTOPOST_DATA_DIR"] = str(
            Path(local) / "AutoPostPro-Native-QA-20261108"
        )
    environment.update({
        # Full local editing is needed to review the three-form workflow.
        # Keep database/bootstrap and all actual publishing disabled.
        "AUTOPOST_NATIVE_PREVIEW": "0",
        "AUTOPOST_CENTRAL_ACCOUNTS_ENABLED": "1",
        "AUTOPOST_NATIVE_CLOUD_LOGIN_ENABLED": "0",
        "PUBLISH_RUNTIME_ENABLED": "false",
        "PUBLISH_EXECUTION_ENABLED": "false",
        # The user may turn on real posting for jobs they start themselves
        # (off by default, confirmed in the batch preview). No autonomous worker.
        "AUTOPOST_LIVE_PUBLISHING_ALLOWED": "1",
        "AUTH_ENFORCE": "false",
        "GUEST_TOOL_ACCESS_ENABLED": "true",
        "DATABASE_URL": "postgresql+psycopg://native_qa_disabled@127.0.0.1:1/native_qa_disabled",
        "AUTOPOST_BOOTSTRAP_ADMIN_EMAIL": "",
        "AUTOPOST_BOOTSTRAP_ADMIN_PASSWORD": "",
    })
    return environment["AUTOPOST_DATA_DIR"]

if __name__ == "__main__":
    configure_qa_environment()
    from desktop_native import main
    raise SystemExit(main())
