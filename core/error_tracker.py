import os
import json
from datetime import datetime

ERROR_LOG_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "error_logs.json")


def _load_error_logs():
    """Loads error logs safely, recovering from malformed JSON if needed."""
    if not os.path.exists(ERROR_LOG_PATH):
        return []

    try:
        with open(ERROR_LOG_PATH, "r", encoding="utf-8") as f:
            logs = json.load(f)
        if isinstance(logs, list):
            return logs
        print("[ErrorTracker] error_logs.json khong phai dang list. Khoi tao lai.")
        return []
    except Exception as e:
        corrupted_name = f"error_logs.corrupted.{datetime.now().strftime('%Y%m%d%H%M%S')}.json"
        corrupted_path = os.path.join(os.path.dirname(ERROR_LOG_PATH), corrupted_name)
        try:
            os.replace(ERROR_LOG_PATH, corrupted_path)
            print(f"[ErrorTracker] error_logs.json bi hong, da doi ten sang {corrupted_name}")
        except Exception as rename_error:
            print(f"[ErrorTracker] Khong the luu ban sao loi: {rename_error}")
        print(f"[ErrorTracker] Khong the doc error_logs.json an toan: {e}. Khoi tao log moi.")
        return []

def log_error(platform: str, error_msg: str, context: dict = None):
    """Logs an error to core/error_logs.json with metadata for future self-healing analysis."""
    error_entry = {
        "timestamp": datetime.now().isoformat(),
        "platform": platform,
        "error_message": error_msg,
        "context": context or {}
    }
    
    try:
        logs = _load_error_logs()
        
        logs.append(error_entry)
        
        # Keep only the last 200 logs to prevent file bloat
        if len(logs) > 200:
            logs = logs[-200:]
            
        with open(ERROR_LOG_PATH, "w", encoding="utf-8") as f:
            json.dump(logs, f, ensure_ascii=False, indent=2)
            
        print(f"[ErrorTracker] Da ghi nhan loi cho {platform} vao error_logs.json")
    except Exception as e:
        print(f"[ErrorTracker] Khong the ghi loi vao JSON: {e}")

def get_frequent_errors(platform: str = None, limit: int = 5):
    """Analyzes and returns the most frequent error messages to help optimize flow decisions."""
    try:
        logs = _load_error_logs()
            
        counts = {}
        for entry in logs:
            if platform and entry["platform"] != platform:
                continue
            msg = entry["error_message"]
            # Group similar messages together (e.g., stripping specific timestamps or files)
            counts[msg] = counts.get(msg, 0) + 1
            
        sorted_counts = sorted(counts.items(), key=lambda x: x[1], reverse=True)
        return dict(sorted_counts[:limit])
    except Exception as e:
        print(f"[ErrorTracker] Error analyzing counts: {e}")
        return {}

def check_mitigation(platform: str, error_keyword: str, max_lookback: int = 5, min_occurrences: int = 2) -> bool:
    """Checks if a specific error keyword occurred at least min_occurrences times in the last max_lookback entries."""
    try:
        logs = _load_error_logs()
            
        platform_logs = [entry for entry in logs if entry["platform"] == platform]
        recent_logs = platform_logs[-max_lookback:]
        
        count = 0
        for entry in recent_logs:
            if error_keyword.lower() in entry["error_message"].lower():
                count += 1
        return count >= min_occurrences
    except Exception as e:
        print(f"[ErrorTracker] Error checking mitigation: {e}")
        return False


