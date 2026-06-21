"""Theory tutor for conceptual explanations."""

from __future__ import annotations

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


class TheoryTutor:
    """Explain theory for the current step with an optional LLM."""

    def __init__(self, llm: TutorLLM | None = None) -> None:
        self.llm = llm
        self.prompt = load_prompt("theory_tutor.md")

    def explain(
        self,
        current_step: dict[str, Any],
        retrieved_context: list[Any] | None = None,
        user_profile: dict[str, Any] | None = None,
        user_input: str = "",
    ) -> TutorResponse:
        """Return a structured theory explanation."""
        variables = {
            "current_step": current_step,
            "retrieved_context": normalize_context(retrieved_context),
            "user_profile": user_profile or {},
            "user_input": user_input,
        }
        generated = safe_generate(self.llm, self.prompt, variables)
        return self._build_response(
            current_step=current_step,
            retrieved_context=retrieved_context,
            user_input=user_input,
            generated=generated,
        )

    def _build_response(
        self,
        current_step: dict[str, Any],
        retrieved_context: list[Any] | None,
        user_input: str,
        generated: str,
    ) -> TutorResponse:
        step_id = str(get_step_value(current_step, "id", ""))
        step_title = str(get_step_value(current_step, "title", "当前步骤"))
        theory_points = [str(point) for point in get_step_value(current_step, "theory_points", [])]
        user_question = user_input.strip()
        step_kind = self._step_kind(step_title=step_title, user_question=user_question)

        summary = generated.strip() if generated else self._summary_for(step_kind)
        guidance = self._guidance_for(
            step_kind=step_kind,
            step_title=step_title,
            theory_points=theory_points,
            user_question=user_question,
        )
        hints = [
            "如果你不知道自己是不是理解了，先说一句：它解决什么问题。",
            "再补一句：输入是什么、输出是什么、失败时会怎样。",
        ]

        return TutorResponse(
            kind="theory",
            step_id=step_id,
            step_title=step_title,
            summary=summary,
            guidance=guidance,
            hints=hints,
            citations=collect_citations(current_step, retrieved_context),
            next_action=(
                "把你的理解按“是什么 -> 为什么需要 -> 一个例子”发给我。"
                "如果想进入操作指引，就问“这一步要写哪些文件”或“我现在该做什么”。"
            ),
            metadata={
                "fallback": not bool(generated),
                "mode": "concept",
                "mode_label": "概念理解",
                "step_kind": step_kind,
                "user_question": user_question,
            },
        )

    def _step_kind(self, step_title: str, user_question: str) -> str:
        text = f"{step_title} {user_question}".lower()
        if "项目结构" in step_title or "目录" in user_question or "文件" in user_question:
            return "project_structure"
        if "calculator" in text or "计算器" in text:
            return "calculator_tool"
        if "tool" in text or "工具" in text or "外部能力" in text or "接口" in text:
            return "tool"
        if "state" in text or "状态" in text:
            return "state"
        if "prompt" in text:
            return "prompt"
        if "react" in text or "agent" in text:
            return "react"
        return "general"

    def _summary_for(self, step_kind: str) -> str:
        summaries = {
            "project_structure": (
                "这是学习操作的准备步骤。你不是在理解一个抽象概念，而是在给后面的 Agent 代码"
                "准备一个清晰、可导入、可测试的项目骨架。"
            ),
            "tool": (
                "这是概念理解步骤。Tool 是 Agent 调用外部能力时使用的稳定接口，"
                "它把“Agent 怎么决策”和“能力怎么执行”分开。"
            ),
            "calculator_tool": (
                "这是实现步骤。CalculatorTool 是第一个具体工具，用来验证 Agent 能不能正确调用工具、"
                "读取结果，并把结果写回执行过程。"
            ),
            "state": (
                "AgentState 用来保存输入、每轮执行记录、中间观察和最终答案，"
                "让 Agent 的行为可以复现和测试。"
            ),
            "prompt": (
                "ReAct Prompt 的重点不是写漂亮文案，而是规定模型必须按固定格式输出，"
                "方便程序解析 Thought、Action、Observation 和 Final Answer。"
            ),
            "react": (
                "ReAct 是把“推理”和“行动”交替组织起来的 Agent 循环：先 Thought 思考，"
                "再 Action 调工具，拿到 Observation 后继续判断，直到可以输出 Final Answer。"
            ),
        }
        return summaries.get(
            step_kind,
            "这是概念理解步骤。先把当前步骤的目标、输入输出和验收标准说清楚。",
        )

    def _guidance_for(
        self,
        step_kind: str,
        step_title: str,
        theory_points: list[str],
        user_question: str,
    ) -> list[str]:
        guidance = [f"当前步骤：{step_title}"]
        if user_question:
            guidance.append(f"你刚才问的是：{user_question}")

        if step_kind == "project_structure":
            guidance.extend(
                [
                    "先理解目标：让代码、工具和测试各有自己的位置。",
                    "你要区分三类文件：Agent 主逻辑、工具实现、测试用例。",
                    "这个步骤的成果不是复杂功能，而是一个 pytest 能发现的最小项目。",
                    "判断是否完成：你能说清每个文件夹负责什么，并且 pytest 能跑起来。",
                ]
            )
            return guidance

        if step_kind == "tool":
            guidance.extend(
                [
                    "Tool 是 Agent 和外部能力之间的边界，不是某一个随手写的函数。",
                    "一个最小 Tool 至少说明 name、description、run 三件事。",
                    "name 用来识别工具；description 帮助选择工具；run 负责真正执行。",
                    "判断是否理解：你能解释为什么 Agent 主循环不应该写死所有能力。",
                ]
            )
            return guidance

        if step_kind == "calculator_tool":
            guidance.extend(
                [
                    "先理解它的作用：验证工具调用链路，而不是做一个完整计算器。",
                    "输入是一段表达式，输出应该是计算结果或可读错误。",
                    "它后面会被 Agent 当成一个普通 Tool 调用。",
                ]
            )
            return guidance

        if step_kind == "react":
            guidance.extend(
                [
                    "先画清楚 Thought -> Action -> Observation -> Final Answer 的顺序。",
                    "解释 Action 为什么通常会对应一次工具调用。",
                    "解释 Observation 为什么会影响下一轮 Thought。",
                    "用计算器例子说明：提问 -> 想到要算数 -> 调工具 -> 读结果 -> 回答。",
                ]
            )
            return guidance

        if theory_points:
            guidance.extend(theory_points[:3])
        guidance.append("最后用自己的话写 2-4 句话，确认你能说清这个步骤。")
        return guidance
