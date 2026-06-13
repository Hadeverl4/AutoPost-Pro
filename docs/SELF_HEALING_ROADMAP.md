# Self-Healing Locator Roadmap

## Phase 1: DOM and ARIA scoring

Status: implemented on `codex/self-healing-locators`.

- Shared `LocatorHealer` with normalized Vietnamese/English matching.
- Candidate scoring by role, text, ARIA label, context, viewport region and button size.
- Negative terms to reject similarly named controls.
- Dangerous actions require at least two independent signals.
- Local selector memory in `core/locator_memory.json`.
- Failure diagnostics in `screenshots/healing/`.
- Initial Meta coverage:
  - Next/Tiep navigation.
  - Schedule method selection.
  - Final Share/Publish/Schedule action.

## Phase 2: Expand DOM coverage

- Add Meta Active Times, Save and caption tab intents.
- Integrate TikTok, Threads and X.
- Integrate YouTube after the shared intents are stable.
- Add post-click verification callbacks for every dangerous action.

## Phase 3: OCR fallback

- Add optional Tesseract adapter with Vietnamese and English language packs.
- OCR only a constrained screen region.
- Map OCR bounding boxes back to browser coordinates.
- Require DOM or region confirmation before clicking.
- Never allow OCR-only final publish clicks.

## Phase 4: OpenCV fallback

- Add templates for stable icons such as media, calendar and close.
- Store separate light/dark and scale variants.
- Use confidence thresholds and non-maximum suppression.
- Restrict icon fallback to non-destructive actions.

## Phase 5: Learning and maintenance

- Promote remembered selectors only after repeated success.
- Decay or remove selectors after repeated failures.
- Add a review screen for learned selectors and diagnostic artifacts.
- Track healing success rate per platform and action.
