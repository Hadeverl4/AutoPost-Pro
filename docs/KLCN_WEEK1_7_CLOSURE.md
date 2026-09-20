# KLCN166 — Week 1–7 Closure & Rubric Traceability

> Authority used for this closure batch: `CNTT-KLCN166_NgoDuongHa.docx` supplied by the project owner on 2026-09-20.
>
> This document maps the official proposal/rubric to the current `klcn-refactor` source. It is evidence/traceability, not a claim that the supervisor has awarded any score.

## 1. Official scope frozen for AutoPost Pro

Topic: **CNTT-KLCN166 — Ứng dụng AI tạo sinh hỗ trợ viết mô tả sản phẩm và nội dung marketing tự động**.

Official product flow:

```text
video/image + script/Excel + keywords + platform + schedule
    -> import / mapping / validation
    -> AI generates title / description / caption / hashtag
    -> human review / approval
    -> schedule
    -> publishing mode per platform/account
    -> logging / status / recovery / metrics
```

Policy/safety constraints from the approved proposal:

- use official APIs only when authorization is available;
- browser automation is a controlled experimental path, not an authorization bypass;
- stop and require user intervention when CAPTCHA/2FA/checkpoint is encountered;
- platform/API permission is an external constraint and must be reported honestly;
- test accounts or explicitly authorized accounts are the intended evidence source.

These constraints are architectural requirements, not optional presentation notes.

## 2. Week 1 closure — current process, anti-bot boundary, scope, metrics

### 2.1 Current/manual process being improved

Legacy workflow before the KLCN refactor:

```text
Excel + video
    -> Gemini generation
    -> direct Playwright engine
    -> upload / publish
    -> terminal/RAM status
```

Problems identified in the current project baseline:

1. Excel was acting too close to the runtime source of truth.
2. AI output, versions, schedules, attempts and results were not fully persistent.
3. Browser automation was tightly coupled to the publishing workflow.
4. Retry/crash recovery/idempotency were not represented as durable task state.
5. Session expiry/CAPTCHA/2FA could not be represented cleanly as user-intervention state.
6. Success, latency, retry and cost evidence was hard to collect consistently.
7. A browser/UI change could break selectors without a controlled failure/evidence path.

### 2.2 ToS / anti-bot / authorization boundary

This project does **not** claim a platform-specific legal/ToS audit beyond the approved proposal. The formal engineering boundary is:

| Situation | AutoPost Pro rule |
|---|---|
| Official API and valid authorization exist | Official API mode may be used |
| Official API is unavailable/not authorized | Use Assisted mode or controlled Browser Automation only |
| CAPTCHA / 2FA / checkpoint appears | Stop automation and return user-intervention state |
| Session/login is expired | Return auth-required state; do not fake success |
| Platform UI/selector changes | Capture failure evidence; retry only under bounded policy |
| Real publishing execution | Disabled by default behind an independent kill switch |

Current safety flags:

- `PUBLISH_RUNTIME_ENABLED=false` by default;
- `PUBLISH_EXECUTION_ENABLED=false` by default.

### 2.3 Scope

In scope:

- Product/Media/Content input management;
- Excel import + media mapping;
- Gemini AI content generation;
- human review/versioning;
- content quality algorithm;
- schedules and durable publish tasks;
- publishing gateway with three modes;
- account/session readiness and intervention states;
- logging, retry, recovery and persistent status;
- controlled Playwright evidence;
- experiment metrics.

Out of scope unless explicitly authorized later:

- bypassing CAPTCHA/2FA;
- claiming an Official API integration that is only a placeholder;
- hidden use of developer cookies/session/API keys in release artifacts;
- fabricated success-rate or cost metrics.

### 2.4 Metrics required by the official proposal

The experiment/report must be able to measure:

