import argparse
import csv
import json
from pathlib import Path
from typing import Dict, List, Optional

from core.evaluation.metrics import validate_frozen_manifest
from core.evaluation.timing import summarize_manual_vs_system


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT = ROOT / "docs" / "evaluation" / "results" / "manual_vs_system_summary.json"


def read_csv(path: Path) -> List[Dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def summarize_file(
    source_csv: Path,
    output_path: Path = DEFAULT_OUTPUT,
    manifest_path: Optional[Path] = None,
) -> Path:
    manifest = None
    expected_sample_ids = None
    if manifest_path is not None:
        manifest = validate_frozen_manifest(
            json.loads(manifest_path.read_text(encoding="utf-8"))
        )
        expected_sample_ids = [row["sample_id"] for row in manifest["rows"]]

    report = summarize_manual_vs_system(
        read_csv(source_csv),
        expected_sample_ids=expected_sample_ids,
    )
    if manifest is not None:
        report["dataset"] = {
            "dataset_name": manifest["dataset_name"],
            "dataset_version": manifest["dataset_version"],
            "dataset_sha256": manifest["dataset_sha256"],
            "sample_count": len(manifest["rows"]),
        }
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return output_path


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Summarize completed manual-vs-system KLCN timing measurements."
    )
    parser.add_argument("source_csv", type=Path)
    parser.add_argument(
        "--manifest",
        type=Path,
        help="Optional frozen AI dataset manifest; enforces the exact same sample set.",
    )
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    print(summarize_file(args.source_csv, args.output, args.manifest))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
