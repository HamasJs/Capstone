# Phase 4: Grounded Research Agent

## What it does

The focused Phase 4 request is:

```text
Compare our security practices with the latest AWS security recommendations.
```

Use the `Velvera Technologies` workspace because its indexed product material contains security
practices. The flow is:

```text
Supervisor → Research Agent → internal hybrid retrieval
                           → Tavily domain-constrained search
                           → Gemini 3.5 Flash-Lite synthesis
                           → cited comparison + two source groups
```

The answer must distinguish internal evidence, current external guidance, gaps, recommendations,
and inference. If either side lacks evidence, the API marks the result insufficient rather than
pretending the comparison is complete.

## Files and responsibilities

- `backend/app/research/models.py` — typed research result and external web source.
- `backend/app/research/service.py` — retrieves internal chunks, calls Tavily, sends both evidence
  sets to Gemini, validates cited IDs, and records the access date.
- `backend/app/research/__init__.py` — research package marker; no runtime logic.
- `backend/app/tools/web_search.py` — Tavily tool with a reviewed domain allowlist, basic search
  depth, six-result cap, and 0.5 relevance threshold.
- `backend/app/ai/gemini.py` — synthesizes only supplied internal and Tavily evidence into a typed
  answer with explicit cited source IDs; it does not perform web search.
- `backend/app/agents/specialists.py` — exposes the Research Agent boundary and safe provider-error
  handling.
- `backend/app/workflows/supervisor.py` — turns the research result into internal citations,
  external sources, and an execution trace.
- `backend/app/schemas/chat.py` — adds the typed `external_sources` response field.
- `backend/app/api/routes.py` — returns external sources and reports platform phase 4.
- `frontend/components/agent-console.tsx` — renders external source links separately from internal
  document cards and adds the Phase 4 example prompt.
- `frontend/app/page.tsx` — marks Research ready.
- `frontend/app/globals.css` — visually distinguishes web evidence from internal evidence.
- `backend/tests/test_research.py` — verifies routing, source controls, Tavily configuration, and
  relevance filtering.
- `backend/tests/test_api.py` — verifies the current phase marker.

## Why Tavily

Tavily returns agent-oriented search results with URLs, snippets, scores, and explicit domain
constraints. Phase 4 performs one `basic` search per request, which costs one Tavily credit, and
does not request Tavily's generated answer because Gemini owns synthesis.

## Source controls

The Tavily request is restricted to AWS/Amazon, NIST, CISA, ENISA, ISO, Google Cloud, and
Microsoft Learn. Results below 0.5 relevance are discarded, then a second source check runs before
display. Blogs, forums, social media, and generic search summaries are excluded.

## Configuration

Create a key at `https://app.tavily.com`, then set it in the project `.env`:

```env
TAVILY_API_KEY=tvly-your-key
```

Restart the backend after changing `.env`. Without the key, the UI reports a configuration error
and marks the result insufficient instead of silently falling back to ungrounded generation.

## Deliberate limits

- One search provider: Tavily.
- One comparison workflow, not a generic autonomous browsing agent.
- No arbitrary URL crawling or scraping.
- No generated report files yet; the comparison is returned in the UI.
- The authoritative-domain markers are code-reviewed configuration, not model-selected trust.
- External sources are current at request time and include their access date.
