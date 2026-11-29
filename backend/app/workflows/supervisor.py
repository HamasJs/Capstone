from typing import TypedDict

from langgraph.graph import END, START, StateGraph
from langsmith import traceable

from app.agents.specialists import (
    run_communication_agent,
    run_data_agent,
    run_knowledge_agent,
    run_research_agent,
    scaffold_answer,
)
from app.schemas.chat import AgentRoute
from app.schemas.operations import ApprovalRequest


class SupervisorState(TypedDict, total=False):
    message: str
    company: str | None
    route: AgentRoute
    answer: str
    trace: list[dict[str, str]]
    citations: list[dict[str, object]]
    sufficient_evidence: bool
    approval: dict[str, object]
    external_sources: list[dict[str, str]]
    preferences: list[str]
    data: dict[str, object]


ROUTE_TERMS: dict[AgentRoute, tuple[str, ...]] = {
    AgentRoute.COMMUNICATION: ("send", "email", "slack", "whatsapp", "message", "draft"),
    AgentRoute.DATA: ("customer", "invoice", "order", "ticket", "employee", "sql", "sales"),
    AgentRoute.RESEARCH: ("research", "compare", "latest", "web", "external", "recommendation"),
    AgentRoute.KNOWLEDGE: (
        "policy",
        "document",
        "handbook",
        "leave",
        "refund",
        "internal",
        "bank",
        "account",
        "loan",
        "cheque",
        "atm",
        "credit card",
        "netbanking",
        "fraud",
    ),
}


@traceable(name="supervisor.classify_intent", run_type="chain")
def classify_intent(state: SupervisorState) -> SupervisorState:
    message = state["message"].lower()
    route = AgentRoute.GENERAL
    # Requests that combine recipients/business records with drafting or sending
    # must start in the data workflow; it will hand the prepared action to approval.
    if any(term in message for term in ROUTE_TERMS[AgentRoute.DATA]) and any(
        term in message for term in ROUTE_TERMS[AgentRoute.COMMUNICATION]
    ):
        route = AgentRoute.DATA
    for candidate, terms in ROUTE_TERMS.items():
        if route != AgentRoute.GENERAL:
            break
        if any(term in message for term in terms):
            route = candidate
            break

    capability_questions = (
        "what can you do",
        "how can you help",
        "who are you",
        "help me use",
    )
    if route == AgentRoute.GENERAL and not any(term in message for term in capability_questions):
        # A selected workspace represents an internal knowledge boundary. Unknown product,
        # policy, and how-to wording must still be searched instead of falling into scaffolding.
        route = AgentRoute.KNOWLEDGE

    return {
        "route": route,
        "trace": [
            {
                "node": "supervisor",
                "status": "completed",
                "detail": f"Routed request to {route.value} workflow",
            }
        ],
    }


@traceable(name="supervisor.run_specialist", run_type="chain")
async def run_specialist(state: SupervisorState) -> SupervisorState:
    route = state["route"]
    trace = [*state.get("trace", [])]
    trace.append(
        {
            "node": f"{route.value}_agent",
            "status": "scaffold",
            "detail": "Specialist boundary reached successfully",
        }
    )
    if route == AgentRoute.KNOWLEDGE:
        result = await run_knowledge_agent(state["message"], state.get("company"))
        citations = [
            {
                "source_id": chunk.source_id,
                "title": chunk.title,
                "company": chunk.company,
                "source_path": chunk.source_path,
                "excerpt": chunk.text[:360],
                "score": round(chunk.rerank_score, 4),
            }
            for chunk in result.chunks
        ]
        trace[-1] = {
            "node": "knowledge_agent",
            "status": "completed",
            "detail": f"Returned {len(citations)} cited sources",
        }
        return {
            "answer": result.answer,
            "citations": citations,
            "sufficient_evidence": result.sufficient_evidence,
            "trace": trace,
        }
    if route == AgentRoute.DATA:
        result = await run_data_agent(state["message"], state.get("preferences", []))
        if not isinstance(result, ApprovalRequest):
            trace[-1] = {
                "node": "data_agent",
                "status": "completed",
                "detail": (
                    f"Executed one validated read-only query and returned {len(result.rows)} rows"
                ),
            }
            return {
                "answer": result.answer,
                "data": {
                    "columns": result.columns,
                    "rows": result.rows,
                    "sql": result.sql,
                },
                "citations": [],
                "trace": trace,
            }
        approval = result
        trace[-1] = {
            "node": "data_agent",
            "status": "awaiting_approval",
            "detail": f"Prepared {len(approval.drafts)} drafts; no messages sent",
        }
        return {
            "answer": approval.summary,
            "approval": approval.model_dump(mode="json"),
            "citations": [],
            "trace": trace,
        }
    if route == AgentRoute.RESEARCH:
        result = await run_research_agent(state["message"], state.get("company"))
        citations = [
            {
                "source_id": chunk.source_id,
                "title": chunk.title,
                "company": chunk.company,
                "source_path": chunk.source_path,
                "excerpt": chunk.text[:360],
                "score": round(chunk.rerank_score, 4),
            }
            for chunk in result.internal_chunks
        ]
        external_sources = [source.model_dump(mode="json") for source in result.web_sources]
        trace[-1] = {
            "node": "research_agent",
            "status": "completed" if result.sufficient_evidence else "insufficient_evidence",
            "detail": (
                f"Compared {len(citations)} internal and "
                f"{len(external_sources)} authoritative web sources"
            ),
        }
        return {
            "answer": result.answer,
            "citations": citations,
            "external_sources": external_sources,
            "sufficient_evidence": result.sufficient_evidence,
            "trace": trace,
        }
    if route == AgentRoute.COMMUNICATION:
        approval = await run_communication_agent(state["message"])
        trace[-1] = {
            "node": "communication_agent",
            "status": "awaiting_approval",
            "detail": "Prepared a channel-specific draft; no external action taken",
        }
        return {
            "answer": approval.summary,
            "approval": approval.model_dump(mode="json"),
            "citations": [],
            "trace": trace,
        }
    return {"answer": scaffold_answer(route), "citations": [], "trace": trace}


def build_supervisor():
    graph = StateGraph(SupervisorState)
    graph.add_node("classify_intent", classify_intent)
    graph.add_node("run_specialist", run_specialist)
    graph.add_edge(START, "classify_intent")
    graph.add_edge("classify_intent", "run_specialist")
    graph.add_edge("run_specialist", END)
    return graph.compile()


supervisor = build_supervisor()
