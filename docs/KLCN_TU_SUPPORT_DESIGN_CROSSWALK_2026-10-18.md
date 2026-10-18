# Audit: Tú support-system design vs AutoPost Pro (18/10/2026)

Source provided by project owner: Phan_tich_thiet_ke_AutoPost (1).docx (read-only, original not committed). This is a separate PTTK group assignment about Support Center, not the whole CNTT-KLCN166 thesis.

## Source-derived specification

- Three chapters: overview, system analysis, system design.
- Actors: customer, support employee (CSKH), Admin. Complex requests go CSKH -> Admin -> CSKH -> customer.
- Nine UCs: UC01 submit ticket; UC02 read replies; UC03 ticket list/details; UC04 support agent processing; UC05 Admin technical resolution; UC06 search reply templates; UC07 troubleshoot; UC08 manage templates; UC09 close ticket.
- Planned front end: floating CSKH icon at bottom right opening chatbox, a CSKH console and an Admin console.
- Planned data: KHACH_HANG, NHAN_VIEN, YEU_CAU_HO_TRO, TIN_NHAN, YEU_CAU_KY_THUAT, NHAT_KY_YEU_CAU (six relational tables in 3.2.1-3.2.6) plus Template_CauHoiThuongGap.xlsx in 3.2.7. Text claims seven tables: reconcile discrepancy.
- DOCX still has placeholder member name/MSSV on cover and five UI image placeholders in section 3.3, despite other embedded figures; heading 2.3.2.7 contains typo 'cập nahajt'. Final submission requires cleanup.

## Use-case crosswalk — source inspection only, NOT live E2E confirmation

| UC | Design | Current AutoPost implementation | Decision |
|---|---|---|---|
| UC01 | Floating chatbox, reuse open issue | Support portal /support; POST /api/support/tickets and messages | PARTIAL: different UI; no proof of auto-reuse |
| UC02 | Chatbox messages, unread badge, reopen | Portal displays ticket messages | PARTIAL: badge/read-receipt/reopen as designed not verified |
| UC03 | CSKH ticket list; Admin escalated only | GET tickets/detail, RBAC; Admin currently sees all tickets | IMPLEMENTED DIFFERENTLY |
| UC04 | CSKH reply/tag/escalate | Reply, internal note, assignment, status/escalation | PARTIAL: tagVanDe and flow differ |
| UC05 | Admin technical resolution through CSKH | Separate TECHNICIAN role + Admin and diagnostic support workflow | PARTIAL: role architecture differs |
| UC06 | Template lookup | No template-specific module/route in core/support | MISSING AS DESIGNED |
| UC07 | Inspect/fix errors and record result | Ticket diagnostic_context, technical status/messages | PARTIAL: record/workflow not automatic tool repair |
| UC08 | Excel Template CRUD/import/export | No Template_CauHoiThuongGap.xlsx feature in core/support | MISSING AS DESIGNED |
| UC09 | CSKH closes, user can reopen | Ticket status API and user close test | PARTIAL: reopening semantics need verification |

## Data model mapping

- KHACH_HANG and NHAN_VIEN -> unified users + roles/RBAC (USER/SUPPORT/TECHNICIAN/ADMIN).
- YEU_CAU_HO_TRO -> support_tickets.
- TIN_NHAN -> support_messages (customer/internal visibility).
- YEU_CAU_KY_THUAT -> escalation and fields on support_tickets; no separate technical request table identified.
- NHAT_KY_YEU_CAU -> system-wide activity_logs.
- TemplateTraLoi Excel -> not implemented in Support Center.

Design diagrams are proposals, not as-built diagrams. For the graduation thesis report, database diagrams must reflect the real SQLAlchemy models/migrations, otherwise the report is misleading.

## Priorities before 03/11

P0: Auth Guest state fix, dedicated PostgreSQL QA DB, real login/RBAC/ticket E2E, core AI/manual measured experiment, report/defense.
P1: Align role names/ERD and clean document placeholders with Tu and advisor; explain four real roles vs three analysis actors.
P2: Floating chat widget, Excel Template CRUD and read notifications only if thesis rubric/advisor expressly requires them. Treat as new feature scope otherwise; avoid changing architecture close to defense.

## Questions for Tu/advisor

1. Is this standalone PTTK course assignment or a required part of the KLCN thesis documentation? Cover currently says BAI TAP NHOM.
2. Must support be a floating chatbox, or is a separate authenticated ticket/chat portal acceptable?
3. Is Excel Template CRUD required in KLCN scope, or future work?
4. Can source TECHNICIAN and unified users/roles models replace the paper's direct Admin and separate customer/employee tables?

Result: documentation reviewed, original DOCX unchanged. Live PostgreSQL E2E remains BLOCKED; do not claim unimplemented Template/chatbox functions as completed.
