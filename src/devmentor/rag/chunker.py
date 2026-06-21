"""Heading-aware Markdown chunking and SQLite persistence."""

import hashlib
from dataclasses import dataclass, field
from itertools import count
from textwrap import wrap

from sqlalchemy.engine import Engine

from devmentor.db.repositories import ChunkRepository
from devmentor.repo.markdown_parser import MarkdownDocument, MarkdownSection


@dataclass(frozen=True)
class Chunk:
    """A chunk ready for retrieval indexing in later phases."""

    id: str
    repo_id: str
    source_type: str
    source_path: str
    title: str
    content: str
    metadata: dict[str, object] = field(default_factory=dict)


class Chunker:
    """Convert parsed Markdown sections into bounded content chunks."""

    def __init__(
        self,
        min_chars: int = 100,
        max_chars: int = 1500,
        engine: Engine | None = None,
    ) -> None:
        if min_chars < 1:
            raise ValueError("min_chars must be positive")
        if max_chars <= min_chars:
            raise ValueError("max_chars must be greater than min_chars")

        self.min_chars = min_chars
        self.max_chars = max_chars
        self.repository = ChunkRepository(engine=engine)

    def chunk_document(self, document: MarkdownDocument) -> list[Chunk]:
        """Chunk a parsed Markdown document."""
        return self.chunk_sections(document.sections)

    def chunk_sections(self, sections: list[MarkdownSection]) -> list[Chunk]:
        """Chunk parsed Markdown sections with short-section merging."""
        merged_sections = self._merge_short_sections(sections)
        chunks: list[Chunk] = []
        index_counter = count()

        for section in merged_sections:
            for content_part in self._split_long_content(section.content):
                index = next(index_counter)
                chunks.append(self._build_chunk(section=section, content=content_part, index=index))

        return chunks

    def save_chunks(self, chunks: list[Chunk]) -> None:
        """Persist chunks to SQLite, replacing chunks for the same source files."""
        self.repository.replace_chunks(chunks)

    def chunk_and_save(self, document: MarkdownDocument) -> list[Chunk]:
        """Chunk a document and persist the resulting chunks."""
        chunks = self.chunk_document(document)
        self.save_chunks(chunks)
        return chunks

    def _merge_short_sections(self, sections: list[MarkdownSection]) -> list[MarkdownSection]:
        if not sections:
            return []

        merged: list[MarkdownSection] = []
        pending: MarkdownSection | None = None

        for section in sections:
            if pending is None:
                pending = section
                continue

            if len(pending.content) < self.min_chars:
                pending = self._combine_sections(pending, section)
                continue

            merged.append(pending)
            pending = section

        if pending is not None:
            if merged and len(pending.content) < self.min_chars:
                merged[-1] = self._combine_sections(merged[-1], pending)
            else:
                merged.append(pending)

        return merged

    def _combine_sections(
        self,
        first: MarkdownSection,
        second: MarkdownSection,
    ) -> MarkdownSection:
        heading_path = second.heading_path or first.heading_path
        title = second.title or first.title
        first_content = first.content.strip()
        second_content = second.content.strip()
        content = "\n\n".join(part for part in [first_content, second_content] if part)
        metadata = {
            **first.metadata,
            "heading_path": heading_path,
            "merged_heading_paths": [
                path for path in [first.heading_path, second.heading_path] if path
            ],
        }
        return MarkdownSection(
            repo_id=first.repo_id,
            source_type=first.source_type,
            source_path=first.source_path,
            title=title,
            content=content,
            heading_path=heading_path,
            metadata=metadata,
        )

    def _split_long_content(self, content: str) -> list[str]:
        stripped = content.strip()
        if len(stripped) <= self.max_chars:
            return [stripped]

        parts: list[str] = []
        current = ""
        for paragraph in stripped.split("\n\n"):
            paragraph = paragraph.strip()
            if not paragraph:
                continue

            if len(paragraph) > self.max_chars:
                if current:
                    parts.append(current.strip())
                    current = ""
                parts.extend(wrap(paragraph, width=self.max_chars, break_long_words=False))
                continue

            next_value = f"{current}\n\n{paragraph}".strip() if current else paragraph
            if len(next_value) > self.max_chars:
                parts.append(current.strip())
                current = paragraph
            else:
                current = next_value

        if current:
            parts.append(current.strip())

        return self._merge_tiny_parts(parts)

    def _merge_tiny_parts(self, parts: list[str]) -> list[str]:
        if len(parts) <= 1:
            return parts

        merged: list[str] = []
        for part in parts:
            can_merge = (
                merged
                and len(part) < self.min_chars
                and len(merged[-1]) + len(part) + 2 <= self.max_chars
            )
            if can_merge:
                merged[-1] = f"{merged[-1]}\n\n{part}".strip()
            else:
                merged.append(part)
        return merged

    def _build_chunk(self, section: MarkdownSection, content: str, index: int) -> Chunk:
        metadata = {
            **section.metadata,
            "repo_id": section.repo_id,
            "source_type": section.source_type,
            "source_path": section.source_path,
            "heading_path": section.heading_path,
            "chunk_index": index,
        }
        return Chunk(
            id=self._chunk_id(section=section, content=content, index=index),
            repo_id=section.repo_id,
            source_type=section.source_type,
            source_path=section.source_path,
            title=section.title,
            content=content,
            metadata=metadata,
        )

    def _chunk_id(self, section: MarkdownSection, content: str, index: int) -> str:
        raw_value = "|".join(
            [
                section.repo_id,
                section.source_path,
                section.heading_path,
                str(index),
                content,
            ]
        )
        return hashlib.sha256(raw_value.encode("utf-8")).hexdigest()
