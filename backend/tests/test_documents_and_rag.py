import uuid

import chromadb
import pytest

from app.api.deps import get_llm_client, get_vector_store
from app.main import app
from app.rag.chunker import chunk_text
from app.rag.loader import UnsupportedDocumentTypeError, extract_text_from_bytes
from app.rag.vector_store import ChromaVectorStore
from tests.test_research_agent import FakeLLMClient


class FakeEmbeddingClient:
    """Deterministic 4D embedding double for offline ChromaDB testing."""

    async def embed_texts(self, texts: list[str]) -> list[list[float]]:
        vectors: list[list[float]] = []
        for text in texts:
            lower = text.lower()
            vectors.append(
                [
                    1.0 if "nexus" in lower or "langgraph" in lower else 0.1,
                    1.0 if "chroma" in lower or "vector" in lower else 0.1,
                    1.0 if "postgres" in lower or "sql" in lower else 0.1,
                    float(len(text) % 10) / 10.0 + 0.1,
                ]
            )
        return vectors


def test_chunk_text_creates_overlapping_chunks():
    text = ("Alpha sentence one. " * 30) + "\n\n" + ("Beta sentence two. " * 30)
    chunks = chunk_text(text, chunk_size=300, chunk_overlap=60)
    assert len(chunks) >= 3
    assert [c.index for c in chunks] == list(range(len(chunks)))
    assert all(len(c.text) <= 320 for c in chunks)


def test_extract_text_rejects_unsupported_extension():
    with pytest.raises(UnsupportedDocumentTypeError):
        extract_text_from_bytes("archive.zip", b"binary")


async def test_document_upload_list_delete_and_rag_research(client):
    unique_collection = f"test_col_{uuid.uuid4().hex}"
    store = ChromaVectorStore(
        persist_dir=":memory:",
        collection_name=unique_collection,
        embedder=FakeEmbeddingClient(),
        client=chromadb.EphemeralClient(),
    )
    fake_llm = FakeLLMClient(approve_on_review_call=1)

    app.dependency_overrides[get_vector_store] = lambda: store
    app.dependency_overrides[get_llm_client] = lambda: fake_llm

    # 1. Upload a markdown document
    content = (
        b"# NEXUS Architecture Notes\n\n"
        b"NEXUS AI uses ChromaDB for vector search and LangGraph for stateful agent loops."
    )
    upload_resp = await client.post(
        "/api/v1/documents",
        files={"file": ("architecture.md", content, "text/markdown")},
    )
    assert upload_resp.status_code == 201
    doc = upload_resp.json()
    doc_id = doc["id"]
    assert doc["filename"] == "architecture.md"
    assert doc["status"] == "ready"
    assert doc["chunk_count"] >= 1

    # 2. List documents
    list_resp = await client.get("/api/v1/documents")
    assert list_resp.status_code == 200
    assert any(item["id"] == doc_id for item in list_resp.json())

    # 3. Run research and verify the researcher node retrieved the uploaded document
    research_resp = await client.post(
        "/api/v1/research",
        json={"query": "How does NEXUS AI use ChromaDB and LangGraph?", "max_iterations": 1},
    )
    assert research_resp.status_code == 201
    research_data = research_resp.json()
    researcher_steps = [
        step for step in research_data["steps"] if step["agent_node"] == "researcher"
    ]
    assert len(researcher_steps) == 1
    sources = researcher_steps[0]["metadata"]["sources"]
    assert len(sources) >= 1
    assert sources[0]["filename"] == "architecture.md"
    assert sources[0]["document_id"] == doc_id

    # 4. Delete the document and verify both ChromaDB and PostgreSQL are cleaned up
    del_resp = await client.delete(f"/api/v1/documents/{doc_id}")
    assert del_resp.status_code == 204

    after_list = await client.get("/api/v1/documents")
    assert all(item["id"] != doc_id for item in after_list.json())
    assert store._collection.count() == 0