| Area | Metric/evidence | Current support |
|---|---|---|
| AI | success/failure | `AIRequest.status` |
| AI | latency | `AIRequest.latency_ms` |
| AI | retry/attempt count | `AIRequest.attempt_count` |
| AI | token usage | input/output token fields |
| AI | estimated cost | optional configured model prices + persisted estimate |
| Publishing | outcome by mode/platform | PublishTask/Attempt/Result + mode/account |
| Publishing | retry/failure | task state + attempt history + error |
| Recovery | stale/crash recovery | stale PROCESSING recovery + `WORKER_INTERRUPTED` |
| Selector/UI | selector failure evidence | Browser adapter/engine error evidence; Week 8 strengthens this |
| Session | auth/intervention evidence | PlatformAccount health + task states |
| Processing time | system duration | timestamps exist; Week 11 experiment computes aggregate values |
| Manual comparison | manual-vs-system time | experiment artifact required in Week 11 |

No experiment result is considered complete until measured on an approved test dataset/account.

---

## 3. Week 2 closure — requirements, use cases, workflow, assignment

## 3.1 Functional requirements

**FR-01 — Input management**

The system shall manage product/content input including video/image references, scripts/Excel data, keywords, target platform and schedule information.

**FR-02 — Import and mapping**

The system shall validate and import batch data, map media to business records, and avoid duplicate logical imports where possible.

**FR-03 — AI content generation**

The system shall generate platform-oriented title/description/caption/hashtag content through an AI Provider layer and persist request/output evidence.

**FR-04 — Human review**

AI output shall not be considered ready for publishing until it enters the content review/version workflow.

**FR-05 — Quality analysis**

The system shall evaluate generated/edited content with the project algorithm and persist the result per content version.

**FR-06 — Scheduling**

Approved content can be scheduled to one or more PlatformAccount targets.

**FR-07 — Durable publishing**

Due work shall become persistent PublishTask records and be processed by a worker with bounded retry and crash recovery.

**FR-08 — Publishing modes**

Publishing shall be selected through a Gateway among `OFFICIAL_API`, `ASSISTED`, and `BROWSER_AUTOMATION`.

**FR-09 — Account health and intervention**

Expired auth/session, CAPTCHA/2FA/checkpoint and repeated transient errors shall map to explicit account/task states instead of false success.

**FR-10 — Monitoring**

The system shall expose persistent account/schedule/task status and activity/error evidence.

**FR-11 — Authentication and RBAC**

Persistent/admin operations shall support login, logout, password change and permission enforcement.

## 3.2 Non-functional requirements

| ID | Requirement | Implementation/evidence |
|---|---|---|
| NFR-01 Security | API keys/cookies/session secrets must not be committed | local `.env`, gitignored profiles/settings |
| NFR-02 Safety | real publishing must not start implicitly | independent runtime/execution flags |
| NFR-03 Recoverability | work state must survive process interruption | DB PublishTask + stale recovery |
| NFR-04 Traceability | AI/content/publishing changes must be auditable | AIRequest, ContentVersion, ActivityLog, Attempt/Result |
| NFR-05 Extensibility | publishing implementation must be swappable | Gateway + adapter boundary |
| NFR-06 Error handling | errors must map to bounded, explicit states | retry/auth/user-action/failed states |
| NFR-07 Policy compliance | CAPTCHA/2FA is never bypassed | USER_ACTION_REQUIRED path |
| NFR-08 Reproducibility | another team machine should be able to run tests | setup scripts + locked dependencies + QA EXE |
| NFR-09 Ownership | non-admin persistent operations are owner scoped | account/schedule/task RBAC regression |
| NFR-10 Testability | core state transitions must be testable without a real post | service/worker/gateway tests + execution kill switch |

## 3.3 Business Use Case diagram

```mermaid
flowchart LR
    CREATOR[Content creator / operator]
    REVIEWER[Reviewer / publisher]
    ADMIN[Administrator]
    AI[AI provider]
    PLATFORM[Social platform]

    B01((Prepare marketing input))
    B02((Generate marketing content))
    B03((Review and approve content))
    B04((Schedule multi-platform publishing))
    B05((Publish with permitted mode))
    B06((Handle auth / CAPTCHA / failure))
    B07((Monitor result and metrics))
    B08((Manage users and platform accounts))

    CREATOR --> B01 --> B02
    AI --- B02
    CREATOR --> B03
    REVIEWER --> B03 --> B04 --> B05
    PLATFORM --- B05
    B05 --> B06
    REVIEWER --> B06
    B05 --> B07
    REVIEWER --> B07
    ADMIN --> B08
    ADMIN --> B07
```

