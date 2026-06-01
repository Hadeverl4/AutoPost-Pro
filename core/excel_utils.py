import os
import pandas as pd
from typing import Dict, List
from core.config import EXCEL_PATH, UPLOADS_DIR
from core.models import VideoData

def load_video_scripts() -> Dict[str, str]:
    script_map = {}
    try:
        df = pd.read_excel(EXCEL_PATH)
        if "File Video" not in df.columns or "Kịch bản" not in df.columns:
            print("⚠️ File Excel thiếu cột 'File Video' hoặc 'Kịch bản'.")
            return script_map

        for _, row in df.iterrows():
            filename = str(row["File Video"]).strip()
            script = str(row["Kịch bản"]).strip()
            if filename and filename.lower() != "nan":
                script_map[filename] = "" if script.lower() == "nan" else script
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
