from langsmith import traceable

from app.ai.embeddings import get_embedder
from app.ai.gemini import ModelConfigurationError, ModelProviderError
from app.ai.provider import get_generation_client
from app.data.service import DataAnalysis, DataAnalystService
from app.rag.index import IndexNotFoundError
from app.rag.models import KnowledgeResult
from app.rag.service import KnowledgeService
from app.research.models import ResearchResult
from app.research.service import ResearchService
from app.schemas.chat import AgentRoute
from app.schemas.operations import ApprovalRequest, ReminderDraft
from app.tools.web_search import (
    TavilyConfigurationError,
    TavilySearchError,
    get_tavily_search_tool,
)
from app.workflows.reminders import prepare_action, prepare_reminders

SCAFFOLD_MESSAGES: dict[AgentRoute, str] = {
    AgentRoute.KNOWLEDGE: (
        "Knowledge workflow selected. Document retrieval and grounded generation arrive in Phase 2."
    ),
    AgentRoute.DATA: "Data workflow selected. Read-only SQL tooling arrives in Phase 3.",
    AgentRoute.RESEARCH: "Research workflow selected. Web research arrives in Phase 4.",
    AgentRoute.COMMUNICATION: (
        "Communication workflow selected. Drafting and approval gates arrive in Phase 3."
    ),
    AgentRoute.GENERAL: (
        "I can answer questions about company documents, analyze business data, "
        "research current guidance, and prepare actions for your approval."
    ),
}


def scaffold_answer(route: AgentRoute) -> str:
    return SCAFFOLD_MESSAGES[route]


@traceable(name="agent.knowledge", run_type="chain")
async def run_knowledge_agent(message: str, company: str | None) -> KnowledgeResult:
    selected_company = company or "ZX Bank"
    try:
        service = KnowledgeService(get_generation_client(), get_embedder())
        return await service.answer(message, selected_company)
    except (IndexNotFoundError, ModelConfigurationError, ModelProviderError) as error:
        return KnowledgeResult(answer=str(error), sufficient_evidence=False)


@traceable(name="agent.data", run_type="chain")
async def run_data_agent(message: str, preferences: list[str]) -> ApprovalRequest | DataAnalysis:
    lowered = message.lower()
    wants_reminders = any(term in lowered for term in ("reminder", "follow-up", "follow up"))
    if wants_reminders:
        return await prepare_reminders(message, preferences)
    return await DataAnalystService(get_generation_client()).analyze(message)


@traceable(name="agent.research", run_type="chain")
async def run_research_agent(message: str, company: str | None) -> ResearchResult:
    selected_company = company or "ZX Bank"
    try:
        service = ResearchService(get_generation_client(), get_embedder(), get_tavily_search_tool())
        return await service.compare(message, selected_company)
    except (
        IndexNotFoundError,
        ModelConfigurationError,
        ModelProviderError,
        TavilyConfigurationError,
        TavilySearchError,
    ) as error:
        return ResearchResult(answer=str(error), sufficient_evidence=False)


@traceable(name="agent.communication", run_type="chain")
async def run_communication_agent(message: str) -> ApprovalRequest:
    lowered = message.lower()
    channel = "whatsapp" if "whatsapp" in lowered else "slack" if "slack" in lowered else "email"
    recipient = (
        "#finance"
        if channel == "slack"
        else "+966500000000"
        if channel == "whatsapp"
        else "finance-manager@example.com"
    )
    draft = ReminderDraft(
        customer_name="Finance Manager",
        recipient=recipient,
        channel=channel,
        subject="Business follow-up",
        body=(
            "Hello,\n\n"
            f"This draft was prepared in response to: {message}\n\n"
            "Please review the details before it is sent.\n\n"
            "Regards,\nOperations Team"
        ),
    )
    return await prepare_action(
        message,
        drafts=[draft],
        action_type=f"send_{channel}_message",
    )
