from pathlib import Path

from devmentor.rag.chunker import Chunk
from devmentor.rag.embeddings import HashEmbedding
from devmentor.rag.indexer import RAGIndexer
from devmentor.rag.retriever import Retriever
from devmentor.rag.vector_store import ChromaVectorStore


def make_chunk(
    chunk_id: str,
    content: str,
    source_type: str = "docs",
    source_path: str = "docs/chapter4/react.md",
    title: str = "ReAct Agent",
) -> Chunk:
    return Chunk(
        id=chunk_id,
        repo_id="hello-agents",
        source_type=source_type,
        source_path=source_path,
        title=title,
        content=content,
        metadata={
            "repo_id": "hello-agents",
            "source_type": source_type,
            "source_path": source_path,
            "heading_path": f"Part 2 > Chapter 4 > {title}",
        },
    )


def test_indexer_writes_chunks_to_chroma_collections(tmp_path: Path) -> None:
    vector_store = ChromaVectorStore(persist_directory=tmp_path / "chroma")
    indexer = RAGIndexer(
        vector_store=vector_store,
        embedding_provider=HashEmbedding(),
    )
    chunks = [
        make_chunk("course-1", "ReAct Agent combines reasoning and acting."),
        make_chunk(
            "code-1",
            "def react_agent(): return 'tool use'",
            source_type="code",
            source_path="code/chapter4/react_agent.py",
            title="react_agent.py",
        ),
        make_chunk(
            "interview-1",
            "面试问题：如何解释 Memory RAG？参考答案：结合记忆检索与生成。",
            source_type="extra_chapter",
            source_path="Extra-Chapter/Extra01-面试问题总结.md",
            title="Memory RAG 面试题",
        ),
    ]

    indexed_count = indexer.index_chunks(chunks)

    assert indexed_count == 3
    assert vector_store.count("course_docs") == 1
    assert vector_store.count("code_docs") == 1
    assert vector_store.count("interview_qa") == 1
    assert vector_store.count("user_memory") == 0
    assert vector_store.count("debug_cases") == 0


def test_retriever_searches_course_chunks(tmp_path: Path) -> None:
    vector_store = ChromaVectorStore(persist_directory=tmp_path / "chroma")
    embedding = HashEmbedding()
    indexer = RAGIndexer(vector_store=vector_store, embedding_provider=embedding)
    retriever = Retriever(vector_store=vector_store, embedding_provider=embedding)
    indexer.index_chunks(
        [
            make_chunk("react", "ReAct Agent uses reasoning traces and actions to call tools."),
            make_chunk(
                "memory",
                "Memory RAG retrieves prior user facts and long term project context.",
                title="Memory RAG",
                source_path="docs/chapter8/memory.md",
            ),
        ]
    )

    react_results = retriever.search(
        query="ReAct Agent",
        repo_id="hello-agents",
        collection="course_docs",
        top_k=1,
    )
    memory_results = retriever.search(
        query="Memory RAG",
        repo_id="hello-agents",
        collection="course_docs",
        top_k=1,
    )

    assert react_results
    assert react_results[0].metadata["source_path"] == "docs/chapter4/react.md"
    assert memory_results
    assert memory_results[0].metadata["source_path"] == "docs/chapter8/memory.md"


def test_retriever_supports_metadata_filter(tmp_path: Path) -> None:
    vector_store = ChromaVectorStore(persist_directory=tmp_path / "chroma")
    embedding = HashEmbedding()
    indexer = RAGIndexer(vector_store=vector_store, embedding_provider=embedding)
    retriever = Retriever(vector_store=vector_store, embedding_provider=embedding)
    indexer.index_chunks(
        [
            make_chunk("docs", "Memory RAG course explanation.", source_type="docs"),
            make_chunk(
                "readme",
                "Memory RAG quick project overview.",
                source_type="readme",
                source_path="README.md",
                title="README",
            ),
        ]
    )

    results = retriever.search(
        query="Memory RAG",
        repo_id="hello-agents",
        collection="course_docs",
        top_k=5,
        metadata_filter={"source_type": "readme"},
    )

    assert len(results) == 1
    assert results[0].metadata["source_type"] == "readme"
    assert results[0].metadata["source_path"] == "README.md"
