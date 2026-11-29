from typing import TypedDict
from uuid import uuid4

from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt
from langsmith import traceable

from app.db.models import AuditEvent, PendingAction
from app.db.session import session_scope
from app.schemas.operations import ApprovalRequest, ReminderDraft
from app.tools.communication import queue_mock_messages, reject_action
from app.tools.database import find_overdue_invoices


class ReminderState(TypedDict, total=False):
    request: str
    action_id: str
    drafts: list[dict[str, object]]
    decision: str
    queued_messages: int
    status: str
    preferences: list[str]
    action_type: str


def analyze_invoices(state: ReminderState) -> ReminderState:
    if state.get("drafts"):
        return {}
    invoices = find_overdue_invoices()
    preferences = " ".join(state.get("preferences", []))
    normalized_preferences = preferences.lower()
    signature = "Finance Operations"
    marker = "sign them as "
    if marker in normalized_preferences:
        marker_index = normalized_preferences.index(marker) + len(marker)
        signature = preferences[marker_index:].split(".", 1)[0].strip()[:80]
    drafts = [
        ReminderDraft(
            customer_id=invoice.customer_id,
            customer_name=invoice.customer_name,
            recipient=invoice.email,
            channel=invoice.preferred_channel,
            invoice_number=invoice.invoice_number,
            amount=invoice.amount,
            due_date=invoice.due_date.isoformat(),
            subject=f"Payment reminder: {invoice.invoice_number}",
            body=(
                f"Hello {invoice.customer_name},\n\n"
                f"This is a reminder that invoice {invoice.invoice_number} for "
                f"SAR {invoice.amount:,.2f} was due on {invoice.due_date.isoformat()}. "
                "Please arrange payment or contact our finance team if you need assistance.\n\n"
                f"Regards,\n{signature}"
            ),
        )
        for invoice in invoices
    ]
    return {"drafts": [draft.model_dump() for draft in drafts]}


def create_pending_action(state: ReminderState) -> ReminderState:
    action_id = state["action_id"]
    with session_scope() as session:
        session.add(
            PendingAction(
                id=action_id,
                action_type=state.get("action_type", "send_invoice_reminders"),
                status="pending_approval",
                payload={"drafts": state["drafts"]},
            )
        )
        session.add(
            AuditEvent(
                action_id=action_id,
                event_type="approval_requested",
                detail={"draft_count": len(state["drafts"])},
            )
        )
    return {"action_id": action_id}


def request_approval(state: ReminderState) -> ReminderState:
    response = interrupt(
        {
            "action_id": state["action_id"],
            "action_type": state.get("action_type", "send_invoice_reminders"),
            "drafts": state["drafts"],
        }
    )
    return {
        "decision": response["decision"],
        "drafts": response.get("drafts") or state["drafts"],
    }


def route_decision(state: ReminderState) -> str:
    return state["decision"]


def execute_action(state: ReminderState) -> ReminderState:
    drafts = [ReminderDraft.model_validate(draft) for draft in state["drafts"]]
    count = queue_mock_messages(state["action_id"], drafts)
    return {"status": "executed", "queued_messages": count}


def reject_pending_action(state: ReminderState) -> ReminderState:
    reject_action(state["action_id"])
    return {"status": "rejected", "queued_messages": 0}


def build_reminder_graph(checkpointer: BaseCheckpointSaver):
    graph = StateGraph(ReminderState)
    graph.add_node("analyze_invoices", analyze_invoices)
    graph.add_node("create_pending_action", create_pending_action)
    graph.add_node("request_approval", request_approval)
    graph.add_node("execute_action", execute_action)
    graph.add_node("reject_action", reject_pending_action)
    graph.add_edge(START, "analyze_invoices")
    graph.add_edge("analyze_invoices", "create_pending_action")
    graph.add_edge("create_pending_action", "request_approval")
    graph.add_conditional_edges(
        "request_approval",
        route_decision,
        {"approve": "execute_action", "reject": "reject_action"},
    )
    graph.add_edge("execute_action", END)
    graph.add_edge("reject_action", END)
    return graph.compile(checkpointer=checkpointer)


reminder_graph = None


def set_reminder_graph(graph: object) -> None:
    global reminder_graph
    reminder_graph = graph


def get_reminder_graph():
    if reminder_graph is None:
        raise RuntimeError("Reminder workflow is not initialized")
    return reminder_graph


async def prepare_reminders(request: str, preferences: list[str] | None = None) -> ApprovalRequest:
    return await prepare_action(request, preferences=preferences)


@traceable(name="approval.prepare_action", run_type="chain")
async def prepare_action(
    request: str,
    drafts: list[ReminderDraft] | None = None,
    action_type: str = "send_invoice_reminders",
    preferences: list[str] | None = None,
) -> ApprovalRequest:
    action_id = str(uuid4())
    initial: ReminderState = {
        "request": request,
        "action_id": action_id,
        "preferences": preferences or [],
        "action_type": action_type,
    }
    if drafts:
        initial["drafts"] = [draft.model_dump() for draft in drafts]
    result = await get_reminder_graph().ainvoke(
        initial,
        config={"configurable": {"thread_id": action_id}},
    )
    drafts = [ReminderDraft.model_validate(draft) for draft in result["drafts"]]
    return ApprovalRequest(
        action_id=result["action_id"],
        action_type=action_type,
        summary=(
            f"Review {len(drafts)} message draft{'s' if len(drafts) != 1 else ''} before execution."
        ),
        drafts=drafts,
    )


@traceable(name="approval.decide_action", run_type="chain")
async def decide_action(
    action_id: str, decision: str, drafts: list[ReminderDraft] | None
) -> ReminderState:
    payload: dict[str, object] = {"decision": decision}
    if drafts is not None:
        payload["drafts"] = [draft.model_dump() for draft in drafts]
    return await get_reminder_graph().ainvoke(
        Command(resume=payload), config={"configurable": {"thread_id": action_id}}
    )
