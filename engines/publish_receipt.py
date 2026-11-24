"""Read explicit platform notifications after a browser submission."""
import re
import time


_NOTIFICATIONS = '[role="alert"], [role="status"], [role="dialog"], [aria-live="polite"], [aria-live="assertive"]'
_FAILURE = re.compile(
    r"could(?: not|n't) (?:publish|post|schedule)|(?:failed|unable) to (?:publish|post|schedule)"
    r"|(?:publish|posting|scheduling) failed|không thể (?:đăng|lên lịch)|(?:đăng|lên lịch) thất bại"
)
_SCHEDULED = re.compile(
    r"\b(?:video|reel|post)(?: has been| was| is)? (?:successfully )?scheduled\b"
    r"|(?:bài viết|video|reel) đã (?:được )?lên lịch|lên lịch thành công"
)
_PUBLISHED = re.compile(
    r"\b(?:video|reel|post)(?: has been| was| is)? (?:successfully )?(?:published|posted|sent|shared)\b"
    r"|(?:bài viết|video|reel) đã (?:được )?(?:đăng|chia sẻ)|đăng thành công"
)


def notices(page):
    try:
        texts = page.locator(_NOTIFICATIONS).evaluate_all(
            "(nodes) => nodes.filter(n => n.getClientRects().length).map(n => n.innerText)"
        )
        return {" ".join(line.casefold().split()) for text in texts if text for line in text.splitlines()}
    except Exception:
        return set()


def read_receipt(page, before, scheduled, timeout=12):
    deadline = time.monotonic() + timeout
    while True:
        current = notices(page) - before
        if any(_FAILURE.search(line) for line in current):
            raise ValueError("Nền tảng báo không thể đăng hoặc lên lịch video.")
        expected = _SCHEDULED if scheduled else _PUBLISHED
        if any(expected.search(line) for line in current):
            return "scheduled" if scheduled else "published"
        if time.monotonic() >= deadline:
            return "submitted_unverified"
        time.sleep(.3)
