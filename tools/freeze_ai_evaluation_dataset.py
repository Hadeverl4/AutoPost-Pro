import argparse
import csv
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List

from core.evaluation.metrics import dataset_payload, dataset_sha256


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT = ROOT / "docs" / "evaluation" / "frozen" / "ai_evaluation_dataset.json"


def read_dataset_csv(path: Path) -> List[Dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def freeze_dataset(
    source_csv: Path,
    *,
    dataset_name: str,
    dataset_version: str,
    approved_by: str,
    output_path: Path = DEFAULT_OUTPUT,
    frozen_at: str = "",
) -> Path:
    approver = str(approved_by or "").strip()
    if not approver:
        raise ValueError("approved_by is required before freezing an evaluation dataset.")

    payload = dataset_payload(
        read_dataset_csv(source_csv),
        dataset_name=dataset_name,
        dataset_version=dataset_version,
    )
    manifest = {
        **payload,
        "dataset_sha256": dataset_sha256(payload),
        "approved_by": approver,
        "frozen_at": frozen_at
        or datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "source_csv_name": source_csv.name,
        "measurement_state": "FROZEN_NOT_MEASURED",
    }
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return output_path


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Freeze an approved AI evaluation CSV into a hash-locked manifest."
    )
    parser.add_argument("source_csv", type=Path)
    parser.add_argument("--dataset-name", required=True)
    parser.add_argument("--dataset-version", required=True)
    parser.add_argument("--approved-by", required=True)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()

    output = freeze_dataset(
        args.source_csv,
        dataset_name=args.dataset_name,
        dataset_version=args.dataset_version,
        approved_by=args.approved_by,
        output_path=args.output,
    )
    print(output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