### Business UC-B01 — Prepare marketing input

- **Actor:** Content creator/operator.
- **Trigger:** A product/video needs content prepared for one or more platforms.
- **Preconditions:** Input source is available and permitted for project use.
- **Main flow:** provide/import script/Excel/media -> validate -> map to Product/Media/Content source data.
- **Alternative:** invalid/missing rows are reported instead of silently fabricated.
- **Postcondition:** normalized persistent input is available for AI generation.

### Business UC-B02 — Generate marketing content

- **Actor:** Content creator/operator; external AI Provider.
- **Preconditions:** normalized source data exists; AI configuration is available.
- **Main flow:** build prompt -> call AI -> validate structured output -> persist AI request/output -> create content version -> quality check.
- **Alternative:** bounded retry/fallback for classified transient failures; auth/request rejection is surfaced.
- **Postcondition:** generated content is traceable and enters review, not direct publishing.

### Business UC-B03 — Review and approve content

- **Actor:** Reviewer/editor.
- **Preconditions:** current ContentVersion exists.
- **Main flow:** inspect/edit -> quality evidence -> approve current version.
- **Alternative:** editing previously approved content returns it to review.
- **Postcondition:** approved content is eligible for scheduling.

### Business UC-B04/B05 — Schedule and publish

- **Actor:** Publisher/reviewer; social platform.
- **Preconditions:** content approved; target PlatformAccount active.
- **Main flow:** choose targets/time -> create schedule -> due dispatch -> durable tasks -> worker -> Gateway -> permitted adapter.
- **Alternative:** account unhealthy blocks dispatch; transient error retries; terminal errors fail.
- **Postcondition:** result or intervention state is persisted.

### Business UC-B06 — User intervention

- **Actor:** Publisher/account owner.
- **Trigger:** auth expiry, CAPTCHA/2FA/checkpoint or circuit breaker.
- **Main flow:** task/account enters intervention state -> user resolves issue outside bypass logic -> resume/enable -> task becomes eligible again when valid.
- **Postcondition:** automation resumes only after explicit state recovery.

## 3.4 System Use Case diagram

```mermaid
flowchart LR
    GUEST[Guest tool user]
    USER[Authenticated user/editor]
    PUB[Publisher]
    ADMIN[Admin]
    GEMINI[Gemini]
    SOCIAL[Social platform]

    subgraph APS[AutoPost Pro]
        S01((Import Excel / map media))
        S02((Generate AI content))
        S03((Evaluate quality))
        S04((Create/edit/version content))
        S05((Approve content))
        S06((Create schedule))
        S07((Dispatch due schedules))
        S08((Process PublishTask))
        S09((Select publishing adapter))
        S10((Record attempt/result/error))
        S11((View persistent dashboard))
        S12((Manage PlatformAccount health))
        S13((Login/logout/change password))
        S14((Manage users/RBAC))
    end

    GUEST --> S01
    GUEST --> S02
    USER --> S03
    USER --> S04
    USER --> S05
    PUB --> S06
    PUB --> S11
    PUB --> S12
    ADMIN --> S11
    ADMIN --> S12
    ADMIN --> S14
    USER --> S13

    S02 --- GEMINI
    S06 --> S07 --> S08 --> S09
    S09 --- SOCIAL
    S08 --> S10
```

### System UC-S01 — Import Excel

- **API:** `POST /api/import/excel`.
- **Input:** workbook rows and mapped local media metadata.
- **Service:** data import service.
- **Success:** Product/Media records are created/upserted without duplicate logical import.
- **Failure:** validation errors are returned; runtime DB is not replaced by Excel.

### System UC-S02 — Generate AI content

- **API:** persistent Product/Content AI generation endpoints.
- **Service:** AI pipeline service.
- **Success:** AIRequest + GeneratedContent + ContentVersion persisted.
- **Failure:** classified provider error persisted; partial Smart Batch failure does not become false clean completion.

### System UC-S03 — Evaluate quality

