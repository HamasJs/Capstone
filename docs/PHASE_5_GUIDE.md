# Phase 5: Durable Workflow and Preference Memory

## What works

Phase 5 adds two distinct forms of persistence:

1. `AsyncPostgresSaver` stores every reminder-workflow checkpoint. A pending approval can resume
   after the backend process restarts.
2. `AsyncPostgresStore` stores explicit preferences under a browser conversation namespace.
   Preferences survive refreshes and backend restarts without storing the full chat transcript.

The browser stores only a random conversation UUID in local storage. The preference values and
workflow state remain in PostgreSQL.

## Demonstrated flow

```text
Save: "When preparing reminders, sign them as Finance Team"
→ create overdue-invoice reminders
→ both drafts use "Finance Team"
→ restart backend while approval is pending
→ approve the original action ID
→ two messages enter the mock outbox
```

This exact restart test passed locally on 2026-08-30.

## Files and responsibilities

### Backend runtime and workflow

- `backend/app/workflows/runtime.py` — owns the long-lived asynchronous PostgreSQL checkpointer and
  Store contexts, runs their setup migrations, compiles the reminder graph, and closes resources.
- `backend/app/workflows/reminders.py` — accepts the injected PostgreSQL checkpointer and applies
  stored reminder-signature preferences while drafting.
- `backend/app/main.py` — starts and closes the workflow runtime with FastAPI's lifespan.
- `backend/pyproject.toml` — adds the official `langgraph-checkpoint-postgres` package.

### Preference memory

- `backend/app/memory/service.py` — namespaces, saves, lists, deletes, and clears explicit
  conversation preferences; recognizes only explicit memory phrases.
- `backend/app/memory/__init__.py` — package marker only.
- `backend/app/schemas/memory.py` — typed create/list preference API contracts.
- `backend/app/api/routes.py` — loads memory before agent execution and exposes preference APIs.
- `backend/app/agents/specialists.py` — passes loaded preferences to the Data Agent.
- `backend/app/workflows/supervisor.py` — carries preferences through supervisor state.

### Frontend

- `frontend/components/agent-console.tsx` — persists the conversation UUID, displays the memory
  count, and provides add/delete/clear controls.
- `frontend/app/api/memory/[conversationId]/route.ts` — proxies list/create/clear operations.
- `frontend/app/api/memory/[conversationId]/[key]/route.ts` — proxies one preference deletion.
- `frontend/app/globals.css` — styles the memory controls and responsive panel.

### Tests and docs

- `backend/tests/test_memory.py` — verifies explicit-memory recognition and protects normal
  questions from accidental storage.
- `backend/tests/test_api.py` — isolates API tests from the live Store and verifies phase 5.
- `README.md` and `docs/PHASE_5_GUIDE.md` — current status and audit map.

## API surface

- `GET /api/v1/memory/{conversation_id}/preferences`
- `POST /api/v1/memory/{conversation_id}/preferences`
- `DELETE /api/v1/memory/{conversation_id}/preferences/{key}`
- `DELETE /api/v1/memory/{conversation_id}/preferences`

The existing `POST /api/v1/chat` also stores messages beginning with `Remember that`, `Always`, or
`When preparing` as explicit preferences instead of guessing memory from ordinary conversation.

## Deliberate limits

- No authentication: the conversation UUID identifies a browser conversation, not a verified user.
- No full transcript storage.
- No semantic preference search; the preference list is intentionally small and exact.
- No automatic inference of sensitive personal facts.
- Preferences currently affect reminder signatures; other agent-specific preference application
  should be added only with a concrete use case.
- Clearing preferences does not delete workflow checkpoints or audit records.
- PostgreSQL schema setup runs at application startup for local development. A production
  deployment should execute migrations as a separate release step.
