import json
from pathlib import Path

from sqlmodel import Session, create_engine, select

from devmentor.db.database import init_db
from devmentor.db.schema import DocumentChunk
from devmentor.rag.chunker import Chunker
from devmentor.repo.markdown_parser import MarkdownParser, MarkdownSection


def test_chunker_merges_short_sections_and_splits_long_content() -> None:
    sections = [
        MarkdownSection(
            repo_id="repo",
            source_type="docs",
            source_path="docs/example.md",
            title="Tiny",
            content="short",
            heading_path="Part > Tiny",
            metadata={"heading_path": "Part > Tiny"},
        ),
        MarkdownSection(
            repo_id="repo",
            source_type="docs",
            source_path="docs/example.md",
            title="Long",
            content=("Long paragraph. " * 90).strip(),
            heading_path="Part > Long",
            metadata={"heading_path": "Part > Long"},
        ),
    ]

    chunks = Chunker(min_chars=100, max_chars=300).chunk_sections(sections)

    assert len(chunks) > 1
    assert all(len(chunk.content) <= 300 for chunk in chunks)
    assert chunks[0].repo_id == "repo"
    assert chunks[0].source_path == "docs/example.md"
    assert chunks[0].source_type == "docs"
    assert chunks[0].metadata["heading_path"] == "Part > Long"


def test_chunker_writes_chunks_to_sqlite(tmp_path: Path) -> None:
    markdown_path = tmp_path / "README.md"
    markdown_path.write_text(
        "# Hello\n\n" + ("This is useful README content. " * 8),
        encoding="utf-8",
    )
    engine = create_engine(f"sqlite:///{tmp_path / 'chunks.db'}")
    init_db(engine)
    document = MarkdownParser().parse_file(markdown_path, repo_id="repo", repo_root=tmp_path)
    chunks = Chunker(engine=engine).chunk_and_save(document)

    with Session(engine) as session:
        records = session.exec(select(DocumentChunk)).all()

    assert len(records) == len(chunks)
    assert records[0].repo_id == "repo"
    assert records[0].source_type == "readme"
    assert records[0].source_path == "README.md"
    assert records[0].title == "Hello"
    metadata = json.loads(records[0].metadata_json)
    assert metadata["repo_id"] == "repo"
    assert metadata["source_path"] == "README.md"
    assert metadata["source_type"] == "readme"
