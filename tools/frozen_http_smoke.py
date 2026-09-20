import argparse
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path


def reserve_free_port() -> int:
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])
    finally:
        sock.close()


def wait_json(url: str, timeout_seconds: float):
    deadline = time.monotonic() + timeout_seconds
    last_error = None
    while time.monotonic() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=0.75) as response:
                body = response.read().decode("utf-8")
                if response.status == 200:
                    return json.loads(body)
        except Exception as error:
            last_error = error
        time.sleep(0.2)
    raise RuntimeError("HTTP smoke timed out for {}: {}".format(url, last_error))


def check_html(url: str, required_text: str = "") -> None:
    with urllib.request.urlopen(url, timeout=2.0) as response:
        body = response.read().decode("utf-8", errors="replace")
        if response.status != 200:
            raise RuntimeError("Dashboard returned HTTP {}".format(response.status))
        lowered = body.lower()
        if "<html" not in lowered and "<!doctype" not in lowered:
            raise RuntimeError("Dashboard response did not look like HTML.")
        if required_text and required_text.lower() not in lowered:
            raise RuntimeError(
                "HTML response did not contain required marker: {}".format(required_text)
            )


def run_http_smoke(exe_path: Path, timeout_seconds: float = 30.0) -> int:
    exe_path = exe_path.resolve()
    if not exe_path.exists():
        print("[HTTP-SMOKE] EXE not found: {}".format(exe_path))
        return 2

    port = reserve_free_port()
    data_dir = Path(tempfile.mkdtemp(prefix="AutoPostProHttpSmoke-"))
    log_path = data_dir / "server.log"
    env = os.environ.copy()
    env.update(
        {
            "AUTOPOST_DATA_DIR": str(data_dir),
            "AUTOPOST_PORT": str(port),
            "AUTOPOST_DISABLE_BROWSER_OPEN": "1",
            "PUBLISH_RUNTIME_ENABLED": "false",
            "PUBLISH_EXECUTION_ENABLED": "false",
            "AUTH_ENFORCE": "false",
        }
    )

    process = None
    log_file = None
    try:
        log_file = log_path.open("w", encoding="utf-8")
        process = subprocess.Popen(
            [str(exe_path)],
            cwd=str(exe_path.parent),
            env=env,
            stdout=log_file,
            stderr=subprocess.STDOUT,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )

        base_url = "http://127.0.0.1:{}".format(port)
        runtime = wait_json(
            base_url + "/api/runtime-info",
            timeout_seconds=timeout_seconds,
        )
        if not runtime.get("success"):
            raise RuntimeError("runtime-info did not report success: {}".format(runtime))
        if not runtime.get("frozen"):
            raise RuntimeError("runtime-info did not report frozen=true: {}".format(runtime))
        if Path(runtime.get("app_data_root", "")).resolve() != data_dir.resolve():
            raise RuntimeError(
                "EXE used unexpected app_data_root: {}".format(
                    runtime.get("app_data_root")
                )
            )

        check_html(base_url + "/", required_text="publishing-health-panel")
        check_html(base_url + "/login")
        print("[HTTP-SMOKE] runtime-info OK")
        print("[HTTP-SMOKE] dashboard + persistent publishing panel HTML OK")
        print("[HTTP-SMOKE] login/register HTML OK")
        print("[HTTP-SMOKE] frozen=True")
        print("[HTTP-SMOKE] port={}".format(port))
        return 0
    except Exception as error:
        print("[HTTP-SMOKE] FAILED: {}".format(error))
        return 3
    finally:
        if process is not None and process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=5)
        if log_file is not None:
            log_file.close()
        if log_path.exists():
            try:
                log_text = log_path.read_text(encoding="utf-8", errors="replace")
                if log_text.strip():
                    print("[HTTP-SMOKE] server log tail:")
                    for line in log_text.splitlines()[-20:]:
                        print("  " + line)
            except Exception:
                pass
        shutil.rmtree(str(data_dir), ignore_errors=True)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Launch a frozen AutoPost Pro EXE and verify HTTP startup."
    )
    parser.add_argument("exe", help="Path to AutoPost Pro test EXE")
    parser.add_argument("--timeout", type=float, default=30.0)
    args = parser.parse_args()
    return run_http_smoke(Path(args.exe), timeout_seconds=args.timeout)


if __name__ == "__main__":
    raise SystemExit(main())
