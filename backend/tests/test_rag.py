from app.ai.embeddings import LocalHashEmbedder
from app.rag.chunking import chunk_markdown
from app.rag.index import company_slug
from app.rag.models import DocumentChunk, RetrievedChunk
from app.rag.retriever import HybridRetriever, reciprocal_rank_fusion, rerank


def test_chunk_markdown_keeps_all_content() -> None:
    text = "# Heading\n\n" + "First paragraph. " * 20 + "\n\n" + "Second paragraph. " * 20
    chunks = chunk_markdown(text, max_chars=220, overlap_chars=30)

    assert len(chunks) >= 2
    assert "# Heading" in chunks[0]
    assert "Second paragraph." in chunks[-1]


def test_reciprocal_rank_fusion_rewards_results_in_both_lists() -> None:
    scores = reciprocal_rank_fusion([0, 1, 2], [2, 0, 3])

    assert scores[0] > scores[1]
    assert scores[2] > scores[3]


def test_reranker_rewards_title_and_term_coverage() -> None:
    candidates = [
        RetrievedChunk(
            chunk_id="1",
            company="ZX Bank",
            title="Apply for a Cheque Book",
            source_path="ZX Bank/md/Apply for a Cheque Book.md",
            text="Customers can request a cheque book through NetBanking.",
            fusion_score=0.03,
        ),
        RetrievedChunk(
            chunk_id="2",
            company="ZX Bank",
            title="Awards",
            source_path="ZX Bank/md/Awards.md",
            text="The bank received an award.",
            fusion_score=0.03,
        ),
    ]

    ranked = rerank("How do I apply for a cheque book?", candidates)

    assert ranked[0].chunk_id == "1"


def test_company_slug_cannot_escape_index_directory() -> None:
    assert company_slug("../../ZX Bank") == "zx-bank"


async def test_retriever_filters_company_before_search(monkeypatch) -> None:
    chunks = [
        DocumentChunk(
            chunk_id="zx",
            company="ZX Bank",
            title="Cheque Book",
            source_path="ZX Bank/md/cheque.md",
            text="Request a cheque book online.",
            embedding=[1.0, 0.0, 0.0, 0.0],
        ),
        DocumentChunk(
            chunk_id="car",
            company="Aventro Motors",
            title="Tyre Guide",
            source_path="Aventro Motors/md/tyre.md",
            text="Change a tyre safely.",
            embedding=[0.0, 1.0, 0.0, 0.0],
        ),
    ]
    monkeypatch.setattr("app.rag.retriever.load_index", lambda _company: chunks)

    results = await HybridRetriever(LocalHashEmbedder(4)).retrieve(
        "How do I change a tyre?", "ZX Bank"
    )

    assert results
    assert {result.company for result in results} == {"ZX Bank"}
