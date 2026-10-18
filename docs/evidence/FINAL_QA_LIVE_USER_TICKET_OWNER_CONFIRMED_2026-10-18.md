# Real QA PostgreSQL: owner-confirmed USER support ticket persistence — 18/10/2026

## What happened

Owner reports having submitted a real support ticket using an authenticated USER account in AutoPost Pro QA (`localhost:8001`). The assistant supplied a **read-only** pgAdmin query joining `public.support_tickets` with the earliest `public.support_messages` by `ticket_id`, ordering newest tickets first. Owner replied **`có hiện rồi`** (their ticket is visible in query output).

Source code checked by assistant confirms:

- `core/db/models.py`: `SupportTicket` maps `support_tickets`, with `created_by_user_id`, `subject`, `category`, `priority`, `status`, and timestamps.
- `SupportMessage` maps `support_messages`, with `ticket_id`, `sender_user_id`, `visibility`, `body`, and `created_at`.
- `core/support/service.py` `create_ticket()` inserts a ticket and an initial CUSTOMER-visible message in one committed operation.

## Evidence precision

- **Owner-confirmed PASS** for USER-created ticket showing in actual PostgreSQL QA DB via read-only query. No screenshot, ticket ID or body values were provided to the assistant.
- Assistant attempted an unauthenticated GET `/api/support/tickets` and got **401**, which is expected because the owner USER session cookie was not provided. Assistant did not bypass authorization or read private ticket text.
- Do **not** claim verified staff processing, cross-user access controls, browser logout/login persistence, or full Auth/Support E2E until additional live steps are done.
- No DB write, account creation, app restart, credentials handling or publish was performed by the assistant on this turn.

## Next

Set up a dedicated disposable QA ADMIN account and staff SUPPORT account via an explicitly approved and guarded owner-led workflow, without modifying `autopost_pro` or `.env`. Then staff views the ticket and replies, USER verifies response, role isolation tested, report evidence sanitized.
