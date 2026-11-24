# AutoPost Pro — Agent Rules

## Default workflow: EDIT ONLY — NO BUILD OR PUSH

Applies to all agents working in this repository, including subagents and coding assistants.

When the user requests any addition, bug fix, refactor, UI adjustment, or other change, the default authorized scope is **edit local source files and run safe, relevant checks only**.

1. **Do not build or package** any EXE, installer, release ZIP, distribution artifact, or new executable version unless the user explicitly requests a build for that task.
2. **Do not commit, push, tag, create a release, or upload artifacts** to Git/GitHub unless the user explicitly requests that specific operation.
3. **Do not trigger GitHub Actions / CI / workflow_dispatch**, including private QA builds, unless explicitly requested.
4. Do not automatically bump version identifiers or update release metadata merely because source code has changed.
5. Do not interpret general approvals such as "đồng ý", "tiếp tục", "làm đi", or "sửa giúp" as permission to build, commit, push, or release. Ask for explicit instruction if a later step genuinely needs any of those operations.
6. Local static checks, syntax validation, and non-destructive tests are allowed if relevant. Do not run real posting/publishing, touch production databases, stop unrelated services, or alter the user's files outside the requested scope.
7. After editing, report changed files, tests/results, and clearly state: **"Chỉ sửa source — chưa build EXE, chưa commit/push Git."**
8. Explicit one-time authorization to build or push applies only to the specified request; it does not change the default for subsequent requests.

**Priority:** Preserve the user's source changes locally until the user separately asks for building, committing, pushing, or releasing.


## Mandatory incremental checkpoint / handoff protocol

After each meaningful, verified unit of work (not only at the end of a chat), **update the current checkpoint and append one short journal entry**. Never overwrite or delete earlier journal entries.

Canonical paths:
- `docs/agent_state/CURRENT.md` — the **only mandatory entry point** for a new agent. Keep <= 100 lines, ideally <= 60. This is a concise snapshot, not a narrative.
- `docs/agent_state/JOURNAL.md` — append-only chronological milestone records; read only when tracing history.
- `docs/agent_state/HANDOFFS/YYYY-MM-DD_<topic>.md` — optional detailed handoff for complex changes; link it from CURRENT.
- Existing `docs/HANDOFF_*.md` and other historical documents are **cold archive**. Do not read them by default; consult only for a directly relevant dependency, regression, or ambiguity.

Required CURRENT.md structure and exact headings, in order:
```markdown
# ACTIVE CHECKPOINT
Updated: YYYY-MM-DD HH:mm +07:00
Scope: <one-line project/task>
State: <EDITING|TESTED|BLOCKED|READY_FOR_USER_QA>
Policy: EDIT ONLY; NO BUILD/COMMIT/PUSH/CI unless explicitly authorized

## Working tree
<only currently relevant modified/untracked files; never list secrets>

## Confirmed
<max 5 short bullets with verified facts and test outcomes>

## In progress / Blockers
<max 5 bullets, clearly distinguish unverified work>

## Next actions
<1-3 concrete steps, with safe commands if needed>

## Read on demand
<links to relevant detailed handoff or files, why they matter>
```
JOURNAL entries MUST use this compact schema:
```markdown
### YYYY-MM-DD HH:mm +07:00 | <short milestone>
- Change: <what changed>
- Verify: <exact commands and PASS/FAIL or NOT RUN>
- Files: <relative paths>
- Next: <one action>
```
Rules:
1. Load CURRENT.md at the start of every task; combine with the newest user instruction, then inspect *only* relevant source files. Never read full conversation history, previous handoffs, or the entire repo as routine context.
2. Update checkpoint/journal immediately following a validated milestone and once more before ending or transferring control. If an operation is incomplete, mark BLOCKED/EDITING rather than claiming success.
3. Move long explanations, stack traces, implementation details, and alternatives into a dated HANDOFFS document, linked from CURRENT. Preserve historical context without inflating active context.
4. Use relative paths, explicit verification status, exact actionable next steps; never include tokens/passwords, user private data, giant logs, or full source dumps.
5. Handoff writes are **local documentation only**. Never commit/push/build/upload them without explicit permission. Maintain the user's EDIT ONLY rule above.
