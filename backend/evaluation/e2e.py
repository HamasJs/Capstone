import argparse
import asyncio
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import uuid4

import httpx

ROOT = Path(__file__).resolve().parent


def check(name: str, passed: bool, detail: str) -> dict[str, object]:
    return {"name": name, "passed": passed, "detail": detail}


async def post_json(
    client: httpx.AsyncClient, path: str, payload: dict[str, Any]
) -> dict[str, Any]:
    for attempt in range(2):
        try:
            response = await client.post(path, json=payload)
            if response.status_code not in {502, 503, 504} or attempt == 1:
                response.raise_for_status()
                return response.json()
        except httpx.TransportError:
            if attempt == 1:
                raise
        await asyncio.sleep(0.5)
    raise RuntimeError("Unreachable retry state")


async def evaluate(base_url: str) -> dict[str, Any]:
    conversation_id = str(uuid4())
    checks: list[dict[str, object]] = []
    cases = json.loads((ROOT / "e2e_cases.json").read_text())

    async with httpx.AsyncClient(base_url=base_url, timeout=90, follow_redirects=True) as client:
        page = await client.get("/")
        checks.append(
            check(
                "friendly UI",
                page.status_code == 200
                and "Ask a question" in page.text
                and "AGENT NETWORK" not in page.text,
                f"HTTP {page.status_code}; simplified UI markers checked",
            )
        )

        companies_response = await client.get("/api/companies")
        companies_response.raise_for_status()
        indexed = {
            item["name"] for item in companies_response.json()["companies"] if item["indexed"]
        }
        expected = {case["company"] for case in cases}
        checks.append(
            check(
                "all company indexes",
                expected <= indexed,
                f"{len(expected & indexed)}/{len(expected)} available",
            )
        )

        for case in cases:
            payload = await post_json(
                client,
                "/api/chat",
                {
                    "message": case["question"],
                    "company": case["company"],
                    "conversation_id": conversation_id,
                },
            )
            if not payload.get("citations"):
                payload = await post_json(
                    client,
                    "/api/chat",
                    {
                        "message": case["question"],
                        "company": case["company"],
                        "conversation_id": conversation_id,
                    },
                )
            citations = payload.get("citations", [])
            grounded = (
                payload.get("route") == "knowledge"
                and bool(payload.get("answer"))
                and bool(citations)
                and all(source.get("company") == case["company"] for source in citations)
            )
            checks.append(
                check(
                    f"knowledge: {case['company']}",
                    grounded,
                    f"route={payload.get('route')}; citations={len(citations)}",
                )
            )

        data = await post_json(
            client,
            "/api/chat",
            {
                "message": "Which invoices are overdue?",
                "company": "ZX Bank",
                "conversation_id": conversation_id,
            },
        )
        data_ok = data.get("route") == "data" and bool(data.get("data", {}).get("rows"))
        checks.append(
            check(
                "read-only data analysis",
                data_ok,
                f"rows={len(data.get('data', {}).get('rows', []))}",
            )
        )

        approval = await post_json(
            client,
            "/api/chat",
            {
                "message": "Draft an email to the finance manager",
                "company": "ZX Bank",
                "conversation_id": conversation_id,
            },
        )
        approval_data = approval.get("approval") or {}
        approval_ok = approval.get("requires_approval") is True and bool(
            approval_data.get("action_id")
        )
        checks.append(
            check(
                "human approval gate",
                approval_ok,
                f"requires_approval={approval.get('requires_approval')}",
            )
        )
        if approval_ok:
            rejected = await post_json(
                client, f"/api/actions/{approval_data['action_id']}", {"decision": "reject"}
            )
            checks.append(
                check(
                    "safe rejection",
                    rejected.get("status") == "rejected" and rejected.get("queued_messages") == 0,
                    f"status={rejected.get('status')}; queued={rejected.get('queued_messages')}",
                )
            )

        research = await post_json(
            client,
            "/api/chat",
            {
                "message": "Compare our security practices with the latest AWS recommendations",
                "company": "ZX Bank",
                "conversation_id": conversation_id,
            },
        )
        if not research.get("external_sources"):
            research = await post_json(
                client,
                "/api/chat",
                {
                    "message": (
                        "Compare our security practices with the latest AWS recommendations"
                    ),
                    "company": "ZX Bank",
                    "conversation_id": conversation_id,
                },
            )
        research_ok = (
            research.get("route") == "research"
            and bool(research.get("answer"))
            and bool(research.get("external_sources"))
        )
        checks.append(
            check(
                "grounded web research",
                research_ok,
                (
                    f"internal={len(research.get('citations', []))}; "
                    f"web={len(research.get('external_sources', []))}"
                ),
            )
        )

        history_response = await client.get(f"/api/history/{conversation_id}")
        history_response.raise_for_status()
        turns = history_response.json().get("turns", [])
        checks.append(
            check(
                "persistent session history",
                len(turns) >= len(cases) + 3,
                f"stored_turns={len(turns)}",
            )
        )

        pdf_response = await client.post(
            "/api/reports/pdf",
            json={
                "title": "Evaluation Report",
                "content": "Verified end-to-end report generation.",
                "sources": [],
            },
        )
        checks.append(
            check(
                "PDF generation",
                pdf_response.status_code == 200 and pdf_response.content.startswith(b"%PDF"),
                f"HTTP {pdf_response.status_code}; bytes={len(pdf_response.content)}",
            )
        )

    passed = sum(bool(item["passed"]) for item in checks)
    return {
        "generated_at": datetime.now(UTC).isoformat(),
        "base_url": base_url,
        "passed": passed,
        "total": len(checks),
        "success": passed == len(checks),
        "checks": checks,
    }


async def main() -> None:
    parser = argparse.ArgumentParser(description="Run the live user-facing end-to-end evaluation")
    parser.add_argument("--base-url", default="http://localhost:3000")
    parser.add_argument("--output", type=Path, default=ROOT / "latest-e2e-report.json")
    args = parser.parse_args()
    report = await evaluate(args.base_url.rstrip("/"))
    args.output.write_text(json.dumps(report, indent=2))
    print(json.dumps(report, indent=2))
    if not report["success"]:
        raise SystemExit(1)


if __name__ == "__main__":
    asyncio.run(main())
