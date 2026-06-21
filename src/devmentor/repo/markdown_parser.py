"""Markdown parser that preserves heading hierarchy and source metadata."""

import re
from dataclasses import dataclass, field
from pathlib import Path

HEADING_PATTERN = re.compile(r"^(#{1,6})\s+(.+?)\s*#*\s*$")


@dataclass(frozen=True)
class MarkdownSection:
    """A Markdown section with source metadata and heading context."""

    repo_id: str
    source_type: str
    source_path: str
    title: str
    content: str
    heading_path: str
    metadata: dict[str, object] = field(default_factory=dict)


@dataclass(frozen=True)
class MarkdownDocument:
    """Parsed Markdown document."""

    repo_id: str
    source_type: str
    source_path: str
    sections: list[MarkdownSection]
    metadata: dict[str, object] = field(default_factory=dict)


class MarkdownParser:
    """Read Markdown files and split them into heading-aware sections."""

    def parse_file(
        self,
        path: str | Path,
        repo_id: str,
        repo_root: str | Path | None = None,
        source_type: str | None = None,
    ) -> MarkdownDocument:
        """Parse a Markdown file into sections."""
        markdown_path = Path(path).expanduser().resolve()
        if not markdown_path.exists() or not markdown_path.is_file():
            raise FileNotFoundError(f"Markdown file does not exist: {markdown_path}")

        root = Path(repo_root).expanduser().resolve() if repo_root is not None else None
        source_path = self._source_path(markdown_path, root)
        resolved_source_type = source_type or self.infer_source_type(source_path)
        text = markdown_path.read_text(encoding="utf-8")
        sections = self.parse_text(
            text=text,
            repo_id=repo_id,
            source_path=source_path,
            source_type=resolved_source_type,
        )
        return MarkdownDocument(
            repo_id=repo_id,
            source_type=resolved_source_type,
            source_path=source_path,
            sections=sections,
            metadata={
                "repo_id": repo_id,
                "source_path": source_path,
                "source_type": resolved_source_type,
            },
        )

    def parse_text(
        self,
        text: str,
        repo_id: str,
        source_path: str,
        source_type: str | None = None,
    ) -> list[MarkdownSection]:
        """Parse Markdown text into heading-aware sections."""
        resolved_source_type = source_type or self.infer_source_type(source_path)
        sections: list[MarkdownSection] = []
        heading_stack: list[str] = []
        current_title = Path(source_path).stem
        current_heading_path = ""
        current_lines: list[str] = []
        current_start_line = 1

        def flush(end_line: int) -> None:
            nonlocal current_lines
            content = "\n".join(current_lines).strip()
            if not content and current_heading_path:
                content = current_title
            if not content:
                current_lines = []
                return

            sections.append(
                MarkdownSection(
                    repo_id=repo_id,
                    source_type=resolved_source_type,
                    source_path=source_path,
                    title=current_title,
                    content=content,
                    heading_path=current_heading_path,
                    metadata={
                        "repo_id": repo_id,
                        "source_path": source_path,
                        "source_type": resolved_source_type,
                        "heading_path": current_heading_path,
                        "start_line": current_start_line,
                        "end_line": end_line,
                    },
                )
            )
            current_lines = []

        for line_number, line in enumerate(text.splitlines(), start=1):
            match = HEADING_PATTERN.match(line)
            if match:
                flush(line_number - 1)
                level = len(match.group(1))
                title = match.group(2).strip()
                heading_stack = heading_stack[: level - 1]
                heading_stack.append(title)
                current_title = title
                current_heading_path = " > ".join(heading_stack)
                current_start_line = line_number
                current_lines = [line]
                continue

            current_lines.append(line)

        flush(len(text.splitlines()))
        return sections

    def infer_source_type(self, source_path: str) -> str:
        """Infer coarse source type from repository-relative path."""
        normalized = source_path.replace("\\", "/").lower()
        file_name = Path(normalized).name
        path_parts = normalized.split("/")

        if file_name.startswith("readme"):
            return "readme"
        if "extra-chapter" in path_parts:
            return "extra_chapter"
        if path_parts and path_parts[0] == "docs":
            return "docs"
        if path_parts and path_parts[0] == "code":
            return "code"
        return "markdown"

    def _source_path(self, markdown_path: Path, repo_root: Path | None) -> str:
        if repo_root is None:
            return markdown_path.name
        return markdown_path.relative_to(repo_root).as_posix()
