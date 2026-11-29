from io import BytesIO
from uuid import UUID

from fastapi import APIRouter, HTTPException, Response, status
from fastapi.responses import StreamingResponse
from langsmith import traceable
from langsmith.run_helpers import get_current_run_tree
from sqlalchemy import select

from app.core.cache import cache_get, cache_set, cache_status
from app.core.config import get_settings
from app.db.models import OutboxMessage, PendingAction
from app.db.session import session_scope
from app.memory.service import (
    clear_preferences,
    delete_preference,
    extract_explicit_preference,
    get_history,
    list_preferences,
    preference_values,
    record_turn,
    save_preference,
)
from app.rag.catalog import COMPANIES
from app.rag.index import index_file
from app.reports.service import create_pdf_report
from app.schemas.chat import ChatRequest, ChatResponse
from app.schemas.memory import PreferenceCreate, PreferenceItem, PreferenceList
from app.schemas.operations import (
    ActionDecisionRequest,
    ActionDecisionResponse,
    OutboxItem,
)
from app.schemas.reports import ReportRequest
from app.workflows.reminders import decide_action
from app.workflows.supervisor import supervisor

router = APIRouter()


@router.get("/health", tags=["system"])
async def health() -> dict[str, str]:
    settings = get_settings()
    return {
        "status": "ok",
        "service": settings.app_name,
        "version": settings.app_version,
        "environment": settings.app_env,
        "cache": await cache_status(),
    }


@router.get("/tracing/status", tags=["system"])
async def tracing_status() -> dict[str, object]:
    settings = get_settings()
    return {
        "enabled": bool(settings.langsmith_api_key and settings.langsmith_tracing),
        "project": settings.langsmith_project,
        "api_key_configured": bool(settings.langsmith_api_key),
        "captured_spans": [
            "chat",
            "supervisor",
            "specialist_agent",
            "retrieval",
            "model_generation",
            "web_search",
            "sql_execution",
            "approval",
            "communication_execution",
        ],
    }


@router.get("/knowledge/companies", tags=["knowledge"])
async def knowledge_companies() -> dict[str, list[dict[str, object]]]:
    cached = await cache_get("knowledge:companies:v1")
    if cached:
        return cached
    result = {
        "companies": [
            {"name": spec.name, "indexed": index_file(spec.name).exists()} for spec in COMPANIES
        ]
    }
    await cache_set("knowledge:companies:v1", result, ttl_seconds=60)
    return result


@router.post("/chat", response_model=ChatResponse, tags=["agents"])
@traceable(name="enterprise_ai.chat", run_type="chain")
async def chat(request: ChatRequest) -> ChatResponse:
    root_run = get_current_run_tree()
    preference = extract_explicit_preference(request.message)
    if preference:
        await save_preference(request.conversation_id, preference)
        return ChatResponse(
            conversation_id=request.conversation_id,
            route="general",
            answer=f"Saved this preference for this conversation: {preference}",
            trace=[
                {
                    "node": "memory",
                    "status": "completed",
                    "detail": "Saved an explicit conversation preference",
                }
            ],
            metadata={"phase": 5, "memory_saved": True},
        )
    preferences = await preference_values(request.conversation_id)
    result = await supervisor.ainvoke(
        {
            "message": request.message,
            "company": request.company,
            "preferences": preferences,
            "trace": [],
        }
    )
    response = ChatResponse(
        conversation_id=request.conversation_id,
        route=result["route"],
        answer=result["answer"],
        requires_approval=result.get("approval") is not None,
        citations=result.get("citations", []),
        external_sources=result.get("external_sources", []),
        trace=result["trace"],
        metadata={
            "company": request.company,
            "phase": 5,
            "sufficient_evidence": result.get("sufficient_evidence"),
            "memory_count": len(preferences),
            "langsmith_run_id": str(root_run.id) if root_run else None,
        },
        approval=result.get("approval"),
        data=result.get("data"),
    )
    approval = result.get("approval") or {}
    record_turn(
        request.conversation_id,
        request.company,
        str(result["route"]),
        request.message,
        result["answer"],
        approval.get("action_id"),
        {
            "trace": result.get("trace", []),
            "citations": result.get("citations", []),
            "external_sources": result.get("external_sources", []),
            "data": result.get("data"),
        },
    )
    return response


@router.get("/memory/{conversation_id}/history", tags=["memory"])
async def conversation_history(conversation_id: UUID) -> dict[str, list[dict[str, object]]]:
    return {"turns": get_history(conversation_id)}


@router.get(
    "/memory/{conversation_id}/preferences",
    response_model=PreferenceList,
    tags=["memory"],
)
async def get_preferences(conversation_id: UUID) -> PreferenceList:
    return PreferenceList(preferences=await list_preferences(conversation_id))


@router.post(
    "/memory/{conversation_id}/preferences",
    response_model=PreferenceItem,
    status_code=status.HTTP_201_CREATED,
    tags=["memory"],
)
async def create_preference(conversation_id: UUID, request: PreferenceCreate) -> PreferenceItem:
    key = await save_preference(conversation_id, request.value)
    items = await list_preferences(conversation_id)
    return PreferenceItem.model_validate(next(item for item in items if item["key"] == key))


@router.delete(
    "/memory/{conversation_id}/preferences/{key}",
    status_code=status.HTTP_204_NO_CONTENT,
    tags=["memory"],
)
async def remove_preference(conversation_id: UUID, key: str) -> Response:
    await delete_preference(conversation_id, key)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.delete(
    "/memory/{conversation_id}/preferences",
    tags=["memory"],
)
async def remove_all_preferences(conversation_id: UUID) -> dict[str, int]:
    return {"deleted": await clear_preferences(conversation_id)}


@router.post(
    "/actions/{action_id}/decision",
    response_model=ActionDecisionResponse,
    tags=["actions"],
)
@traceable(name="enterprise_ai.action_decision", run_type="chain")
async def action_decision(action_id: str, request: ActionDecisionRequest) -> ActionDecisionResponse:
    with session_scope() as session:
        action = session.get(PendingAction, action_id)
        if action is None:
            raise HTTPException(status_code=404, detail="Pending action not found")
        if action.status != "pending_approval":
            raise HTTPException(status_code=409, detail=f"Action has already been {action.status}")
    try:
        result = await decide_action(action_id, request.decision, request.drafts)
    except ValueError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
    status = result.get("status", "rejected")
    queued = result.get("queued_messages", 0)
    message = (
        f"Approved and queued {queued} mock messages."
        if status == "executed"
        else "Action rejected; nothing was queued."
    )
    return ActionDecisionResponse(
        action_id=action_id,
        status=status,
        message=message,
        queued_messages=queued,
    )


@router.get("/outbox", response_model=list[OutboxItem], tags=["actions"])
async def outbox() -> list[OutboxItem]:
    with session_scope() as session:
        messages = session.scalars(select(OutboxMessage).order_by(OutboxMessage.id)).all()
        return [
            OutboxItem(
                id=item.id,
                action_id=item.action_id,
                recipient=item.recipient,
                subject=item.subject,
                status=item.status,
            )
            for item in messages
        ]


@router.post("/reports/pdf", tags=["reports"])
@traceable(name="enterprise_ai.pdf_report", run_type="tool")
async def pdf_report(request: ReportRequest) -> StreamingResponse:
    content = create_pdf_report(request)
    return StreamingResponse(
        BytesIO(content),
        media_type="application/pdf",
        headers={"Content-Disposition": 'attachment; filename="enterprise-ai-report.pdf"'},
    )
