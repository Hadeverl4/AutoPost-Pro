import json
import time
import concurrent.futures
from google import genai
from google.genai import types
from core.config import Config
from core.models import VideoData, SocialContent

def generate_content_sync(video: VideoData, prompt_template: str) -> SocialContent:
    if not Config.GEMINI_API_KEY:
        raise Exception("Chưa thiết lập GEMINI_API_KEY.")

    client = genai.Client(api_key=Config.GEMINI_API_KEY)
    final_prompt = prompt_template.replace("{video_script}", video.script or "")
    
    max_retries = 3
    backoff_delay = 8.0
    
    print(f"🤖 [AI] Bắt đầu gọi API tạo nội dung cho: {video.filename}...")
    
    for attempt in range(max_retries):
        with concurrent.futures.ThreadPoolExecutor() as executor:
            future = executor.submit(
                client.models.generate_content,
                model="gemma-4-31b-it",
                contents=final_prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=SocialContent,
                )
            )
            try:
                response = future.result(timeout=40.0)
                text = response.text.strip()
                if text.startswith("```json"):
                    text = text[7:]
                if text.startswith("```"):
                    text = text[3:]
                if text.endswith("```"):
                    text = text[:-3]
                
                result = SocialContent(**json.loads(text.strip()))
                print(f"✅ [AI] Tạo nội dung THÀNH CÔNG cho {video.filename} ở lần thử {attempt + 1}!")
                return result
            except Exception as e:
                print(f"⚠️ [AI Lần {attempt + 1} THẤT BẠI] Gặp lỗi hoặc timeout cho {video.filename}: {e}")
                if attempt == max_retries - 1:
                    print(f"❌ [AI] Tạo nội dung THẤT BẠI HOÀN TOÀN cho {video.filename} sau {max_retries} lần thử.")
                    raise Exception(f"API AI (Gemini) bị treo hoặc lỗi liên tục sau {max_retries} lần thử! Chi tiết: {e}")
                print(f"⏳ Nghỉ {backoff_delay} giây trước khi thử lại...")
                time.sleep(backoff_delay)
                backoff_delay *= 2.0
