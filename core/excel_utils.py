import os
from dataclasses import dataclass
from typing import Dict, List

import pandas as pd

from core.config import EXCEL_PATH, UPLOADS_DIR
from core.models import VideoData


@dataclass(frozen=True)
class LegacyExcelVideoRow:
    row_number: int
    filename: str
    script: str


REQUIRED_LEGACY_COLUMNS = ("File Video", "Kịch bản")


def _cell_text(value) -> str:
    if pd.isna(value):
        return ""
    return str(value).strip()


def read_legacy_video_rows(excel_path: str = EXCEL_PATH) -> List[LegacyExcelVideoRow]:
    """Read the current legacy workbook without inventing missing business fields.

    Excel row numbers are preserved for validation/audit messages. The workbook
    currently contains only `File Video` and `Kịch bản`; Product mapping is
    handled by the import service instead of being hidden in this parser.
    """
    if not os.path.exists(excel_path):
        raise FileNotFoundError("Excel file not found: {}".format(excel_path))

    df = pd.read_excel(excel_path)
    missing = [column for column in REQUIRED_LEGACY_COLUMNS if column not in df.columns]
    if missing:
        raise ValueError(
            "Excel is missing required column(s): {}".format(", ".join(missing))
        )

    rows: List[LegacyExcelVideoRow] = []
    for index, row in df.iterrows():
        rows.append(
            LegacyExcelVideoRow(
                row_number=int(index) + 2,
                filename=_cell_text(row["File Video"]),
                script=_cell_text(row["Kịch bản"]),
            )
        )
    return rows

def load_video_scripts() -> Dict[str, str]:
    script_map = {}
    try:
        for row in read_legacy_video_rows(EXCEL_PATH):
            if row.filename:
                script_map[row.filename] = row.script
    except Exception as e:
        print(f"⚠️ Không thể đọc {EXCEL_PATH}: {e}")
    return script_map

def list_upload_videos() -> List[VideoData]:
    script_map = load_video_scripts()
    videos = []
    if not os.path.exists(UPLOADS_DIR):
        return videos

    for filename in sorted(os.listdir(UPLOADS_DIR)):
        if filename.lower().endswith((".mp4", ".mov", ".avi", ".mkv", ".webm")):
            if filename in script_map:
                videos.append(VideoData(filename=filename, script=script_map[filename]))
    return videos
