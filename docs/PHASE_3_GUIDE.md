# Phase 3: Safe Data Actions and Human Approval

## What works

The request `Find customers with overdue invoices and prepare reminders` follows this path:

```text
Browser → Next.js proxy → FastAPI chat → supervisor → data workflow
        → fixed read-only SQL → reminder drafts → LangGraph interrupt
        → human edits + approve/reject → local mock outbox + audit event
```

Two seeded overdue invoices make this flow testable without importing private business data.
Approval is mandatory. Approving writes messages to PostgreSQL with status `queued`; no email,
SMS, or other external provider is connected.

## Files and responsibilities

### Backend data layer

- `backend/app/db/session.py` — creates the SQLAlchemy engine/session and transaction context.
- `backend/app/db/models.py` — five small tables: customers, invoices, pending actions, mock
  outbox messages, and audit events.
- `backend/app/db/bootstrap.py` — creates those tables and inserts three demo customers/invoices
  only when the customer table is empty.
- `backend/app/db/__init__.py` — marks the database package; it contains no logic.

### Backend tools and workflow

- `backend/app/tools/database.py` — owns the single overdue-invoice SELECT and rejects mutation
  keywords or multiple SQL statements.
- `backend/app/tools/communication.py` — executes approval decisions by writing to the local
  outbox or marking an action rejected; it rejects repeated decisions.
- `backend/app/tools/__init__.py` — package marker only.
- `backend/app/workflows/reminders.py` — the LangGraph sequence: query, draft, persist pending
  action, interrupt, then execute or reject.
- `backend/app/workflows/supervisor.py` — sends invoice/customer requests to the Phase 3 data
  workflow and returns its approval payload.
- `backend/app/agents/specialists.py` — exposes the data-agent boundary to the supervisor.

### API contracts and routes

- `backend/app/schemas/operations.py` — typed reminder, approval, decision, and outbox models.
- `backend/app/schemas/chat.py` — adds the optional approval object to a chat response.
- `backend/app/api/routes.py` — adds decision and outbox endpoints and includes approval data in
  chat responses.
- `backend/app/main.py` — initializes the database during application startup.

### Frontend

- `frontend/components/agent-console.tsx` — renders editable drafts and approve/reject controls.
- `frontend/app/api/actions/[actionId]/route.ts` — same-origin proxy for an approval decision.
- `frontend/app/page.tsx` — marks Data and Communication capabilities ready.
- `frontend/app/globals.css` — styles the approval panel and draft editor.

### Verification and documentation

- `backend/tests/test_operations.py` — verifies SELECT acceptance and mutation/multi-statement
  rejection.
- `backend/tests/test_api.py` — updates the expected platform phase.
- `README.md` — updates the product status and milestone links.
- `docs/PHASE_3_GUIDE.md` — this audit map.

## API surface

- `POST /api/v1/chat` — creates drafts and a pending approval for an overdue-invoice request.
- `POST /api/v1/actions/{action_id}/decision` — accepts `approve` or `reject`; approved drafts
  may contain human edits.
- `GET /api/v1/outbox` — inspects the mock queue for verification.

## Deliberate limits (not missing abstractions)

- No model-generated SQL. Phase 3 proves authorization and approval safety using one fixed,
  reviewable query before any broader query planner is introduced.
- No external sending. An email/Slack provider would create real-world side effects and is kept
  outside this milestone.
- The LangGraph checkpoint is in memory. PostgreSQL stores action/outbox/audit records, but an
  approval created before a backend restart cannot be resumed afterward. A durable checkpointer
  belongs in a later production-hardening phase.
- Demo operations data is platform-wide and is not sourced from the five document corpora. Those
  corpora remain isolated knowledge indexes from Phase 2.
- Draft wording is deterministic. Gemini remains the default generation model for knowledge
  answers, while payment reminders use an auditable template for predictable amounts and dates.

These constraints keep Phase 3 to one complete, inspectable vertical slice rather than building a
generic workflow engine before it is needed.
