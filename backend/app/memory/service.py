from uuid import UUID, uuid4

from sqlalchemy import select

from app.db.models import ConversationTurn
from app.db.session import session_scope
from app.workflows.runtime import get_memory_store


def preference_namespace(conversation_id: UUID) -> tuple[str, ...]:
    return ("conversation", str(conversation_id), "preferences")


def extract_explicit_preference(message: str) -> str | None:
    normalized = message.strip()
    lowered = normalized.lower()
    prefixes = ("remember that ", "always ", "when preparing ")
    if not lowered.startswith(prefixes):
        return None
    if lowered.startswith("remember that "):
        return normalized[len("remember that ") :].strip()
    return normalized


async def save_preference(conversation_id: UUID, value: str) -> str:
    key = str(uuid4())
    await get_memory_store().aput(
        preference_namespace(conversation_id), key, {"value": value}, index=False
    )
    return key


async def list_preferences(conversation_id: UUID) -> list[dict[str, str]]:
    items = await get_memory_store().asearch(preference_namespace(conversation_id), limit=100)
    return [
        {
            "key": item.key,
            "value": str(item.value.get("value", "")),
            "created_at": item.created_at.isoformat(),
        }
        for item in items
    ]


async def preference_values(conversation_id: UUID) -> list[str]:
    return [item["value"] for item in await list_preferences(conversation_id)]


async def delete_preference(conversation_id: UUID, key: str) -> None:
    await get_memory_store().adelete(preference_namespace(conversation_id), key)


async def clear_preferences(conversation_id: UUID) -> int:
    items = await list_preferences(conversation_id)
    for item in items:
        await delete_preference(conversation_id, item["key"])
    return len(items)


def record_turn(
    conversation_id: UUID,
    company: str | None,
    route: str,
    message: str,
    answer: str,
    action_id: str | None,
    detail: dict[str, object],
) -> None:
    with session_scope() as session:
        session.add(
            ConversationTurn(
                conversation_id=str(conversation_id),
                company=company,
                route=route,
                user_message=message,
                answer=answer,
                action_id=action_id,
                detail=detail,
            )
        )


def get_history(conversation_id: UUID) -> list[dict[str, object]]:
    with session_scope() as session:
        turns = session.scalars(
            select(ConversationTurn)
            .where(ConversationTurn.conversation_id == str(conversation_id))
            .order_by(ConversationTurn.id.desc())
            .limit(100)
        ).all()
        return [
            {
                "id": turn.id,
                "company": turn.company,
                "route": turn.route,
                "message": turn.user_message,
                "answer": turn.answer,
                "action_id": turn.action_id,
                "created_at": turn.created_at.isoformat(),
            }
            for turn in turns
        ]
