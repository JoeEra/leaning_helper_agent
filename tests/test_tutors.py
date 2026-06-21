from typing import Any

from devmentor.tutor.code_coach import CodeCoach
from devmentor.tutor.debug_coach import DebugCoach
from devmentor.tutor.theory_tutor import TheoryTutor


class FakeLLM:
    def __init__(self, text: str = "fake generated response") -> None:
        self.text = text
        self.calls: list[dict[str, Any]] = []

    def generate(self, prompt: str, variables: dict[str, Any]) -> str:
        self.calls.append({"prompt": prompt, "variables": variables})
        return self.text


STEP = {
    "id": "step_react_loop",
    "title": "理解 Agent 最小执行循环",
    "status": "READY",
    "theory_points": [
        "Agent 是状态、推理、行动、观察组成的循环。",
        "ReAct 将 Reasoning 和 Acting 交替组织起来。",
    ],
    "acceptance_criteria": ["能用自己的话解释 Thought/Action/Observation/Final Answer。"],
    "common_mistakes": ["把 Agent 写成一次性函数调用。"],
    "related_sources": ["docs/chapter4/Chapter4-Building-Classic-Agent-Paradigms.md"],
    "metadata": {"route": "react_minimal_agent"},
}

PROJECT_STEP = {
    **STEP,
    "id": "step_project_structure",
    "title": "创建示例项目结构",
    "theory_points": ["项目结构需要区分主逻辑、工具和测试。"],
    "acceptance_criteria": ["创建可运行的示例包结构。", "pytest 能发现测试文件。"],
    "common_mistakes": ["把所有代码都写在一个脚本里。"],
}

TOOL_STEP = {
    **STEP,
    "id": "step_tool",
    "title": "实现 Tool 抽象",
    "theory_points": [
        "Tool 是 Agent 访问外部能力的稳定接口。",
        "工具需要 name、description、run。",
    ],
    "acceptance_criteria": ["定义 Tool 协议或基类。", "至少能实例化并调用一个工具。"],
    "common_mistakes": ["工具没有清晰输入输出。"],
}


def test_theory_tutor_explains_react_without_llm() -> None:
    response = TheoryTutor().explain(
        current_step=STEP,
        retrieved_context=["ReAct Agent uses Thought, Action, Observation."],
        user_profile={},
        user_input="我不理解 ReAct",
    )

    assert response.kind == "theory"
    assert response.step_id == STEP["id"]
    assert "ReAct" in response.summary
    assert response.metadata["mode_label"] == "概念理解"
    assert response.citations
    assert response.metadata["fallback"] is True


def test_code_coach_gives_project_structure_file_actions() -> None:
    response = CodeCoach().guide(
        current_step=PROJECT_STEP,
        retrieved_context=[],
        user_profile={},
        user_input="这一步要写哪些文件",
    )

    assert response.kind == "code_hint"
    assert response.step_id == PROJECT_STEP["id"]
    assert response.metadata["mode_label"] == "编码操作"
    assert response.metadata["full_answer"] is False
    assert any("react_agent_demo/agent.py" in item for item in response.guidance)
    assert any("react_agent_demo/tools.py" in item for item in response.guidance)
    assert any("tests/test_agent_demo.py" in item for item in response.guidance)
    assert any("pytest" in item for item in response.guidance)


def test_code_coach_gives_tool_code_for_definition_question() -> None:
    response = CodeCoach().guide(
        current_step=TOOL_STEP,
        retrieved_context=[],
        user_profile={},
        user_input="我不理解，怎么定义",
    )

    assert response.kind == "code_hint"
    assert response.step_id == TOOL_STEP["id"]
    assert response.metadata["mode_label"] == "编码操作"
    assert response.metadata["full_answer"] is False
    assert any("react_agent_demo/tools.py" in item for item in response.guidance)
    assert any("class BaseTool" in item for item in response.guidance)
    assert any("NotImplementedError" in item for item in response.guidance)
    assert "完成本步" in response.next_action


def test_code_coach_uses_llm_answer_without_extra_fallback_guidance() -> None:
    fake_llm = FakeLLM("打开 tools.py，写 BaseTool，然后运行 pytest。")

    response = CodeCoach(llm=fake_llm).guide(
        current_step=TOOL_STEP,
        retrieved_context=[],
        user_profile={},
        user_input="怎么定义",
    )

    assert response.summary == "打开 tools.py，写 BaseTool，然后运行 pytest。"
    assert response.guidance == []
    assert response.metadata["fallback"] is False
    assert fake_llm.calls


def test_code_coach_cleans_markdowny_llm_answer() -> None:
    fake_llm = FakeLLM(
        """根据当前步骤，你需要实现一个 **Tool 抽象基类**。

---

### 1. 打开/创建文件
打开 `react_agent_demo/tools.py`。

### 2. 写入代码
```python
class Tool:
    pass
```

**下一步提示**：通过后，点击“完成本步”。
"""
    )

    response = CodeCoach(llm=fake_llm).guide(
        current_step=TOOL_STEP,
        retrieved_context=[],
        user_profile={},
        user_input="怎么定义",
    )

    assert "---" not in response.summary
    assert "###" not in response.summary
    assert "**" not in response.summary
    assert "1. 打开/创建文件" in response.summary
    assert "```python" in response.summary
    assert response.next_action == ""


def test_debug_coach_builds_debug_plan_from_error_log() -> None:
    response = DebugCoach().troubleshoot(
        current_step=STEP,
        retrieved_context=[],
        user_profile={},
        user_input="Traceback ... ValueError: invalid action",
    )

    assert response.kind == "debug_plan"
    assert response.step_id == STEP["id"]
    assert response.metadata["error_name"] == "ValueError"
    assert any("pytest" in item for item in response.guidance)


def test_tutors_accept_fake_llm() -> None:
    fake_llm = FakeLLM("LLM explanation tied to current step")

    response = TheoryTutor(llm=fake_llm).explain(
        current_step=STEP,
        retrieved_context=[],
        user_profile={"level": "beginner"},
        user_input="why",
    )

    assert response.summary == "LLM explanation tied to current step"
    assert fake_llm.calls
    assert fake_llm.calls[0]["variables"]["current_step"]["id"] == STEP["id"]
