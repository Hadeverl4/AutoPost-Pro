# AutoPost Pro — UI/UX Skill Workflow (owner instruction, 2026-10-30)

## Mandatory reference for subsequent UI/UX work
Before changing any AutoPost Pro UI/UX, refer to BOTH upstream projects and their current documentation:

1. **UI UX Pro Max** — https://github.com/nextlevelbuilder/ui-ux-pro-max-skill
   - Use its design-system reasoning, product-type patterns (desktop SaaS/video editor/automation tooling), layout guidelines, typography, accessibility, responsive breakpoints, interaction/animation rules, and anti-pattern checklist.
   - Design system should be tailored to AutoPost Pro's **existing** brand, Native Windows WebView2 technology and HTML/CSS/JS; do not blindly apply off-brand suggested colors or add visual effects.

2. **Impeccable** — https://github.com/pbakaus/impeccable
   - Use the review methodology: **critique** (UX issues and priorities), **audit** (a11y, responsiveness, performance, theming), **distill** (remove redundant controls), **harden** (error, empty, loading and role states), **adapt** (multiple viewports), **polish** (final fit and finish), **optimize** (UI performance).
   - Work component/flow by component/flow; preserve intentional workflows. Do not replace functionality with decoration.

## Required application to AutoPost Pro
- Start by understanding existing information architecture and role boundaries for **USER / SUPPORT / ADMIN**, plus browser Local legacy compatibility.
- Review state transitions as explicit states: unauthenticated, logging in, error, authenticated, session expired, logging out; other features: loading, empty, forbidden, network failure, success.
- Check action hierarchy (one primary action per context), focus and keyboard navigation, accessibility, microcopy, responsive layouts, text wrapping, no unneeded nested modal/duplicate buttons.
- Preserve editing state across Native navigation, avoid full reload of content, avoid unnecessary DOM/network work; keep UI efficient.
- Validate source and rendered UX at desktop/tablet/mobile widths, including 320/390/768/1280 px (plus more if applicable) and each role; include negative paths and keyboard-only checks.
- Use deterministic tests/mock APIs for CRUD flows unless user explicitly authorizes writes. Never publish real posts, alter real tickets/accounts, or change networking/server controls during UI QA.
- Rank findings by severity, fix the verified problems, rerun regressions and document any functionality still unverified on real services.
- Update `docs/agent_state/CURRENT.md` and `docs/agent_state/JOURNAL.md` with outcomes for handoff.

## Installation/security
These are **required reference frameworks for future work**, not yet installed as executable local skills.
Read upstream instructions and review any proposed installer/hook/CLI and its side effects before installation. Do not run `npx ... install`, add autonomous hooks, or download/execute third-party binaries without explicit need and safe approval. Guidance can be applied manually using the source docs and existing tools.

## Relevant project checkpoint
See `docs/UI_UX_QA_2026-10-30.md` for the latest multi-role UI audit baseline, implemented fixes, tests, and remaining UAT.
