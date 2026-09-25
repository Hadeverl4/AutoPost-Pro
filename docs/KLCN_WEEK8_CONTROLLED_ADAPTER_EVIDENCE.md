# KLCN166 — Week 8 Controlled Adapter Evidence

> Scope of this milestone: prove the new durable publishing path and BrowserAutomationAdapter contracts without opening a real browser, logging in to a platform, performing network I/O, or creating a real post.

## 1. Safety boundary

This milestone is deliberately **controlled and side-effect-free**.

The evidence runner:

- does not import or launch Playwright;
- does not open Chrome;
- does not access platform network endpoints;
- does not log in;
- does not read/modify browser cookies;
- does not create a real post;
- does not bypass CAPTCHA/2FA;
- uses injected deterministic stub runners only.

\`PUBLISH_EXECUTION_ENABLED=false\` remains the production/default safety boundary. The controlled harness does not change that flag.

Important: recorded \`click_publish=true\` / \`click_post=true\` values are **arguments passed to an injected stub** to verify the adapter contract. They do not imply that a browser button was clicked.

## 2. Source changes

### BrowserAutomationAdapter evidence context

\`core/publishing/browser_adapter.py\` now records structured execution evidence:

- adapter;
- platform;
- sanitized browser profile;
- runner kind;
- video path;
- scheduled time;
- whether native scheduling was requested.

Controlled tests explicitly label the runner:

- \`runner_kind=controlled_stub\`;
- \`verification_level=controlled_stub_completion\`.

Production default remains:

- \`runner_kind=legacy_playwright_engine\`;
- \`verification_level=engine_completion\`.

The labels prevent controlled stub completion from being misreported as live platform verification.

### Error classification evidence

Browser failures now carry a normalized \`failure_category\`:

| Situation | Outcome | Error code | Evidence category |
|---|---|---|---|
| CAPTCHA / 2FA / checkpoint | \`USER_ACTION_REQUIRED\` | \`USER_ACTION_REQUIRED\` | \`USER_INTERVENTION\` |
| Login/session/auth failure | \`AUTH_REQUIRED\` | \`AUTH_REQUIRED\` | \`AUTHENTICATION\` |
| Timeout/network/temporary browser failure | \`RETRY\` | \`BROWSER_TEMPORARY\` | \`TRANSIENT\` |
| Selector/locator/UI contract mismatch | \`FAILED\` | \`BROWSER_SELECTOR_ERROR\` | \`SELECTOR_OR_UI_CONTRACT\` |
| Other browser error | \`FAILED\` | \`BROWSER_AUTOMATION_ERROR\` | \`BROWSER_AUTOMATION\` |

The matched classifier marker is also stored as evidence.

### Success evidence persistence

Previously, successful adapter evidence was returned by the adapter but only verification data was persisted to \`PublishResult\`.

This milestone changes \`mark_published(...)\` / \`PublishWorker\` so success evidence is also merged into the active \`PublishAttempt.evidence\`.

This gives a persistent audit trail for both successful and failed attempts.

## 3. Controlled E2E path

The focused E2E test executes:

\`\`\`text
approved ContentItem
    -> due Schedule + ScheduleTarget
    -> dispatch_due_schedules()
    -> durable PublishTask
    -> DatabasePublishQueue claim
    -> PublishWorker
    -> PublishingGateway
    -> BrowserAutomationAdapter
    -> injected controlled stub runner
    -> normalized PublishOutcome
    -> PublishAttempt / PublishResult / Schedule / Content state
\`\`\`

The controlled runner never leaves the Python process.

### Success case

The test verifies:

- task is claimed and becomes \`PUBLISHED\`;
- adapter maps YouTube payload correctly;
- success evidence is persisted into \`PublishAttempt\`;
- \`PublishResult.verification_data\` records \`controlled_stub_completion\`;
- no external post id/url is fabricated;
- schedule becomes \`COMPLETED\`.

### Intervention/error cases

The same durable path is exercised with synthetic controlled failures:

1. \`CAPTCHA checkpoint detected\`
   - task -> \`USER_ACTION_REQUIRED\`;
   - PlatformAccount -> \`USER_ACTION_REQUIRED\`;
   - attempt evidence -> \`USER_INTERVENTION\`.

2. \`Login session expired\`
   - task -> \`AUTH_REQUIRED\`;
   - PlatformAccount -> \`AUTH_REQUIRED\`;
   - attempt evidence -> \`AUTHENTICATION\`.

3. \`Network timeout while loading target page\`
   - task -> \`RETRYING\`;
   - backoff time persisted;
   - attempt evidence -> \`TRANSIENT\`.

4. \`Selector contract invalid: element not found\`
   - task -> \`FAILED\`;
   - error code -> \`BROWSER_SELECTOR_ERROR\`;
   - attempt evidence -> \`SELECTOR_OR_UI_CONTRACT\`.

## 4. Cross-platform adapter mapping evidence

Reproducible tool:

\`\`\`text
tools/controlled_adapter_evidence.py
\`\`\`

It validates mapping contracts with injected stubs for:

- YouTube;
- TikTok;
- Meta/Facebook+Instagram;
- X;
- Threads.

It also records six controlled error/intervention scenarios.

Generated evidence artifact:

\`\`\`text
docs/evidence/week8_controlled_adapter_evidence.json
\`\`\`

Schema:

\`\`\`text
autopost.week8.controlled_adapter_evidence.v1
\`\`\`

Case count:

\`\`\`text
11
\`\`\`

SHA-256 for the generated artifact at this checkpoint:

\`\`\`text
27FFE4039B49418C54039FBE3B7FECF9C505A3E91F9776414934AAF644867667
\`\`\`

The artifact explicitly records:

\`\`\`text
controlled=true
browser_opened=false
network_accessed=false
login_performed=false
real_post_performed=false
captcha_or_2fa_bypassed=false
\`\`\`

## 5. Selector fallback baseline

Week 8 also re-validates the existing locator-healing safety contract.

Current controlled regression covers:

- independent candidate signals;
- viewport-region scoring;
- footer/right preference for next/publish actions;
- memory of selector success/failure;
- Vietnamese text normalization;
- dangerous publish action rejection when only one independent signal is available.

This is evidence for the existing selector fallback baseline. It is **not** evidence that current live platform DOM selectors are still valid.

## 6. Focused validation

Focused suite:

\`\`\`text
python -m unittest \
  tests.test_publishing_runtime \
  tests.test_controlled_adapter_evidence \
  tests.test_locator_healer -v
\`\`\`

Result:

\`\`\`text
27/27 PASS
\`\`\`

No real browser or platform account was used.

## 7. What this milestone proves

It is now supported by automated evidence that:

- the durable publishing orchestration reaches the BrowserAutomationAdapter through the new Worker/Gateway architecture;
- adapter payload mappings exist for the supported browser-automation platforms;
- successful adapter evidence can survive into persistent PublishAttempt history;
- auth, intervention, transient and selector/UI failures are distinguishable;
- CAPTCHA/2FA is represented as a stop/intervention state;
- selector fallback safety contracts remain regression-tested.

## 8. What this milestone does NOT prove

Do not report any of the following as completed by this controlled harness:

- live login/session validity;
- live platform navigation;
- current production selector compatibility;
- successful real upload;
- successful real post;
- platform-side post verification;
- Official API publishing;
- platform ToS/legal authorization beyond the approved project assumptions.

Those require separately authorized live/sandbox evidence.

## 9. Remaining Week 8 bridge

The next evidence layer, only with explicit authorization/test accounts, is:

\`\`\`text
read-only/live browser session probe
    -> platform-specific navigation evidence
    -> selector evidence against current UI
    -> CAPTCHA/2FA stop proof
    -> optionally controlled sandbox/test-account publish
\`\`\`

Until then, this milestone should be described as **controlled adapter E2E evidence**, not live platform E2E.