- **API:** content-quality evaluate/check routes.
- **Algorithm:** TF-IDF/Cosine lexical relevance + keyword coverage + platform compliance.
- **Success:** ContentQualityResult persisted for a version.
- **Constraint:** the algorithm is described as lexical/textual relevance, not deep semantic similarity.

### System UC-S04/S05 — Version and approve

- **Service:** content domain service.
- **Invariant:** exactly one current version is required for approval.
- **Invariant:** edit after approval returns content to review.
- **Invariant:** scheduled/published content is protected from unsafe in-place edit.

### System UC-S06/S07 — Schedule and dispatch

- **Service:** scheduler + ScheduleTarget.
- **Success:** due Schedule is conditionally claimed and all target tasks are created transactionally.
- **Failure:** unhealthy target blocks schedule; partial target creation is rolled back.

### System UC-S08/S09/S10 — Worker/Gateway execution

- **Service:** DatabasePublishQueue + PublishWorker + PublishingGateway.
- **Success:** PublishResult persisted and task becomes PUBLISHED.
- **Retry:** exponential backoff with persisted next attempt.
- **Crash:** stale PROCESSING attempt becomes WORKER_INTERRUPTED then retry/fail.
- **Intervention:** auth/CAPTCHA/2FA maps to explicit states.

## 3.5 Analysis class diagram

```mermaid
classDiagram
    class User {
      +UUID id
      +email
      +is_active
      +role
    }
    class Product {
      +UUID id
      +sku
      +name
      +description
      +source_data
    }
    class MediaAsset {
      +UUID id
      +kind
      +file_path
      +sha256
    }
    class ContentItem {
      +UUID id
      +title
      +source_text
      +status
      +approved_at
    }
    class ContentVersion {
      +UUID id
      +version_number
      +body
      +is_current
    }
    class AIRequest {
      +UUID id
      +model_name
      +status
      +latency_ms
      +attempt_count
      +estimated_cost
    }
    class GeneratedContent {
      +UUID id
      +schema_name
      +payload
      +validation_status
    }
    class ContentQualityResult {
      +algorithm_name
      +relevance_score
      +keyword_coverage
      +platform_compliance
      +overall_score
    }
    class PlatformAccount {
      +platform
      +publishing_mode
      +status
      +consecutive_failures
    }
    class Schedule {
      +scheduled_for
      +timezone
      +status
    }
    class ScheduleTarget
    class PublishTask {
      +status
      +attempt_count
      +max_attempts
      +next_attempt_at
      +locked_by
    }
    class PublishAttempt
    class PublishResult
    class ActivityLog

    User "1" --> "*" Product : creates
    User "1" --> "*" PlatformAccount : owns
    Product "1" --> "*" MediaAsset
    Product "1" --> "*" ContentItem
    ContentItem "1" --> "*" ContentVersion
    ContentItem "1" --> "*" AIRequest
    AIRequest "1" --> "*" GeneratedContent
    ContentVersion "1" --> "*" ContentQualityResult
    ContentItem "1" --> "*" Schedule
    Schedule "1" --> "*" ScheduleTarget
    ScheduleTarget "*" --> "1" PlatformAccount
    ContentItem "1" --> "*" PublishTask
    PlatformAccount "1" --> "*" PublishTask
    PublishTask "1" --> "*" PublishAttempt
    PublishTask "1" --> "0..1" PublishResult
    User "0..1" --> "*" ActivityLog : actor
```

## 3.6 Design class diagram

This diagram stays close to implemented classes/protocols in the publishing runtime instead of inventing a framework that is not present in source.

