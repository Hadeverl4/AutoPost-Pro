import json
import os
import re
import unicodedata
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Callable, Dict, Iterable, List, Optional, Sequence

from core.terminal_logger import log_line


MEMORY_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "locator_memory.json")


def normalize_text(value: str) -> str:
    normalized = unicodedata.normalize("NFKD", value or "")
    without_marks = "".join(char for char in normalized if not unicodedata.combining(char))
    return re.sub(r"\s+", " ", without_marks).strip().casefold()


def box_in_region(box: Optional[Dict[str, float]], viewport: Dict[str, float], region: Optional[str]) -> bool:
    if not box or not region:
        return False
    width = viewport.get("width", 1280)
    height = viewport.get("height", 720)
    center_x = box["x"] + box.get("width", 0) / 2
    center_y = box["y"] + box.get("height", 0) / 2

    regions = {
        "footer-right": center_y > height * 0.65 and center_x > width * 0.35,
        "footer": center_y > height * 0.65,
        "content": center_y < height * 0.65,
        "center": width * 0.2 < center_x < width * 0.8 and height * 0.15 < center_y < height * 0.85,
        "toolbar": center_y < height * 0.3,
        "left-panel": center_x < width * 0.45,
        "right-panel": center_x > width * 0.55,
    }
    return regions.get(region, False)


@dataclass
class LocatorIntent:
    action: str
    selectors: Sequence[str]
    texts: Sequence[str] = field(default_factory=list)
    roles: Sequence[str] = field(default_factory=list)
    aria_labels: Sequence[str] = field(default_factory=list)
    region: Optional[str] = None
    context_terms: Sequence[str] = field(default_factory=list)
    negative_terms: Sequence[str] = field(default_factory=list)
    dangerous: bool = False
    threshold: int = 50


@dataclass
class Candidate:
    locator: Any
    selector: str
    text: str
    role: str
    aria_label: str
    context: str
    box: Optional[Dict[str, float]]
    score: int = 0
    signals: List[str] = field(default_factory=list)


