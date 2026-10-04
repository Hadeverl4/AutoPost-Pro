import argparse
import csv
import json
from pathlib import Path
from typing import Dict, Iterable, List

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from core.config import Config
from core.evaluation.metrics import build_ai_evaluation_export


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT_JSON = ROOT / "docs" / "evaluation" / "results" / "ai_metrics.json"
DEFAULT_OUTPUT_CSV = ROOT / "docs" / "evaluation" / "results" / "ai_metrics_samples.csv"


def read_json(path: Path) -> Dict:
    return json.loads(path.read_text(encoding="utf-8"))


def read_csv(path: Path) -> List[Dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def write_sample_csv(path: Path, rows: Iterable[Dict]) -> None:
    rows = list(rows)
    path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = list(rows[0].keys()) if rows else []
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def export_metrics(
    *,
    manifest_path: Path,
    run_map_path: Path,
    database_url: str,
    output_json: Path = DEFAULT_OUTPUT_JSON,
    output_csv: Path = DEFAULT_OUTPUT_CSV,
) -> Dict[str, Path]:
    engine = create_engine(database_url, pool_pre_ping=True, future=True)
    SessionLocal = sessionmaker(
        bind=engine,
        autoflush=False,
        expire_on_commit=False,
        future=True,
    )
    try:
        with SessionLocal() as db:
            report = build_ai_evaluation_export(
                db,
                read_json(manifest_path),
                read_csv(run_map_path),
            )
    finally:
        engine.dispose()

    output_json.parent.mkdir(parents=True, exist_ok=True)
    output_json.write_text(
        json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    write_sample_csv(output_csv, report["samples"])
    return {"json": output_json, "samples_csv": output_csv}


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Export read-only AIRequest/content-quality metrics for a frozen KLCN "
            "evaluation dataset. This tool never invokes Gemini or publishing."
        )
    )
    parser.add_argument("manifest", type=Path)
    parser.add_argument("run_map", type=Path)
    parser.add_argument(
        "--database-url",
        default=Config.DATABASE_URL,
        help="SQLAlchemy database URL. Defaults to local Config.DATABASE_URL.",
    )
    parser.add_argument("--output-json", type=Path, default=DEFAULT_OUTPUT_JSON)
    parser.add_argument("--output-csv", type=Path, default=DEFAULT_OUTPUT_CSV)
    args = parser.parse_args()

    outputs = export_metrics(
        manifest_path=args.manifest,
        run_map_path=args.run_map,
        database_url=args.database_url,
        output_json=args.output_json,
        output_csv=args.output_csv,
    )
    for name, path in outputs.items():
        print(f"{name}={path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
