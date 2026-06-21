import json
from pathlib import Path

from sqlmodel import create_engine

from devmentor.db.repositories import InterviewQuestionRepository
from devmentor.interview.question_parser import InterviewParser
from devmentor.rag.embeddings import HashEmbedding
from devmentor.rag.retriever import Retriever
from devmentor.rag.vector_store import ChromaVectorStore


def test_interview_parser_parses_and_matches_hello_agents(tmp_path: Path) -> None:
    repo_root = Path("hello-agents")
    engine = create_engine(f"sqlite:///{tmp_path / 'interview.db'}")
    vector_store = ChromaVectorStore(persist_directory=tmp_path / "chroma")
    embedding = HashEmbedding()
    parser = InterviewParser(
        engine=engine,
        vector_store=vector_store,
        embedding_provider=embedding,
    )

    questions = parser.parse_extra_chapter(
        repo_root / "Extra-Chapter",
        repo_id="hello-agents",
        repo_root=repo_root,
    )

    assert len(questions) >= 50
    assert sum(1 for question in questions if question.reference_answer) > 10
    assert all(question.category for question in questions)
    assert all(question.tags for question in questions)
    assert any(question.category == "LLM" for question in questions)
    assert any(question.category == "RAG" for question in questions)
    assert any(question.category == "Agent" for question in questions)
    assert any(not question.reference_answer for question in questions)

    parser.save_questions(questions)
    records = InterviewQuestionRepository(engine=engine).list_by_repo_id("hello-agents")

    assert len(records) == len(questions)
    assert json.loads(records[0].tags_json)


def test_interview_questions_are_indexed_and_searchable(tmp_path: Path) -> None:
    repo_root = Path("hello-agents")
    engine = create_engine(f"sqlite:///{tmp_path / 'interview.db'}")
    vector_store = ChromaVectorStore(persist_directory=tmp_path / "chroma")
    embedding = HashEmbedding()
    parser = InterviewParser(
        engine=engine,
        vector_store=vector_store,
        embedding_provider=embedding,
    )

    questions = parser.parse_save_and_index(
        repo_root / "Extra-Chapter",
        repo_id="hello-agents",
        repo_root=repo_root,
    )
    retriever = Retriever(vector_store=vector_store, embedding_provider=embedding)

    results = retriever.search(
        query="ReAct Agent",
        repo_id="hello-agents",
        collection="interview_qa",
        top_k=5,
        metadata_filter={"category": "Agent"},
    )

    assert len(questions) >= 50
    assert vector_store.count("interview_qa") == len(questions)
    assert results
    assert results[0].metadata["category"] == "Agent"
    assert "Agent" in results[0].content or "ReAct" in results[0].content
