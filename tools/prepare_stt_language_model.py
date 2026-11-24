"""Explicit setup only: download pinned public multilingual detector, never user media."""
import hashlib
import json
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODEL = "Systran/faster-whisper-tiny"
REVISION = "d90ca5fe260221311c53c58e660288d3deb8d356"
FILES = ("config.json", "model.bin", "tokenizer.json", "vocabulary.txt", "README.md")


def main():
    target = ROOT / "models" / "stt-language"
    target.mkdir(parents=True, exist_ok=True)
    hashes = {}
    for name in FILES:
        path = target / name
        pending = path.with_suffix(path.suffix + ".part")
        url = f"https://huggingface.co/{MODEL}/resolve/{REVISION}/{name}"
        try:
            with urllib.request.urlopen(url, timeout=120) as response, pending.open("wb") as output:
                while True:
                    chunk = response.read(1024 * 1024)
                    if not chunk:
                        break
                    output.write(chunk)
            if not pending.stat().st_size:
                raise RuntimeError("Empty model file")
            pending.replace(path)
        finally:
            if pending.exists():
                pending.unlink()
        hashes[name] = hashlib.sha256(path.read_bytes()).hexdigest()
        print(f"Prepared {name}: {path.stat().st_size} bytes", flush=True)
    (target / "source.json").write_text(json.dumps(
        {"model": MODEL, "revision": REVISION, "sha256": hashes}, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
