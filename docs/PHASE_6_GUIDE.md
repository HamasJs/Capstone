# Phase 6 - Completion and production hardening

Phase 6 closes the original capstone scope:

- Multi-intent routing sends customer communication requests through data selection first.
- The Data Analyst uses model-generated PostgreSQL that is validated against an allowlist,
  restricted to one `SELECT`, executed in a read-only transaction, timed out, and row-limited.
- Communication supports Gmail, Slack, and WhatsApp adapters after a durable LangGraph approval.
  Mock outbox mode remains the safe default.
- Approved payloads are SHA-256 hashed and included in the audit event.
- Conversation preferences, task history, approval checkpoints, and audit events are durable.
- Redis provides cache and rate-limit state with graceful fallback.
- Gemini and OpenAI-compatible generation providers share one application interface.
- Research and knowledge results can be exported to a paginated PDF with sources.
- API-key authentication, structured logging, metrics, Docker, and Cloud Run templates cover the
  production boundary.
- Versioned evaluation cases measure retrieval hit@5, MRR, and routing accuracy, with optional
  LangSmith publishing.

## Safety model

Live communication is enabled only when `COMMUNICATION_MODE=live` and the selected provider's
credentials exist. Public demos should always use `mock`. SQL never accepts mutation statements,
multiple statements, unknown tables, PostgreSQL catalogues, or unbounded output.

## Verification

```bash
make test
make lint
make eval
cd frontend && npm run build
```

External Gemini, Tavily, Gmail, Slack, WhatsApp, and LangSmith calls require the corresponding
credentials. Their adapters are implemented, but a local CI run intentionally does not perform
real-world side effects.

## Full-time LangSmith tracing

Set `LANGSMITH_API_KEY`, `LANGSMITH_TRACING=true`, and `LANGSMITH_PROJECT`, then restart the
backend. The application creates nested spans for the HTTP chat request, supervisor routing,
specialist agent, hybrid retriever, model generation, Tavily search, validated SQL tool,
approval workflow, and communication executor. Provider clients and credential-bearing settings
are removed from traced inputs, and embedding vectors are replaced by compact retrieval evidence.

Check `GET /api/v1/tracing/status` after restart. Chat responses also include
`metadata.langsmith_run_id`, which can be used to locate the complete trace in LangSmith.
