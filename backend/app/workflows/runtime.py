from contextlib import AbstractAsyncContextManager
from typing import Any

from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from langgraph.store.postgres.aio import AsyncPostgresStore

from app.core.config import get_settings
from app.workflows.reminders import build_reminder_graph, set_reminder_graph

_checkpointer_context: AbstractAsyncContextManager[Any] | None = None
_store_context: AbstractAsyncContextManager[Any] | None = None
_store: AsyncPostgresStore | None = None


def postgres_uri() -> str:
    return get_settings().database_url.replace("postgresql+psycopg://", "postgresql://", 1)


async def initialize_workflow_runtime() -> None:
    global _checkpointer_context, _store_context, _store
    uri = postgres_uri()
    _checkpointer_context = AsyncPostgresSaver.from_conn_string(uri)
    checkpointer = await _checkpointer_context.__aenter__()
    await checkpointer.setup()

    _store_context = AsyncPostgresStore.from_conn_string(uri)
    _store = await _store_context.__aenter__()
    await _store.setup()
    set_reminder_graph(build_reminder_graph(checkpointer))


async def close_workflow_runtime() -> None:
    global _checkpointer_context, _store_context, _store
    if _store_context is not None:
        await _store_context.__aexit__(None, None, None)
    if _checkpointer_context is not None:
        await _checkpointer_context.__aexit__(None, None, None)
    _store = None
    _store_context = None
    _checkpointer_context = None


def get_memory_store() -> AsyncPostgresStore:
    if _store is None:
        raise RuntimeError("Workflow memory store is not initialized")
    return _store