```mermaid
classDiagram
    class PublishWorker {
      +run_once()
      +run_until_idle(max_tasks)
      +recover_stale(stale_after_seconds)
    }
    class DatabasePublishQueue {
      +claim(db, worker_id, now)
      +recover_stale(db, stale_after_seconds, now)
    }
    class PublishingGateway {
      +register(mode, adapter, platform)
      +resolve(job)
      +publish(job)
    }
    class PublishingAdapter {
      <<Protocol>>
      +publish(job) PublishOutcome
    }
    class AssistedPublishingAdapter {
      +publish(job) PublishOutcome
    }
    class OfficialApiPublishingAdapter {
      +publish(job) PublishOutcome
    }
    class BrowserAutomationAdapter {
      +publish(job) PublishOutcome
    }
    class PublishJob {
      +task_id
      +content_item_id
      +platform_account_id
      +platform
      +publishing_mode
      +payload
      +credential_ref
      +session_ref
    }
    class PublishOutcome {
      +kind
      +error_code
      +message
      +evidence
      +verification_data
    }
    class PublishTask
    class PublishAttempt
    class PublishResult
    class PlatformAccount

    PublishWorker --> DatabasePublishQueue : claims/recovery
    PublishWorker --> PublishingGateway : executes
    PublishWorker --> PublishJob : builds
    PublishingGateway --> PublishingAdapter : resolves
    PublishingAdapter <|.. AssistedPublishingAdapter
    PublishingAdapter <|.. OfficialApiPublishingAdapter
    PublishingAdapter <|.. BrowserAutomationAdapter
    AssistedPublishingAdapter --> PublishOutcome
    OfficialApiPublishingAdapter --> PublishOutcome
    BrowserAutomationAdapter --> PublishOutcome
    DatabasePublishQueue --> PublishTask
    PublishWorker --> PublishTask : transitions
    PublishTask --> PublishAttempt
    PublishTask --> PublishResult
    PublishTask --> PlatformAccount
```

Design intent:

- `PublishWorker` owns task execution lifecycle, not platform-specific UI logic.
- `DatabasePublishQueue` owns durable claim/recovery access to `PublishTask`.
- `PublishingGateway` resolves a `PublishingAdapter` by publishing mode/platform.
- adapters return a normalized `PublishOutcome`, allowing the worker to persist the same state machine regardless of implementation.
- `OfficialApiPublishingAdapter` is currently a fail-safe placeholder, while `BrowserAutomationAdapter` wraps legacy Playwright engines.

## 3.7 Team responsibility baseline

- **Phong / development:** architecture, core implementation, unit/integration/regression, source checkpoint.
- **Sơn / QA:** test plan, manual functional/E2E, independent-machine setup, intervention scenarios, evidence/screenshots and experiment records.
- **Tú:** retain assignment according to the supervisor/team plan; this repository checkpoint does not contain enough authoritative evidence to invent a more specific responsibility.

The last point is intentionally not guessed; update it when the team/supervisor freezes Tú's current assignment.

---

## 4. Week 3–7 implementation traceability

### Week 3 — architecture, DB, Publishing Gateway, task state

Status: **baseline implemented**.

Evidence:

- FastAPI application boundary;
- SQLAlchemy/Alembic persistence model;
- Product/Media/Content/AI/Publishing entities;
- Content and PublishTask state machines;
- PublishingGateway adapter boundary;
- persistent attempt/result/audit structures.

### Week 4 — DB, media/content, Excel import and mapping

Status: **source baseline implemented; live PostgreSQL on this dev machine is not validated**.

Evidence:

- Product/MediaAsset/ContentItem/ContentVersion domain;
- idempotent Excel import;
- media/video mapping;
- migrations and offline PostgreSQL SQL compile;
- team database provisioning workflow.

Read-only DB check on **2026-09-20**:

```text
postgresql+psycopg://autopost:***@127.0.0.1:5432/autopost_pro
PostgreSQL connection failed: connection timeout
```

Therefore do **not** claim live PostgreSQL validation yet.

### Week 5 — AI pipeline, prompt/schema, rate limit, cost

Status: **baseline implemented**.

Evidence:

- persistent AIRequest/GeneratedContent;
- structured prompt markers and output validation;
- timeout/retry classification;
- fallback models + process-wide model cooldown;
- 429 handling/cooldown;
- token fields and optional estimated-cost configuration.

Known limitation:

- no proactive token-bucket/RPM limiter yet; current rate-limit handling is reactive to provider responses.

### Week 6 — scheduler/task queue, retry, crash recovery

Status: **functional baseline implemented**.

Evidence:

