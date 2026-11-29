# Phase 2 Guide: Knowledge Agent

This document is the audit map for Phase 2. It explains the complete request path, every
file added or changed for this phase, and the boundaries chosen to avoid over-engineering.

## What Phase 2 does

For a knowledge question, the system:

1. Routes the question to the Knowledge Agent.
2. Loads only the selected company's prebuilt index.
3. Runs BM25 keyword search and Gemini vector search.
4. Combines both rankings with Reciprocal Rank Fusion (RRF).
5. Reranks the candidates with a transparent scoring formula.
6. Gives Gemini only the highest-ranked internal passages.
7. Returns a grounded answer and structured source cards.

The ZX Bank corpus does not contain a leave policy. Asking about leave is therefore an
intentional negative test: the correct response is insufficient evidence.

## Indexed corpus

| Company | Markdown documents | Indexed chunks |
|---|---:|---:|
| ZX Bank | 71 | 266 |
| Aventro Motors | 50 | 166 |
| Cendara University | 40 | 283 |
| CloudWay | 37 | 136 |
| Velvera Technologies | 38 | 197 |
| **Total** | **236** | **1,048** |

## Runtime flow

```text
frontend/components/agent-console.tsx
  POST /api/chat
    → frontend/app/api/chat/route.ts
      POST /api/v1/chat
        → backend/app/api/routes.py
          → backend/app/workflows/supervisor.py
            → backend/app/agents/specialists.py
              → backend/app/rag/service.py
                → backend/app/rag/retriever.py
                  → backend/app/rag/index.py
                  → backend/app/ai/gemini.py (query embedding)
                → backend/app/ai/gemini.py (grounded answer)
          ← answer + citations + trace
  ← rendered answer and source cards
```

## Ingestion flow

```text
datasets/<Company>/md/*.md
  → backend/app/rag/ingestion.py
    → backend/app/rag/chunking.py
    → backend/app/ai/embeddings.py (document embeddings)
    → backend/data/index/<company>.json
```

Only Markdown is ingested. The DOCX, HTML, PDF, and PPTX directories contain duplicate
versions of the same documents and would otherwise create duplicate search results.

## Phase 2 files

### AI provider

- `backend/app/ai/__init__.py`: Marks the AI provider package.
- `backend/app/ai/gemini.py`: The only file that imports the Gemini SDK. It creates the
  client, embeds documents and queries, and requests a structured grounded answer.
- `backend/app/ai/embeddings.py`: Selects the embedding provider. `local` uses transparent
  hashed word and character features; `gemini` delegates to the official Gemini embedding
  API. Local mode is the default because the configured API currently returns quota error 429
  for embedding requests.
- `backend/app/core/config.py`: Declares model names, embedding dimensions, dataset path,
  and index path. Secrets remain environment variables.

### RAG pipeline

- `backend/app/rag/catalog.py`: The five supported company names and their dataset directory
  mapping. It keeps the `CloudWay` → `CloudWay-24` filesystem mismatch in one place.
- `backend/app/rag/models.py`: Internal typed records for indexed and retrieved chunks.
- `backend/app/rag/chunking.py`: Small paragraph-aware Markdown chunker.
- `backend/app/rag/index.py`: Reads and writes the per-company JSON vector index.
- `backend/app/rag/ingestion.py`: CLI that reads Markdown, chunks it, embeds it in batches,
  and writes an idempotent replacement index.
- `backend/app/rag/retriever.py`: Company filtering, BM25, cosine similarity, RRF, and the
  final deterministic reranker.
- `backend/app/rag/service.py`: Coordinates retrieval and grounded generation. It also
  drops citations that were not returned by the model.

### Agent and API integration

- `backend/app/agents/specialists.py`: Replaces only the Knowledge Agent scaffold with the
  real service. Other agents remain Phase 1 scaffolds.
- `backend/app/workflows/supervisor.py`: Carries citations and evidence status through the
  LangGraph state.
- `backend/app/schemas/chat.py`: Defines the public citation response shape.
- `backend/app/api/routes.py`: Returns Phase 2 results through the existing chat endpoint.

### Frontend

- `frontend/components/agent-console.tsx`: Displays answer sources, excerpts, relevance,
  the company selector, and the existing execution trace.
- `frontend/app/api/companies/route.ts`: Proxies the backend company catalog without exposing
  the internal Docker hostname to the browser.
- `frontend/app/globals.css`: Styles the source cards without adding a UI library.

### Configuration and verification

- `.env.example`: Documents Gemini and RAG environment variables.
- `backend/pyproject.toml`: Adds only the Gemini SDK, NumPy, and BM25 dependency.
- `backend/tests/test_rag.py`: Tests chunking, fusion, and transparent reranking.
- `backend/tests/test_api.py`: Tests Knowledge Agent routing and the Phase 2 response.
- `.gitignore`: Excludes generated embedding indexes, which can be rebuilt.
- `README.md`: Adds the one-time ingestion command and links to this guide.

## Deliberately not implemented

- No vector database. A JSON index is enough for this small capstone corpus.
- No PostgreSQL schema for documents yet.
- No background ingestion worker or queue.
- No ingestion API exposed to the public frontend.
- No PDF, DOCX, HTML, or PPTX parsers because Markdown duplicates already exist.
- No learned cross-encoder reranker. The current formula is visible and testable.
- No free-form company names; the selector only exposes indexed catalog entries.
- No automatic web search in knowledge answers.

These can be introduced only when corpus size, latency, or product requirements justify them.

The shared generation model is configured as `gemini-3.5-flash-lite`, a stable, low-cost
model suited to routine agent work and document parsing. The model remains an environment
setting so a future specialist can explicitly use a stronger model without changing agent code.

## Commands

```bash
# Build/rebuild every company index
docker compose exec backend python -m app.rag.ingestion --all

# Or rebuild one company
docker compose exec backend python -m app.rag.ingestion --company "ZX Bank"

# Optional: use Gemini embeddings when that API has available quota
RAG_EMBEDDING_PROVIDER=gemini python -m app.rag.ingestion --company "ZX Bank"

# Run backend tests
cd backend && .venv/bin/pytest -q

# Check backend style
cd backend && .venv/bin/ruff check .

# Check and build the frontend
cd frontend && npm run lint && npm run build
```

## Expected tests

Positive question:

```text
How do I apply for a cheque book?
```

Expected: grounded steps plus at least one citation to `Apply for a Cheque Book.md`.

Negative question:

```text
What is ZX Bank's leave policy?
```

Expected: a clear insufficient-evidence answer with no invented policy or citation.
