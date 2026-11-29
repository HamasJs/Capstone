import pytest
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt

from app.tools.database import UnsafeQueryError, validate_read_only_sql
from app.workflows.reminders import ReminderState


def test_read_only_query_validator_accepts_select() -> None:
    assert validate_read_only_sql(" SELECT id FROM invoices; ") == "SELECT id FROM invoices"


@pytest.mark.parametrize(
    "query",
    [
        "DELETE FROM invoices",
        "UPDATE invoices SET status = 'paid'",
        "SELECT * FROM invoices; DROP TABLE invoices",
        "SELECT * FROM pg_catalog.pg_tables",
        "SELECT * FROM secret_accounts",
    ],
)
def test_read_only_query_validator_rejects_mutations(query: str) -> None:
    with pytest.raises(UnsafeQueryError):
        validate_read_only_sql(query)


@pytest.mark.asyncio
async def test_approval_interrupt_resumes_with_same_action_id() -> None:
    def approval_node(state: ReminderState) -> ReminderState:
        response = interrupt({"action_id": state["action_id"]})
        return {"decision": response["decision"]}

    graph_builder = StateGraph(ReminderState)
    graph_builder.add_node("approval", approval_node)
    graph_builder.add_edge(START, "approval")
    graph_builder.add_edge("approval", END)
    graph = graph_builder.compile(checkpointer=InMemorySaver())
    config = {"configurable": {"thread_id": "action-123"}}

    paused = await graph.ainvoke({"action_id": "action-123"}, config=config)
    assert paused["__interrupt__"][0].value["action_id"] == "action-123"

    resumed = await graph.ainvoke(Command(resume={"decision": "approve"}), config=config)
    assert resumed["action_id"] == "action-123"
    assert resumed["decision"] == "approve"