- Schedule + ScheduleTarget;
- conditional due-schedule dispatch;
- durable PublishTask queue;
- worker claim/lock;
- exponential retry;
- stale PROCESSING recovery;
- transaction-backed publish result.

#### Redis/Celery proposal caveat

The approved proposal lists **Redis/Celery** in the environment. Current source deliberately uses **DatabasePublishQueue backed by PublishTask rows** and does **not** implement Redis/Celery.

Do not report Redis/Celery as implemented.

Current engineering rationale:

1. task state, attempt, retry and lock already live in the persistent domain;
2. conditional claim, idempotency and stale recovery satisfy the current single-system durability requirement;
3. the queue is isolated behind a small abstraction so a broker can be introduced later.

Compliance status: **functional Week 6 requirements are covered; exact Redis/Celery technology choice remains a proposal-to-implementation deviation that should be confirmed with the supervisor or implemented later if explicitly required.**

### Week 7 — Platform Adapter, three modes, session

Status: **control-plane baseline implemented; live session evidence remains intentionally incomplete**.

Evidence:

- `ASSISTED` route implemented;
- `BROWSER_AUTOMATION` adapter wraps existing Playwright engines;
- `OFFICIAL_API` route exists only as a fail-safe not-configured placeholder;
- PlatformAccount health/circuit breaker;
- auth-required/user-action-required/blocked/disabled states;
- local side-effect-free profile/config probe;
- persistent account/schedule/task dashboard.

Not yet validated:

- live login/session health on real platform accounts;
- live BrowserAutomationAdapter E2E through the new Worker/Gateway;
- actual Official API publishing;
- real post from the new persistent runtime.

These are the bridge into Week 8 controlled evidence, not reasons to fake Week 7 completion.

---

## 5. Rubric traceability

This table records **evidence coverage**, not awarded score.

| Rubric item | Weight in proposal | Evidence status |
|---|---:|---|
| Topic rationale/scope/current-state analysis | 0.75 | strong technical baseline; report prose still to finalize |
| Planning/assignment | 0.25 | partial; QA split recorded, Tú assignment must not be invented |
| Business Use Case + specification | 0.25 | formalized in this document |
| System Use Case + specification | 0.25 | formalized in this document |
| Analysis class diagram | 0.25 | formalized in this document |
| Design class diagram | 0.25 | formalized from implemented publishing classes/protocols in this document |
| Data model | 0.25 | implemented in models/migrations/ERD |
| UI design | 0.50 | implemented dashboard/modal/role portals; final report screenshots later |
| System API | 0.25 | implemented FastAPI routes |
| Applied data technique + rationale | 0.25 | TF-IDF/Cosine quality analysis documented/implemented |
| Login/logout/password/RBAC | 0.50 | implemented |
| Product/input management | 0.50 | implemented |
| AI marketing content management | 0.50 | implemented |
| Review/content workflow | 0.50 | implemented |
| Schedule/multi-platform publishing | 0.50 | durable control plane implemented; controlled live evidence pending |
| Monitoring/error/statistics | 0.50 | persistent dashboard/account health/logging baseline implemented; Week 11 metrics pending |
| Algorithm implementation | 0.50 | implemented |
| Algorithm-result integration | 0.50 | persisted + API + UI integration implemented |
| Testing/deployment | 0.75 | automated/QA build strong; live E2E + experiment evidence pending |
| Report/format/attitude/slides | remaining rubric | future Week 12/report process |

## 6. Definition of “Week 1–7 closed”

For project management purposes:

- **Documentation closure:** Week 1 and Week 2 are now represented by explicit scope, metrics, requirements, Use Cases/specifications, analysis classes and an implementation-aligned design class diagram.
- **Implementation closure:** Week 3–6 have working source baselines.
- **Week 7 control-plane closure:** adapter routing/account state/session-readiness baseline exists.
- **Not closed as live evidence:** PostgreSQL live validation, live session verification, BrowserAutomationAdapter E2E, Official API publishing.
- **Not claimed:** Redis/Celery implementation.

Recommended next technical batch remains **Week 8 controlled adapter evidence**, while keeping the PostgreSQL/Redis-Celery compliance caveats visible.
