import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.workflows.supervisor import classify_intent

client = TestClient(app)


@pytest.fixture(autouse=True)
def empty_memory(monkeypatch: pytest.MonkeyPatch) -> None:
    async def no_preferences(_: object) -> list[str]:
        return []

    monkeypatch.setattr("app.api.routes.preference_values", no_preferences)
    monkeypatch.setattr("app.api.routes.record_turn", lambda *args, **kwargs: None)


def test_health() -> None:
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_chat_routes_policy_request() -> None:
    response = client.post(
        "/api/v1/chat",
        json={"message": "What is ZX Bank's leave policy?", "company": "ZX Bank"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["route"] == "knowledge"
    assert body["metadata"]["phase"] == 5
    assert len(body["trace"]) == 2


def test_chat_routes_bank_product_request() -> None:
    response = client.post(
        "/api/v1/chat",
        json={"message": "How do I apply for a cheque book?", "company": "ZX Bank"},
    )
    assert response.status_code == 200
    assert response.json()["route"] == "knowledge"


def test_multi_intent_send_customer_request_routes_to_data() -> None:
    result = classify_intent(
        {"message": "Send follow-up reminders to customers with pending invoices"}
    )
    assert result["route"] == "data"


def test_unknown_workspace_question_falls_back_to_knowledge() -> None:
    result = classify_intent(
        {
            "message": "How would I connect the smartwatch with my car?",
            "company": "Aventro Motors",
        }
    )
    assert result["route"] == "knowledge"


def test_capability_question_remains_general() -> None:
    result = classify_intent({"message": "What can you do?", "company": "Aventro Motors"})
    assert result["route"] == "general"


def test_chat_rejects_empty_message() -> None:
    response = client.post("/api/v1/chat", json={"message": ""})
    assert response.status_code == 422


def test_knowledge_company_catalog() -> None:
    response = client.get("/api/v1/knowledge/companies")

    assert response.status_code == 200
    assert [company["name"] for company in response.json()["companies"]] == [
        "ZX Bank",
        "Aventro Motors",
        "Cendara University",
        "CloudWay",
        "Velvera Technologies",
    ]


def test_pdf_report_download() -> None:
    response = client.post(
        "/api/v1/reports/pdf",
        json={
            "title": "Security Comparison",
            "content": "The internal policy was compared with external guidance.",
            "sources": [{"label": "S1", "title": "Internal policy"}],
        },
    )
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("application/pdf")
    assert response.content.startswith(b"%PDF-")
