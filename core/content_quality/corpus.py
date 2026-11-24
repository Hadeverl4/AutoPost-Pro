"""The user's script library as the TF-IDF corpus.

Scripts come from the local video drafts (one per video). The editor's score and the
approval gate both read this same library, so they keep giving the same number.
Document frequencies are rebuilt only when the drafts file changes.
"""
import threading
from typing import Optional

from core.content_quality.algorithm import Corpus

_lock = threading.Lock()
_cache = {"key": None, "corpus": None}


def library_corpus() -> Optional[Corpus]:
    from core import video_drafts
    try:
        stat = video_drafts.STORE.stat()
        key = (str(video_drafts.STORE), stat.st_mtime_ns, stat.st_size)
    except OSError:
        return None
    with _lock:
        if _cache["key"] != key:
            scripts = [value.get("script") for value in video_drafts.load_drafts().values()
                       if isinstance(value, dict) and isinstance(value.get("script"), str) and value["script"].strip()]
            _cache["key"], _cache["corpus"] = key, Corpus(scripts)
        return _cache["corpus"]
