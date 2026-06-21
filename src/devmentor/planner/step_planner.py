"""Step planning for built-in learning routes."""

import hashlib
from dataclasses import dataclass, field
from typing import Literal

StepStatus = Literal["READY", "LOCKED", "DONE"]


@dataclass(frozen=True)
class LearningStep:
    """A single actionable learning step."""

    id: str
    title: str
    status: StepStatus
    theory_points: list[str]
    acceptance_criteria: list[str]
    common_mistakes: list[str]
    related_sources: list[str]
    metadata: dict[str, object] = field(default_factory=dict)


class StepPlanner:
    """Create built-in step plans."""

    def plan_react_agent_steps(self, route_id: str, task_id: str) -> list[LearningStep]:
        """Return the MVP ReAct learning steps."""
        definitions = [
            {
                "title": "理解 Agent 最小执行循环",
                "theory": [
                    "Agent 是由状态、推理、行动、观察组成的循环。",
                    "ReAct 将 Reasoning 和 Acting 交替组织起来。",
                ],
                "acceptance": ["能用自己的话解释 Thought/Action/Observation/Final Answer。"],
                "mistakes": [
                    "把 Agent 理解成一次性函数调用。",
                    "忽略 Observation 会影响下一轮 Thought。",
                ],
                "sources": ["docs/chapter4/Chapter4-Building-Classic-Agent-Paradigms.md"],
                "action_hint": (
                    "这一步先不用写代码。请用 2-4 句话解释 Thought、Action、Observation、"
                    "Final Answer 的顺序；解释清楚后我会带你进入文件创建。"
                ),
            },
            {
                "title": "创建示例项目结构",
                "theory": [
                    "最小项目需要 agent、tools、tests 三类边界。",
                    "先控制目录复杂度，再扩展能力。",
                ],
                "acceptance": ["创建可运行的示例包结构。", "pytest 能发现测试文件。"],
                "mistakes": [
                    "一开始就引入复杂框架。",
                    "业务代码和测试混在一个脚本里。",
                ],
                "sources": [
                    "code/chapter4",
                    "docs/chapter6/Chapter6-Framework-Development-Practice.md",
                ],
                "action_hint": (
                    "第一步，我们先创建文件：`react_agent_demo/__init__.py`、"
                    "`react_agent_demo/agent.py`、`react_agent_demo/tools.py`、"
                    "`tests/test_agent_demo.py`。先只放最小占位和导入测试。"
                ),
            },
            {
                "title": "实现 Tool 抽象",
                "theory": [
                    "Tool 是 Agent 访问外部能力的稳定接口。",
                    "工具需要 name、description、run。",
                ],
                "acceptance": ["定义 Tool 协议或基类。", "至少能实例化并调用一个工具。"],
                "mistakes": [
                    "工具没有清晰输入输出。",
                    "工具异常直接中断 Agent 主循环。",
                ],
                "sources": ["docs/chapter4/Chapter4-Building-Classic-Agent-Paradigms.md"],
                "action_hint": (
                    "打开 `react_agent_demo/tools.py`，先定义一个最小 Tool 基类或协议："
                    "`name`、`description`、`run(input)`。"
                ),
            },
            {
                "title": "实现 CalculatorTool",
                "theory": [
                    "CalculatorTool 用于验证工具调用链路。",
                    "MVP 工具应该尽量确定、易测试。",
                ],
                "acceptance": ["能完成基础四则运算。", "非法表达式返回可读错误。"],
                "mistakes": ["直接 eval 且不做限制。", "错误信息无法作为 Observation。"],
                "sources": ["code/chapter4"],
                "action_hint": (
                    "在 `react_agent_demo/tools.py` 里新增 `CalculatorTool`，"
                    "先支持 `1+1` 这种最小表达式，再写成功和失败两个测试。"
                ),
            },
            {
                "title": "实现 AgentState",
                "theory": [
                    "状态记录 user_input、scratchpad、iterations、final_answer。",
                    "状态让循环可观察、可测试。",
                ],
                "acceptance": ["AgentState 能保存每轮 trace。", "状态对象不依赖全局变量。"],
                "mistakes": [
                    "状态散落在多个局部变量。",
                    "无法复现一次 Agent 执行过程。",
                ],
                "sources": ["docs/chapter7/Chapter7-Building-Your-Agent-Framework.md"],
                "action_hint": (
                    "在 `react_agent_demo/agent.py` 中创建 `AgentState` 数据结构，"
                    "字段先包含 `user_input`、`scratchpad`、`iterations`、`final_answer`。"
                ),
            },
            {
                "title": "设计 ReAct Prompt",
                "theory": [
                    "Prompt 需要约束输出格式。",
                    "工具列表和停止条件必须明确。",
                ],
                "acceptance": [
                    "Prompt 包含 Thought/Action/Action Input/Observation/Final Answer 格式。"
                ],
                "mistakes": [
                    "Prompt 没有规定 Action Input。",
                    "没有告诉模型何时输出最终答案。",
                ],
                "sources": ["docs/chapter4/Chapter4-Building-Classic-Agent-Paradigms.md"],
                "action_hint": (
                    "创建 `react_agent_demo/prompts.py`，写 `REACT_PROMPT`，"
                    "明确五个字段：Thought、Action、Action Input、Observation、Final Answer。"
                ),
            },
            {
                "title": "实现 SimpleReActAgent 主循环",
                "theory": [
                    "主循环负责调用 LLM、解析动作、执行工具、追加观察。",
                    "每一轮只做一件清晰的事。",
                ],
                "acceptance": [
                    "能完成至少一个需要 CalculatorTool 的问题。",
                    "能在 Final Answer 时停止。",
                ],
                "mistakes": [
                    "解析失败没有分支。",
                    "工具输出没有写回 scratchpad。",
                ],
                "sources": ["docs/chapter4/Chapter4-Building-Classic-Agent-Paradigms.md"],
                "action_hint": (
                    "在 `react_agent_demo/agent.py` 中写 `SimpleReActAgent.run()`，"
                    "先用 fake LLM 输出固定 Action，跑通一轮工具调用。"
                ),
            },
            {
                "title": "增加 max_iterations",
                "theory": [
                    "max_iterations 是防止 Agent 无限循环的安全阀。",
                    "停止条件属于控制面。",
                ],
                "acceptance": [
                    "超过最大轮数时返回明确失败信息。",
                    "测试覆盖达到上限的场景。",
                ],
                "mistakes": ["while True 没有保护。", "上限写死且不可配置。"],
                "sources": ["docs/chapter7/Chapter7-Building-Your-Agent-Framework.md"],
                "action_hint": (
                    "给 `SimpleReActAgent` 增加 `max_iterations` 参数，并写一个 fake LLM "
                    "永远不输出 Final Answer 的测试。"
                ),
            },
            {
                "title": "增加 trace 记录",
                "theory": [
                    "trace 是调试 Agent 行为的一手证据。",
                    "每轮应记录 thought、action、input、observation。",
                ],
                "acceptance": [
                    "每次运行能输出结构化 trace。",
                    "trace 中能看到工具调用和观察结果。",
                ],
                "mistakes": [
                    "只记录最终答案。",
                    "trace 是不可解析的长字符串。",
                ],
                "sources": ["docs/chapter15/Chapter15-Building-Cyber-Town.md"],
                "action_hint": (
                    "给 `AgentState` 增加 `trace` 列表，每一轮追加结构化字典，"
                    "测试里断言 trace 包含 action 和 observation。"
                ),
            },
            {
                "title": "增加错误处理",
                "theory": [
                    "Agent 错误包括解析失败、未知工具、工具执行失败、LLM 返回异常。",
                    "错误应转为可恢复观察或明确终止。",
                ],
                "acceptance": [
                    "未知工具不会导致程序崩溃。",
                    "工具异常会进入 trace。",
                ],
                "mistakes": [
                    "吞掉异常导致无反馈。",
                    "把所有错误都当成最终答案。",
                ],
                "sources": ["Extra-Chapter/Extra09-Agent应用开发实践踩坑与经验分享.md"],
                "action_hint": (
                    "在工具调用和解析动作的位置加错误分支，先处理未知工具和工具抛异常两种情况。"
                ),
            },
            {
                "title": "编写 pytest 测试",
                "theory": [
                    "Agent MVP 测试应优先 mock LLM 输出。",
                    "确定性测试比真实模型调用更稳定。",
                ],
                "acceptance": [
                    "覆盖工具调用、最终答案、max_iterations、错误处理。",
                    "pytest 能稳定通过。",
                ],
                "mistakes": [
                    "测试依赖真实外部模型。",
                    "只测 happy path。",
                ],
                "sources": ["docs/chapter6/Chapter6-Framework-Development-Practice.md"],
                "action_hint": (
                    "整理 `tests/test_agent_demo.py`，至少覆盖成功工具调用、"
                    "达到最大轮数、未知工具三类场景。"
                ),
            },
            {
                "title": "总结并进入面试模式",
                "theory": [
                    "把实现经验转成可表达的面试答案。",
                    "ReAct 高频考点包括循环、工具、记忆、错误处理。",
                ],
                "acceptance": [
                    "能回答 ReAct 如何工作。",
                    "能说明最小 Agent 的模块边界和局限。",
                ],
                "mistakes": [
                    "只背概念，不会讲实现。",
                    "忽略 Agent 安全和评估问题。",
                ],
                "sources": [
                    "Extra-Chapter/Extra01-面试问题总结.md",
                    "Extra-Chapter/Extra01-参考答案.md",
                ],
                "action_hint": (
                    "用三段话总结：ReAct 循环是什么、你实现了哪些模块、这个 MVP 有什么局限。"
                ),
            },
        ]

        steps: list[LearningStep] = []
        for index, definition in enumerate(definitions):
            status: StepStatus = "READY" if index == 0 else "LOCKED"
            title = str(definition["title"])
            steps.append(
                LearningStep(
                    id=self._step_id(route_id=route_id, task_id=task_id, index=index, title=title),
                    title=title,
                    status=status,
                    theory_points=list(definition["theory"]),
                    acceptance_criteria=list(definition["acceptance"]),
                    common_mistakes=list(definition["mistakes"]),
                    related_sources=list(definition["sources"]),
                    metadata={
                        "route": "react_minimal_agent",
                        "order": index + 1,
                        "action_hint": definition["action_hint"],
                    },
                )
            )
        return steps

    def _step_id(self, route_id: str, task_id: str, index: int, title: str) -> str:
        raw_value = f"{route_id}|{task_id}|{index}|{title}"
        return hashlib.sha256(raw_value.encode("utf-8")).hexdigest()
