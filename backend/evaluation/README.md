# Evaluation suite

Run from `backend/`:

```bash
python -m evaluation.run
```

The suite measures hybrid-retrieval hit rate at five, mean reciprocal rank, and supervisor
routing accuracy using versioned JSON cases. The complete per-case report is written to
`evaluation/latest-report.json`. Add `--langsmith` to publish the summary when LangSmith is
configured.

RAG answer correctness and citation faithfulness require a configured generation model and are
kept separate from this deterministic retrieval suite so CI remains repeatable and inexpensive.

Run the live, user-facing suite while Docker is running:

```bash
python -m evaluation.e2e
```

This calls the Next.js proxy just like the browser and verifies all five knowledge workspaces,
grounded citations, data analysis, approval rejection with zero queued messages, web research,
PostgreSQL conversation history, and PDF generation. It uses configured Gemini and Tavily APIs.
