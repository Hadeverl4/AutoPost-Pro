import json
import threading
from contextlib import closing

import requests

from core.ai_settings import LOCAL_MODELS, clear_local_model, save_ai_settings
from core.ollama_runtime import OllamaUnavailable, runtime_address

_model_change_lock = threading.Lock()


def request_model(endpoint, model, **fields):
    if model not in LOCAL_MODELS:
        raise ValueError("Model local không được hỗ trợ.")
    address = runtime_address(install=endpoint == "pull")
    with requests.Session() as session:
        session.trust_env = False
        try:
            response = session.post(
                address + "/api/" + endpoint,
                json={"model": model, "stream": True, **fields},
                timeout=(3, 120), allow_redirects=False, stream=True,
            )
        except requests.ConnectionError as error:
            raise OllamaUnavailable("Bộ chạy AI local chưa phản hồi. Hãy bấm thử lại.") from error
        with response:
            if response.status_code != 200:
                raise ValueError("Ollama không tìm thấy model hoặc không xử lý được yêu cầu.")
            for line in response.iter_lines(chunk_size=1024):
                if line:
                    record = json.loads(line)
                    if record.get("error"):
                        raise ValueError("Ollama báo lỗi khi xử lý model.")
                    yield record


def pull_model(model):
    try:
        with closing(request_model("pull", model)) as records:
            if not any(record.get("status") == "success" for record in records):
                raise ValueError("Ollama chưa xác nhận tải xong model.")
    except requests.RequestException as error:
        raise ValueError("Ollama chưa tải xong model. Kiểm tra kết nối rồi bấm tải lại.") from error


def installed_models():
    try:
        address = runtime_address()
    except OllamaUnavailable:
        return []
    with requests.Session() as session:
        session.trust_env = False
        try:
            with session.get(address + "/api/tags", timeout=5, allow_redirects=False) as response:
                response.raise_for_status()
                models = {item.get("model") or item.get("name") for item in response.json()["models"]}
        except (requests.RequestException, ValueError, KeyError, TypeError) as error:
            raise OllamaUnavailable("Không đọc được danh sách model local.") from error
    return [model for model in LOCAL_MODELS if model in models]


def apply_model(model):
    with _model_change_lock:
        pull_model(model)
        save_ai_settings(None, None, provider="ollama", local_model=model)


def remove_model(model):
    if model not in LOCAL_MODELS:
        raise ValueError("Model local không được hỗ trợ.")
    with _model_change_lock:
        address = runtime_address()
        with requests.Session() as session:
            session.trust_env = False
            try:
                with session.delete(address + "/api/delete", json={"model": model}, timeout=15,
                                    allow_redirects=False) as response:
                    if response.status_code not in (200, 204, 404):
                        raise ValueError("Ollama chưa gỡ được model. Hãy thử lại.")
            except requests.RequestException as error:
                raise OllamaUnavailable("Không kết nối được Ollama để gỡ model.") from error
        clear_local_model(model)
