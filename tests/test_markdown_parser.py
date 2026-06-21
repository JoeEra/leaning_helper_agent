from pathlib import Path

from devmentor.repo.markdown_parser import MarkdownParser


def test_markdown_parser_preserves_heading_path(tmp_path: Path) -> None:
    markdown_path = tmp_path / "docs" / "chapter4" / "react.md"
    markdown_path.parent.mkdir(parents=True)
    markdown_path.write_text(
        "\n".join(
            [
                "# Part 2",
                "Part introduction.",
                "## Chapter 4",
                "Chapter introduction.",
                "### ReAct",
                "Reasoning and acting content.",
            ]
        ),
        encoding="utf-8",
    )

    document = MarkdownParser().parse_file(
        markdown_path,
        repo_id="hello-agents",
        repo_root=tmp_path,
    )

    assert document.source_path == "docs/chapter4/react.md"
    assert document.source_type == "docs"
    assert [section.heading_path for section in document.sections] == [
        "Part 2",
        "Part 2 > Chapter 4",
        "Part 2 > Chapter 4 > ReAct",
    ]
    assert document.sections[-1].metadata["repo_id"] == "hello-agents"
    assert document.sections[-1].metadata["source_path"] == "docs/chapter4/react.md"


def test_markdown_parser_reads_hello_agents_files() -> None:
    repo_root = Path("hello-agents")
    readme_path = repo_root / "README.md"
    chapter_paths = sorted((repo_root / "docs").glob("chapter*/*.md"))
    interview_path = repo_root / "Extra-Chapter" / "Extra01-面试问题总结.md"

    parser = MarkdownParser()

    readme = parser.parse_file(readme_path, repo_id="hello-agents", repo_root=repo_root)
    chapter = parser.parse_file(chapter_paths[0], repo_id="hello-agents", repo_root=repo_root)
    interview = parser.parse_file(interview_path, repo_id="hello-agents", repo_root=repo_root)

    assert readme.source_type == "readme"
    assert readme.sections
    assert "README.md" == readme.source_path
    assert chapter.source_type == "docs"
    assert chapter.sections
    assert chapter.source_path.startswith("docs/chapter")
    assert interview.source_type == "extra_chapter"
    assert any("面试" in section.heading_path for section in interview.sections)
