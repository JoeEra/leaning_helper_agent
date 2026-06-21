"""Debug coach for error-log based troubleshooting."""

from __future__ import annotations

import re
from typing import Any

from devmentor.tutor.base import (
    TutorLLM,
    TutorResponse,
    collect_citations,
    get_step_value,
    load_prompt,
    normalize_context,
    safe_generate,
)


class DebugCoach:
    """Turn an error log into a small debugging plan."""

    def __init__(self, llm: TutorLLM | None = None) -> None:
        self.llm = llm
        self.prompt = load_prompt("debug_coach.md")

    def troubleshoot(
        self,
        current_step: dict[str, Any],
        retrieved_context: list[Any] | None = None,
        user_profile: dict[str, Any] | None = None,
        user_input: str = "",
    ) -> TutorResponse:
        """Return structured debugging guidance."""
        variables = {
            "current_step": current_step,
            "retrieved_context": normalize_context(retrieved_context),
            "user_profile": user_profile or {},
            "user_input": user_input,
        }
        generated = safe_generate(self.llm, self.prompt, variables)
        return self._build_response(current_step, retrieved_context, user_input, generated)

    def _build_response(
        self,
        current_step: dict[str, Any],
        retrieved_context: list[Any] | None,
        user_input: str,
        generated: str,
    ) -> TutorResponse:
        step_id = str(get_step_value(current_step, "id", ""))
        step_title = str(get_step_value(current_step, "title", "当前步骤"))
        error_name = self._extract_error_name(user_input)
        summary = (
            generated.strip()
            if generated
            else f"先从 {error_name or '这次报错'} 的第一个失败位置开始排查。"
        )
        guidance = [
            "先完整保留第一个异常类型和错误信息。",
            "找到 traceback 中最靠上的项目代码位置。",
            "检查当前步骤期望的数据形状是否和失败调用一致。",
            "收窄或新增一个能复现错误的 pytest 用例。",
        ]
        if error_name:
            guidance.insert(0, f"先定位 {error_name}，不要同时改无关代码。")

        hints = [
            "原因没解释清楚前，不要一次改多个文件。",
            "把 traceback 和触发它的命令放在一起看。",
        ]

        return TutorResponse(
            kind="debug_plan",
            step_id=step_id,
            step_title=step_title,
            summary=summary,
            guidance=guidance[:5],
            hints=hints,
            citations=collect_citations(current_step, retrieved_context),
            next_action="每次只改一处，然后重新运行最小复现命令。",
            metadata={"fallback": not bool(generated), "error_name": error_name or ""},
        )

    def _extract_error_name(self, user_input: str) -> str:
        match = re.search(r"\b([A-Za-z_][A-Za-z0-9_]*(?:Error|Exception))\b", user_input)
        return match.group(1) if match else ""
