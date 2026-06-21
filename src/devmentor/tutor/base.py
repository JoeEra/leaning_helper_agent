"""Shared tutor models and prompt helpers."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from importlib import resources
from typing import Any, Protocol


class TutorLLM(Protocol):
    """Small protocol used by tests and future LLM adapters."""

    def generate(self, prompt: str, variables: dict[str, Any]) -> str:
        """Return generated text for a prompt and structured variables."""


def safe_generate(llm: TutorLLM | None, prompt: str, variables: dict[str, Any]) -> str:
    """Generate optional LLM text without breaking fallback tutoring."""
    if llm is None:
        return ""
    try:
        return llm.generate(prompt, variables)
    except Exception:
        return ""


@dataclass(frozen=True)
class TutorResponse:
    """Structured tutor output attached to a learning step."""

    kind: str
    step_id: str
    step_title: str
    summary: str
    guidance: list[str]
    hints: list[str] = field(default_factory=list)
    citations: list[str] = field(default_factory=list)
    next_action: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-friendly dictionary."""
        return asdict(self)


def get_step_value(current_step: dict[str, Any], key: str, default: Any) -> Any:
    """Read a value from a plain dict step object."""
    value = current_step.get(key, default)
    return default if value is None else value


def load_prompt(name: str) -> str:
    """Load a tutor prompt template bundled with the package."""
    try:
        return resources.files("devmentor.prompts").joinpath(name).read_text(encoding="utf-8")
    except (FileNotFoundError, ModuleNotFoundError):
        return ""


def normalize_context(retrieved_context: list[Any] | None) -> list[str]:
    """Convert retrieved context items into short strings."""
    if not retrieved_context:
        return []

    normalized: list[str] = []
    for item in retrieved_context:
        if isinstance(item, str):
            normalized.append(item)
        elif isinstance(item, dict):
            title = str(item.get("title") or item.get("source_path") or "context")
            content = str(item.get("content") or item.get("text") or "")
            normalized.append(f"{title}: {content}".strip())
        else:
            normalized.append(str(item))
    return normalized


def collect_citations(
    current_step: dict[str, Any],
    retrieved_context: list[Any] | None,
) -> list[str]:
    """Collect source references from the step and retrieved context."""
    citations = [str(source) for source in get_step_value(current_step, "related_sources", [])]
    for item in retrieved_context or []:
        if isinstance(item, dict):
            source = item.get("source_path") or item.get("id")
            if source:
                citations.append(str(source))
    return list(dict.fromkeys(citations))
