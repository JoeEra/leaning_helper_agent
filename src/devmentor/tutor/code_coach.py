"""Code coach for step-level implementation guidance."""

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


class CodeCoach:
    """Give implementation guidance with concrete files, code, and commands."""

    def __init__(self, llm: TutorLLM | None = None) -> None:
        self.llm = llm
        self.prompt = load_prompt("code_coach.md")

    def guide(
        self,
        current_step: dict[str, Any],
        retrieved_context: list[Any] | None = None,
        user_profile: dict[str, Any] | None = None,
        user_input: str = "",
    ) -> TutorResponse:
        """Return structured coding guidance for a user's implementation question."""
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
        criteria = [str(item) for item in get_step_value(current_step, "acceptance_criteria", [])]
        user_question = user_input.strip()

        if generated:
            cleaned_generated = self._clean_generated(generated)
            return TutorResponse(
                kind="code_hint",
                step_id=step_id,
                step_title=step_title,
                summary=cleaned_generated,
                guidance=[],
                hints=[],
                citations=collect_citations(current_step, retrieved_context),
                next_action="",
                metadata={
                    "fallback": False,
                    "full_answer": False,
                    "mode": "implementation",
                    "mode_label": "编码操作",
                    "user_question": user_question,
                },
            )

        guidance = self._implementation_guidance(
            step_title=step_title,
            criteria=criteria,
            user_question=user_question,
        )
        return TutorResponse(
            kind="code_hint",
            step_id=step_id,
            step_title=step_title,
            summary=f"这是开发步骤。你先按下面的文件和代码做最小实现：{step_title}。",
            guidance=guidance,
            hints=[
                "先让测试跑起来，再扩展功能。",
                "如果报错，不要大改；把第一段 traceback 发给我。",
            ],
            citations=collect_citations(current_step, retrieved_context),
            next_action="完成后点击“完成本步”；如果失败，把命令和错误日志发给我。",
            metadata={
                "fallback": True,
                "full_answer": False,
                "mode": "implementation",
                "mode_label": "编码操作",
                "user_question": user_question,
            },
        )

    def _implementation_guidance(
        self,
        step_title: str,
        criteria: list[str],
        user_question: str,
    ) -> list[str]:
        text = f"{step_title} {user_question}".lower()
        guidance = [f"当前步骤：{step_title}"]
        if criteria:
            guidance.append(f"验收目标：{criteria[0]}")

        if "项目结构" in step_title or "文件" in user_question or "目录" in user_question:
            guidance.extend(
                [
                    "创建目录：`react_agent_demo/`。",
                    "创建 `react_agent_demo/__init__.py`，内容可以先留空。",
                    (
                        "创建 `react_agent_demo/agent.py`：\n"
                        "```python\nclass SimpleReActAgent:\n    pass\n```"
                    ),
                    (
                        "创建 `react_agent_demo/tools.py`：\n"
                        "```python\nclass BaseTool:\n    pass\n```"
                    ),
                    (
                        "创建 `tests/test_agent_demo.py`：\n"
                        "```python\n"
                        "from react_agent_demo.agent import SimpleReActAgent\n\n"
                        "def test_agent_can_import():\n"
                        "    assert SimpleReActAgent is not None\n"
                        "```"
                    ),
                    "运行：`pytest tests/test_agent_demo.py`。",
                ]
            )
            return guidance

        if "tool" in text or "工具" in text:
            guidance.extend(
                [
                    "打开 `react_agent_demo/tools.py`。",
                    (
                        "先写这个最小基类：\n"
                        "```python\n"
                        "class BaseTool:\n"
                        "    name: str\n"
                        "    description: str\n\n"
                        "    def run(self, input_text: str) -> str:\n"
                        "        raise NotImplementedError\n"
                        "```"
                    ),
                    (
                        "再写一个最小测试 `tests/test_agent_demo.py`：\n"
                        "```python\n"
                        "import pytest\n"
                        "from react_agent_demo.tools import BaseTool\n\n"
                        "def test_base_tool_requires_run():\n"
                        "    tool = BaseTool()\n"
                        "    with pytest.raises(NotImplementedError):\n"
                        "        tool.run('hello')\n"
                        "```"
                    ),
                    "运行：`pytest tests/test_agent_demo.py`。",
                    "这一步先不要写注册器，也不要接 LLM；只把接口定清楚。",
                ]
            )
            return guidance

        if "calculator" in text or "计算器" in text:
            guidance.extend(
                [
                    "继续编辑 `react_agent_demo/tools.py`。",
                    (
                        "新增 `CalculatorTool`：\n"
                        "```python\n"
                        "class CalculatorTool(BaseTool):\n"
                        "    name = 'calculator'\n"
                        "    description = '用于计算简单四则运算表达式'\n\n"
                        "    def run(self, input_text: str) -> str:\n"
                        "        try:\n"
                        "            allowed = set('0123456789+-*/(). ')\n"
                        "            if any(char not in allowed for char in input_text):\n"
                        "                return '错误：表达式包含不支持的字符'\n"
                        "            return str(eval(input_text, {'__builtins__': {}}, {}))\n"
                        "        except Exception as exc:\n"
                        "            return f'错误：{exc}'\n"
                        "```"
                    ),
                    (
                        "补测试：\n"
                        "```python\n"
                        "from react_agent_demo.tools import CalculatorTool\n\n"
                        "def test_calculator_adds_numbers():\n"
                        "    assert CalculatorTool().run('1+1') == '2'\n\n"
                        "def test_calculator_rejects_bad_input():\n"
                        "    assert '错误' in CalculatorTool().run(\"__import__('os')\")\n"
                        "```"
                    ),
                    "运行：`pytest tests/test_agent_demo.py`。",
                ]
            )
            return guidance

        if "prompt" in text:
            guidance.extend(
                [
                    "创建 `react_agent_demo/prompts.py`。",
                    (
                        "写入：\n"
                        "```python\n"
                        "REACT_PROMPT = '''\n"
                        "你可以使用工具解决问题。\n"
                        "必须按下面格式输出：\n"
                        "Thought: ...\n"
                        "Action: ...\n"
                        "Action Input: ...\n"
                        "Observation: ...\n"
                        "Final Answer: ...\n"
                        "'''\n"
                        "```"
                    ),
                    "写测试检查这些字段都存在。",
                ]
            )
            return guidance

        guidance.extend(
            [
                "先定位这一步要改的文件。",
                "写一个只覆盖当前验收标准的最小测试。",
                "补最小代码让这个测试通过。",
                "运行：`pytest tests/test_agent_demo.py`。",
            ]
        )
        return guidance

    def _clean_generated(self, generated: str) -> str:
        """Make LLM Markdown feel like an in-app coaching message."""
        lines: list[str] = []
        in_code_block = False
        for raw_line in generated.strip().splitlines():
            line = raw_line.rstrip()
            stripped = line.strip()

            if stripped.startswith("```"):
                in_code_block = not in_code_block
                lines.append(stripped)
                continue

            if in_code_block:
                lines.append(line)
                continue

            if not stripped:
                if lines and lines[-1]:
                    lines.append("")
                continue

            if re.fullmatch(r"-{3,}|\*{3,}|_{3,}", stripped):
                continue

            stripped = re.sub(r"^#{1,6}\s*", "", stripped)
            stripped = re.sub(r"^\*\*(.+?)\*\*[:：]?\s*$", r"\1", stripped)
            stripped = stripped.replace("**", "")
            stripped = stripped.replace("__", "")
            lines.append(stripped)

        compact_lines: list[str] = []
        previous_blank = False
        for line in lines:
            blank = not line.strip()
            if blank and previous_blank:
                continue
            compact_lines.append(line)
            previous_blank = blank
        return "\n".join(compact_lines).strip()
