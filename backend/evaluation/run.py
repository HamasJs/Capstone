import argparse
import asyncio
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from app.ai.embeddings import get_embedder
from app.core.config import get_settings
from app.rag.retriever import HybridRetriever
from app.workflows.supervisor import classify_intent

ROOT = Path(__file__).resolve().parent


def load_cases(name: str) -> list[dict[str, str]]:
    return json.loads((ROOT / name).read_text())


async def evaluate_rag() -> dict[str, Any]:
    retriever = HybridRetriever(get_embedder())
    cases = load_cases("rag_questions.json")
    results = []
    reciprocal_ranks = []
    hits = 0
    for case in cases:
        chunks = await retriever.retrieve(case["question"], case["company"], limit=5)
        titles = [chunk.title for chunk in chunks]
        try:
            rank = titles.index(case["expected_title"]) + 1
        except ValueError:
            rank = 0
        hits += int(rank > 0)
        reciprocal_ranks.append(1 / rank if rank else 0)
        results.append({**case, "retrieved_titles": titles, "rank": rank, "passed": rank > 0})
    return {
        "case_count": len(cases),
        "hit_rate_at_5": hits / len(cases),
        "mean_reciprocal_rank": sum(reciprocal_ranks) / len(cases),
        "cases": results,
    }


def evaluate_routing() -> dict[str, Any]:
    cases = load_cases("agent_tasks.json")
    results = []
    passed = 0
    for case in cases:
        actual = str(classify_intent({"message": case["message"]})["route"])
        ok = actual == case["expected_route"]
        passed += int(ok)
        results.append({**case, "actual_route": actual, "passed": ok})
    return {"case_count": len(cases), "accuracy": passed / len(cases), "cases": results}


def publish_langsmith(report: dict[str, Any]) -> None:
    from langsmith import Client

    now = datetime.now(UTC)
    Client().create_run(
        name="enterprise-ai-local-evaluation",
        run_type="chain",
        inputs={"suite": "capstone"},
        outputs=report,
        start_time=now,
        end_time=now,
        project_name="enterprise-ai-capstone-evaluation",
    )


async def main() -> None:
    parser = argparse.ArgumentParser(description="Run repeatable local capstone evaluations")
    parser.add_argument("--output", type=Path, default=ROOT / "latest-report.json")
    parser.add_argument("--langsmith", action="store_true")
    args = parser.parse_args()
    # Evaluation is run from the host as well as Docker; use the checked-in local indexes.
    get_settings().rag_index_path = ROOT.parent / "data" / "index"
    report = {
        "generated_at": datetime.now(UTC).isoformat(),
        "rag": await evaluate_rag(),
        "routing": evaluate_routing(),
    }
    args.output.write_text(json.dumps(report, indent=2))
    if args.langsmith:
        publish_langsmith(report)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    asyncio.run(main())
