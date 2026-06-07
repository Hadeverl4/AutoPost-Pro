import os
import sys
import re

if sys.platform.startswith('win'):
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass

html_path = r"C:\Users\fonq\.gemini\antigravity-ide\brain\4c9e0a11-2d6f-4835-bd00-1edfbc1c61e2\scratch\meta_dom_share.html"

with open(html_path, "r", encoding="utf-8") as f:
    html_content = f.read()

# Strip script and style
html_clean = re.sub(r'<script\b[^<]*(?:(?!<\/script>)<[^<]*)*<\/script>', '', html_content, flags=re.IGNORECASE)
html_clean = re.sub(r'<style\b[^<]*(?:(?!<\/style>)<[^<]*)*<\/style>', '', html_clean, flags=re.IGNORECASE)

radios = re.findall(r'(<[^>]*role="radio"[^>]*>.*?<[^>]*>)', html_clean, re.IGNORECASE | re.DOTALL)
print(f"Found {len(radios)} radio elements:")
for r in radios:
    print(r)
