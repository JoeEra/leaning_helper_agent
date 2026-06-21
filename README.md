# Devmentor

Devmentor 是一个本地学习助手 Agent。它可以加载课程仓库、解析 Markdown、建立本地 Chroma 索引、生成学习路线、通过 LangGraph 控制学习流程，并在完成学习后进入面试练习。

## 环境要求

- Python 3.11+
- Git，用于加载 GitHub 仓库

## 安装

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -e ".[dev]"
```

## 配置 DeepSeek

复制配置文件：

```powershell
Copy-Item .env.example .env
```

在 `.env` 中填写：

```env
LLM_PROVIDER=deepseek
DEEPSEEK_API_KEY=你的 DeepSeek Key
DEEPSEEK_BASE_URL=https://api.deepseek.com/v1
DEEPSEEK_CHAT_MODEL=deepseek-chat
```

说明：

- Tutor 问答、Debug 指导、面试评价会优先使用 DeepSeek。
- 如果没有配置 key，系统会退回本地规则 fallback，测试不会依赖真实 API。
- embedding 仍然支持 OpenAI-compatible 配置；没有 embedding key 时会使用本地 HashEmbedding。

## 启动小窗口 UI

```powershell
uvicorn devmentor.main:app --reload
```

浏览器打开：

```text
http://127.0.0.1:8000/ui
```

建议流程：

1. 点击“规划”。
2. 点击“开始”。
3. 按当前步骤提示回答或提问。
4. 可以直接问“我接下来干什么”“这一步要写哪些文件”“这里为什么这样设计”。

## CLI Demo

```powershell
devmentor load https://github.com/datawhalechina/hello-agents.git
devmentor index --repo-id hello-agents
devmentor plan --repo-id hello-agents --goal "学习 ReAct 并实现最小 Agent"
devmentor start --route-id <route_id>
devmentor feedback "我完成了"
devmentor feedback "我不理解 ReAct 为什么要这样做"
devmentor feedback "我报错了" --error-log error.txt
devmentor interview start
devmentor interview answer "ReAct 通过 Thought、Action、Observation 循环工作，我会在项目里实现 AgentState、Tool、trace、max_iterations 和 pytest 测试。"
```

## API Demo

启动 API：

```powershell
uvicorn devmentor.main:app --reload
```

加载并索引仓库：

```powershell
curl -X POST http://127.0.0.1:8000/repos/load `
  -H "Content-Type: application/json" `
  -d "{\"source\":\"https://github.com/datawhalechina/hello-agents.git\"}"

curl -X POST http://127.0.0.1:8000/repos/index `
  -H "Content-Type: application/json" `
  -d "{\"repo_id\":\"hello-agents\"}"
```

规划并开始学习：

```powershell
curl -X POST http://127.0.0.1:8000/plans `
  -H "Content-Type: application/json" `
  -d "{\"repo_id\":\"hello-agents\",\"goal\":\"学习 ReAct 并实现最小 Agent\"}"

curl -X POST http://127.0.0.1:8000/sessions/start `
  -H "Content-Type: application/json" `
  -d "{\"route_id\":\"<route_id>\",\"user_id\":\"local\"}"
```

发送反馈：

```powershell
curl -X POST http://127.0.0.1:8000/sessions/feedback `
  -H "Content-Type: application/json" `
  -d "{\"session_id\":\"<session_id>\",\"feedback\":\"我接下来干什么？\"}"
```

## 常用命令

```powershell
pytest
ruff check src tests
python -m devmentor.cli.app --help
uvicorn devmentor.main:app --reload
```

## 项目结构

```text
src/devmentor/
  agents/       LangGraph 学习流程
  api/          FastAPI routes
  cli/          Typer CLI
  db/           SQLModel schema and repositories
  interview/    面试题选择与评分
  memory/       短期记录和长期能力画像
  planner/      内置学习路线
  rag/          Chunk、Chroma 索引和检索
  repo/         仓库加载、扫描、Markdown 解析
  services/     API/CLI workflow orchestration
  tutor/        TheoryTutor、CodeCoach、DebugCoach
```
