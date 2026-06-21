from pathlib import Path

from sqlmodel import Session, create_engine, select

from devmentor.db.database import init_db
from devmentor.db.schema import RepoMetadata
from devmentor.repo.loader import RepoLoader


def test_repo_loader_scans_local_learning_repo(tmp_path: Path) -> None:
    repo_path = tmp_path / "hello-agents"
    repo_path.mkdir()
    (repo_path / "README.md").write_text("# Hello Agents\n", encoding="utf-8")
    (repo_path / "README_EN.md").write_text("# Hello Agents EN\n", encoding="utf-8")

    docs_path = repo_path / "docs"
    docs_path.mkdir()
    (docs_path / "intro.md").write_text("# Intro\n", encoding="utf-8")

    extra_path = repo_path / "Extra-Chapter"
    extra_path.mkdir()
    interview_file = "Extra01-\u9762\u8bd5\u95ee\u9898\u603b\u7ed3.md"
    answer_file = "Extra01-\u53c2\u8003\u7b54\u6848.md"
    (extra_path / interview_file).write_text("# Interview\n", encoding="utf-8")
    (extra_path / answer_file).write_text("# Answers\n", encoding="utf-8")
    (extra_path / "FAQ.md").write_text("# FAQ\n", encoding="utf-8")

    source_path = repo_path / "src"
    source_path.mkdir()
    (source_path / "demo.py").write_text("print('hello')\n", encoding="utf-8")
    (repo_path / "notebook.ipynb").write_text(
        '{"cells": [], "metadata": {}, "nbformat": 4, "nbformat_minor": 5}\n',
        encoding="utf-8",
    )

    engine = create_engine(f"sqlite:///{tmp_path / 'devmentor.db'}")
    init_db(engine)
    loader = RepoLoader(repo_root=tmp_path / "repos", engine=engine)

    result = loader.load(repo_path)

    assert result.repo_id == "hello-agents"
    assert result.local_path == str(repo_path.resolve())
    assert "README.md" in result.markdown_files
    assert "README_EN.md" in result.markdown_files
    assert "docs/intro.md" in result.markdown_files
    assert "src/demo.py" in result.code_files
    assert "notebook.ipynb" in result.code_files
    assert result.interview_files == [f"Extra-Chapter/{interview_file}"]
    assert result.answer_files == [f"Extra-Chapter/{answer_file}"]
    assert result.faq_files == ["Extra-Chapter/FAQ.md"]

    with Session(engine) as session:
        record = session.exec(
            select(RepoMetadata).where(RepoMetadata.repo_id == "hello-agents")
        ).one()

    assert record.source == str(repo_path)
    assert record.local_path == str(repo_path.resolve())
    assert record.markdown_count == 6
    assert record.code_count == 2
    assert record.interview_count == 1
    assert record.answer_count == 1
    assert record.faq_count == 1


def test_repo_loader_reuses_existing_github_clone(tmp_path: Path) -> None:
    repo_root = tmp_path / "repos"
    existing_repo = repo_root / "datawhalechina__hello-agents"
    existing_repo.mkdir(parents=True)
    (existing_repo / "README.md").write_text("# Existing clone\n", encoding="utf-8")

    engine = create_engine(f"sqlite:///{tmp_path / 'devmentor.db'}")
    init_db(engine)
    loader = RepoLoader(repo_root=repo_root, engine=engine)

    result = loader.load("https://github.com/datawhalechina/hello-agents")

    assert result.repo_id == "datawhalechina__hello-agents"
    assert result.local_path == str(existing_repo.resolve())
    assert result.markdown_files == ["README.md"]
