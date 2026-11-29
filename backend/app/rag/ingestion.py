import argparse
import asyncio
import hashlib
from pathlib import Path

from app.ai.embeddings import get_embedder
from app.core.config import get_settings
from app.rag.catalog import COMPANIES, get_company
from app.rag.chunking import chunk_markdown
from app.rag.index import save_index
from app.rag.models import DocumentChunk


def load_markdown_chunks(company: str, dataset_root: Path) -> list[DocumentChunk]:
    spec = get_company(company)
    source_directory = dataset_root / spec.dataset_directory / "md"
    if not source_directory.exists():
        raise FileNotFoundError(f"Markdown dataset not found: {source_directory}")

    chunks: list[DocumentChunk] = []
    for path in sorted(source_directory.glob("*.md")):
        text = path.read_text(encoding="utf-8").strip()
        title = path.stem.strip()
        for position, chunk_text in enumerate(chunk_markdown(text)):
            identity = f"{company}:{path.name}:{position}"
            chunks.append(
                DocumentChunk(
                    chunk_id=hashlib.sha256(identity.encode()).hexdigest()[:16],
                    company=company,
                    title=title,
                    source_path=str(path.relative_to(dataset_root)),
                    text=chunk_text,
                )
            )
    return chunks


async def ingest(company: str) -> tuple[Path, int]:
    settings = get_settings()
    chunks = load_markdown_chunks(company, settings.dataset_root)
    client = get_embedder()

    batch_size = 50
    for start in range(0, len(chunks), batch_size):
        batch = chunks[start : start + batch_size]
        embeddings = await client.embed_documents([chunk.text for chunk in batch])
        if len(embeddings) != len(batch):
            raise RuntimeError("Gemini returned an unexpected number of embeddings")
        for chunk, embedding in zip(batch, embeddings, strict=True):
            chunk.embedding = embedding

    path = save_index(company, chunks)
    return path, len(chunks)


def main() -> None:
    parser = argparse.ArgumentParser(description="Build a company knowledge index")
    selection = parser.add_mutually_exclusive_group(required=True)
    selection.add_argument("--company")
    selection.add_argument("--all", action="store_true")
    args = parser.parse_args()
    companies = [spec.name for spec in COMPANIES] if args.all else [args.company]
    for company in companies:
        path, count = asyncio.run(ingest(company))
        print(f"Indexed {count} chunks for {company} at {path}")


if __name__ == "__main__":
    main()