class LocatorHealer:
    def __init__(self, page, platform: str, memory_path: str = MEMORY_PATH):
        self.page = page
        self.platform = platform
        self.memory_path = memory_path

    def viewport(self) -> Dict[str, float]:
        try:
            return self.page.evaluate(
                "() => ({ width: window.innerWidth, height: window.innerHeight })"
            )
        except Exception:
            viewport = self.page.viewport_size
            return viewport or {"width": 1280, "height": 720}

    def record_diagnostics(
        self,
        intent: LocatorIntent,
        candidates: Sequence[Candidate],
        reason: str,
    ):
        project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        output_dir = os.path.join(project_root, "screenshots", "healing")
        os.makedirs(output_dir, exist_ok=True)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        safe_action = re.sub(r"[^a-zA-Z0-9_-]+", "_", intent.action)
        base_name = f"{timestamp}_{self.platform}_{safe_action}"

        report = {
            "timestamp": datetime.now().isoformat(timespec="seconds"),
            "platform": self.platform,
            "action": intent.action,
            "reason": reason,
            "url": getattr(self.page, "url", ""),
            "viewport": self.viewport(),
            "dangerous": intent.dangerous,
            "threshold": intent.threshold,
            "candidates": [
                {
                    "selector": candidate.selector,
                    "text": candidate.text[:200],
                    "aria_label": candidate.aria_label[:200],
                    "role": candidate.role,
                    "box": candidate.box,
                    "score": candidate.score,
                    "signals": candidate.signals,
                }
                for candidate in candidates[:20]
            ],
        }
        try:
            with open(os.path.join(output_dir, f"{base_name}.json"), "w", encoding="utf-8") as file:
                json.dump(report, file, ensure_ascii=False, indent=2)
        except Exception:
            pass
        try:
            self.page.screenshot(
                path=os.path.join(output_dir, f"{base_name}.png"),
                full_page=False,
            )
        except Exception:
            pass

    def _load_memory(self) -> Dict[str, Any]:
        if not os.path.exists(self.memory_path):
            return {}
        try:
            with open(self.memory_path, "r", encoding="utf-8") as file:
                data = json.load(file)
            return data if isinstance(data, dict) else {}
        except Exception:
            return {}

    def _save_memory(self, data: Dict[str, Any]):
        with open(self.memory_path, "w", encoding="utf-8") as file:
            json.dump(data, file, ensure_ascii=False, indent=2)

    def remembered_selectors(self, action: str) -> List[str]:
        memory = self._load_memory()
        entries = memory.get(self.platform, {}).get(action, [])
        entries = sorted(
            entries,
            key=lambda item: (item.get("success_count", 0), item.get("last_success", "")),
            reverse=True,
        )
        return [entry["selector"] for entry in entries if entry.get("selector")]

    def remember_success(self, action: str, selector: str):
        memory = self._load_memory()
        platform_memory = memory.setdefault(self.platform, {})
        entries = platform_memory.setdefault(action, [])
        entry = next((item for item in entries if item.get("selector") == selector), None)
        if entry is None:
            entry = {"selector": selector, "success_count": 0, "failure_count": 0}
            entries.append(entry)
        entry["success_count"] = entry.get("success_count", 0) + 1
        entry["last_success"] = datetime.now().isoformat(timespec="seconds")
        self._save_memory(memory)

    def remember_failure(self, action: str, selector: str):
        memory = self._load_memory()
        platform_memory = memory.setdefault(self.platform, {})
        entries = platform_memory.setdefault(action, [])
        entry = next((item for item in entries if item.get("selector") == selector), None)
        if entry is None:
            entry = {"selector": selector, "success_count": 0, "failure_count": 0}
            entries.append(entry)
        entry["failure_count"] = entry.get("failure_count", 0) + 1
        entry["last_failure"] = datetime.now().isoformat(timespec="seconds")
        self._save_memory(memory)

    def element_context_text(self, locator) -> str:
        try:
            return locator.evaluate(
                """(el) => {
                    const parts = [];
                    let node = el;
                    for (let i = 0; i < 4 && node; i += 1, node = node.parentElement) {
                        parts.push(node.innerText || "");
                        parts.push(node.getAttribute("aria-label") || "");
                    }
                    return parts.join("\\n");
                }"""
            )
        except Exception:
            return ""

    def collect_candidates(self, intent: LocatorIntent) -> List[Candidate]:
        selectors = list(self.remembered_selectors(intent.action)) + list(intent.selectors)
        seen = set()
        candidates = []

        for selector in selectors:
            try:
                locators = self.page.locator(selector).all()
            except Exception:
                continue
            for locator in locators:
                try:
                    if not locator.is_visible() or not locator.is_enabled():
                        continue
                    box = locator.bounding_box()
                    identity = (
                        round(box["x"]) if box else None,
                        round(box["y"]) if box else None,
                        round(box["width"]) if box else None,
                        round(box["height"]) if box else None,
                    )
                    if identity in seen:
                        continue
                    seen.add(identity)
                    role = locator.get_attribute("role") or ""
                    if not role:
                        try:
                            tag_name = locator.evaluate("(el) => el.tagName.toLowerCase()")
                            if tag_name == "button":
                                role = "button"
                        except Exception:
                            pass
                    candidates.append(
                        Candidate(
                            locator=locator,
                            selector=selector,
                            text=locator.inner_text().strip(),
                            role=role,
                            aria_label=locator.get_attribute("aria-label") or "",
                            context=self.element_context_text(locator),
                            box=box,
                        )
                    )
                except Exception:
                    continue
        return candidates

    @staticmethod
    def score_candidate(
        candidate: Candidate,
        intent: LocatorIntent,
        viewport: Dict[str, float],
    ) -> Candidate:
        text = normalize_text(candidate.text)
        role = normalize_text(candidate.role)
        aria_label = normalize_text(candidate.aria_label)
        context = normalize_text(candidate.context)

        expected_texts = [normalize_text(item) for item in intent.texts]
        expected_roles = [normalize_text(item) for item in intent.roles]
        expected_aria = [normalize_text(item) for item in intent.aria_labels]
        context_terms = [normalize_text(item) for item in intent.context_terms]
        negative_terms = [normalize_text(item) for item in intent.negative_terms]

        if role and role in expected_roles:
            candidate.score += 30
            candidate.signals.append("role")
        if text and text in expected_texts:
            candidate.score += 35
            candidate.signals.append("exact-text")
        elif text and any(item and item in text for item in expected_texts):
            candidate.score += 22
            candidate.signals.append("partial-text")
        if aria_label and any(item and (item == aria_label or item in aria_label) for item in expected_aria):
            candidate.score += 28
            candidate.signals.append("aria-label")
        if box_in_region(candidate.box, viewport, intent.region):
            candidate.score += 18
            candidate.signals.append("region")
        if context_terms and any(item and item in context for item in context_terms):
            candidate.score += 15
            candidate.signals.append("context")
        if candidate.box and candidate.box.get("width", 0) >= 44 and candidate.box.get("height", 0) >= 24:
            candidate.score += 5
            candidate.signals.append("button-size")
        for term in negative_terms:
            if term and (term in text or term in aria_label):
                candidate.score -= 40
                candidate.signals.append(f"negative:{term}")
        return candidate

    def find(self, intent: LocatorIntent) -> Optional[Candidate]:
        candidates = [
            self.score_candidate(candidate, intent, self.viewport())
            for candidate in self.collect_candidates(intent)
        ]
        candidates.sort(
            key=lambda candidate: (
                candidate.score,
                (candidate.box or {}).get("x", 0) + (candidate.box or {}).get("y", 0),
            ),
            reverse=True,
        )

        if not candidates:
            log_line("HEAL", f"{self.platform}.{intent.action}", "Không tìm thấy ứng viên DOM/ARIA.")
            self.record_diagnostics(intent, candidates, "no-candidates")
            return None

        best = candidates[0]
        independent_signals = {
            signal for signal in best.signals
            if signal in {"role", "exact-text", "partial-text", "aria-label", "region", "context"}
        }
        if best.score < intent.threshold:
            log_line(
                "HEAL",
                f"{self.platform}.{intent.action}",
                f"Ứng viên tốt nhất chỉ đạt {best.score} điểm, dưới ngưỡng {intent.threshold}.",
            )
            self.record_diagnostics(intent, candidates, "below-threshold")
            return None
        if intent.dangerous and len(independent_signals) < 2:
            log_line(
                "SAFE",
                f"{self.platform}.{intent.action}",
                f"Từ chối nút nguy hiểm: chỉ có {len(independent_signals)} tín hiệu độc lập.",
            )
            self.record_diagnostics(intent, candidates, "dangerous-insufficient-signals")
            return None

        log_line(
            "HEAL",
            f"{self.platform}.{intent.action}",
            f"Chọn ứng viên {best.score} điểm | {', '.join(best.signals)} | '{best.text[:60]}'.",
        )
        return best

    def click(
        self,
        intent: LocatorIntent,
        clicker: Optional[Callable[[Any], None]] = None,
    ) -> bool:
        candidate = self.find(intent)
        if candidate is None:
            return False
        try:
            if clicker:
                clicker(candidate.locator)
            else:
                candidate.locator.click()
            self.remember_success(intent.action, candidate.selector)
            return True
        except Exception as error:
            self.remember_failure(intent.action, candidate.selector)
            log_line("ERROR", f"{self.platform}.{intent.action}", f"Click thất bại: {error}")
            return False
