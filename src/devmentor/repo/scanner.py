"""Repository file scanner."""

from dataclasses import dataclass
from pathlib import Path

MARKDOWN_SUFFIXES = {".md", ".mdx"}
CODE_SUFFIXES = {".py", ".ipynb"}
INTERVIEW_MARKERS = {
    "interview",
    "\u9762\u8bd5",
    "\u9762\u7ecf",
}
ANSWER_MARKERS = {
    "answer",
    "solution",
    "\u53c2\u8003\u7b54\u6848",
    "\u7b54\u6848",
    "\u89e3\u6790",
}
FAQ_MARKERS = {
    "faq",
    "\u5e38\u89c1\u95ee\u9898",
    "q&a",
    "qa",
}
SKIP_DIRS = {
    ".chroma",
    ".git",
    ".mypy_cache",
    ".pytest_cache",
    ".ruff_cache",
    ".venv",
    "__pycache__",
    "lha",
    "node_modules",
}


@dataclass(frozen=True)
class RepoScanResult:
    """Files discovered in a loaded learning repository."""

    repo_id: str
    local_path: str
    markdown_files: list[str]
    code_files: list[str]
    interview_files: list[str]
    answer_files: list[str]
    faq_files: list[str]


class RepoScanner:
    """Scan a repository for Phase 1 learning material files."""

    def scan(self, repo_id: str, local_path: str | Path) -> RepoScanResult:
        """Scan Markdown, Python, and Notebook files under a repository."""
        root = Path(local_path).expanduser().resolve()
        if not root.exists() or not root.is_dir():
            raise FileNotFoundError(f"Repository path does not exist: {root}")

        markdown_files: list[str] = []
        code_files: list[str] = []
        interview_files: list[str] = []
        answer_files: list[str] = []
        faq_files: list[str] = []

        for file_path in sorted(self._iter_supported_files(root)):
            relative_path = file_path.relative_to(root).as_posix()
            suffix = file_path.suffix.lower()

            if suffix in MARKDOWN_SUFFIXES:
                markdown_files.append(relative_path)
                if self._is_interview_file(relative_path):
                    interview_files.append(relative_path)
                if self._is_answer_file(relative_path):
                    answer_files.append(relative_path)
                if self._is_faq_file(relative_path):
                    faq_files.append(relative_path)
            elif suffix in CODE_SUFFIXES:
                code_files.append(relative_path)

        return RepoScanResult(
            repo_id=repo_id,
            local_path=str(root),
            markdown_files=markdown_files,
            code_files=code_files,
            interview_files=interview_files,
            answer_files=answer_files,
            faq_files=faq_files,
        )

    def _iter_supported_files(self, root: Path) -> list[Path]:
        supported_suffixes = MARKDOWN_SUFFIXES | CODE_SUFFIXES
        return [
            file_path
            for file_path in root.rglob("*")
            if file_path.is_file()
            and file_path.suffix.lower() in supported_suffixes
            and not self._should_skip(file_path, root)
        ]

    def _should_skip(self, file_path: Path, root: Path) -> bool:
        relative_parts = file_path.relative_to(root).parts
        return any(part in SKIP_DIRS for part in relative_parts)

    def _is_interview_file(self, relative_path: str) -> bool:
        normalized = relative_path.lower()
        return (
            any(marker in normalized for marker in INTERVIEW_MARKERS)
            and not self._is_answer_file(relative_path)
            and not self._is_faq_file(relative_path)
        )

    def _is_answer_file(self, relative_path: str) -> bool:
        normalized = relative_path.lower()
        return any(marker in normalized for marker in ANSWER_MARKERS)

    def _is_faq_file(self, relative_path: str) -> bool:
        normalized = relative_path.lower()
        return any(marker in normalized for marker in FAQ_MARKERS)
