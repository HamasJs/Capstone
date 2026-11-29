# Enterprise AI Operations Platform

A portfolio-grade foundation for safe, observable enterprise AI workflows. The platform routes business requests to specialized knowledge, data, research, and communication workflows while preserving human approval for consequential actions.

## Complete capstone status (Phase 6)

Implemented:

- FastAPI API with typed request and response contracts
- LangGraph supervisor with safe multi-intent routing
- Specialist workflow boundaries for knowledge, data, research, and communication
- User-friendly Next.js chat with persistent session history and hidden internal routing/traces
- PostgreSQL persistence and Redis caching/rate limiting
- Structured JSON logging, environment configuration, CORS, health checks, and tests
- Docker-based local development

The Knowledge Agent uses metadata-filtered hybrid retrieval, reranking, grounded Gemini
generation, and citations. The Data/Communication workflow can find overdue invoices,
prepare editable reminders, pause for approval, and queue approved drafts to a local mock
outbox. The Research Agent combines internal retrieval with Tavily domain-constrained search,
then uses Gemini for a cited comparison. Internal and authoritative web sources remain separate.
PostgreSQL durably stores LangGraph approval checkpoints, browser-conversation preferences, task
history, immutable action hashes, and audit events. The Data Analyst supports schema-aware,
validated read-only SQL. Results can be downloaded as sourced PDF reports. Communication defaults
to a mock outbox; Gmail, Slack, and WhatsApp adapters activate only when live mode and credentials
are deliberately configured. Gemini and OpenAI-compatible generation providers are supported.

## Quick start with Docker

```bash
cp .env.example .env
docker compose up --build
```

Build all company knowledge indexes once:

```bash
docker compose exec backend python -m app.rag.ingestion --all
```

Open:

- Console: http://localhost:3000
- API documentation: http://localhost:8000/docs
- Health check: http://localhost:8000/api/v1/health

## Local development

Backend:

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -e '.[dev]'
uvicorn app.main:app --reload
```

Frontend:

```bash
cd frontend
npm install
npm run dev
```

The frontend server expects the backend at `http://localhost:8000` unless `BACKEND_URL` is set.

## API example

```bash
curl -X POST http://localhost:8000/api/v1/chat \
  -H 'Content-Type: application/json' \
  -d '{"message":"What is ZX Bank leave policy?","company":"ZX Bank"}'
```

## Project map

```text
backend/app/
├── agents/       Specialist agent boundaries
├── api/          HTTP routes
├── core/         Configuration and logging
├── schemas/      Typed API contracts
└── workflows/    LangGraph orchestration

frontend/
├── app/           Next.js App Router pages and API proxy
└── components/    Interactive operations console

datasets/          Existing multi-company corpus (preserved)
```

## Architecture guide

See [`docs/PHASE_2_GUIDE.md`](docs/PHASE_2_GUIDE.md) for retrieval and
[`docs/PHASE_3_GUIDE.md`](docs/PHASE_3_GUIDE.md) for the operations workflow, every new
file and responsibility, and [`docs/PHASE_4_GUIDE.md`](docs/PHASE_4_GUIDE.md) for grounded
research. See [`docs/PHASE_5_GUIDE.md`](docs/PHASE_5_GUIDE.md) for checkpoint durability and
preference memory, and [`docs/PHASE_6_GUIDE.md`](docs/PHASE_6_GUIDE.md) for the completed scope,
safety model, evaluation, providers, and deployment boundary.

## Evaluation

Run `make eval` for deterministic retrieval and routing evaluations. With the Docker stack
running, use `make eval-e2e` to verify the complete browser-facing flow across all five companies,
data analysis, research, approval safety, history persistence, and PDF generation. Add
`--langsmith` to the deterministic Python evaluation command when LangSmith reporting is
configured. Cloud Run templates are under `deploy/cloudrun/`.
# Capstone
