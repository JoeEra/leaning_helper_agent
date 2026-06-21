"""Small browser UI for Devmentor."""

from fastapi import APIRouter
from fastapi.responses import HTMLResponse

router = APIRouter(tags=["ui"])


@router.get("/ui", response_class=HTMLResponse)
def read_ui() -> str:
    """Return the lightweight browser chat UI."""
    return UI_HTML


UI_HTML = """
<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Devmentor</title>
  <style>
    :root {
      --ink: #1f2937;
      --muted: #6b7280;
      --line: #d7dde5;
      --surface: #f5f7fb;
      --panel: #ffffff;
      --accent: #0f766e;
      --accent-dark: #115e59;
      --soft: #e7f4f2;
      --danger: #9f1239;
    }

    * { box-sizing: border-box; }

    body {
      margin: 0;
      min-height: 100vh;
      display: grid;
      place-items: center;
      background: var(--surface);
      color: var(--ink);
      font-family: Inter, ui-sans-serif, system-ui, "Segoe UI", sans-serif;
    }

    .window {
      width: min(500px, calc(100vw - 28px));
      height: min(780px, calc(100vh - 28px));
      display: grid;
      grid-template-rows: auto auto 1fr auto;
      overflow: hidden;
      border: 1px solid var(--line);
      border-radius: 8px;
      background: var(--panel);
      box-shadow: 0 18px 48px rgb(15 23 42 / 14%);
    }

    header {
      display: flex;
      align-items: center;
      gap: 12px;
      padding: 14px 16px;
      border-bottom: 1px solid var(--line);
    }

    .mark {
      width: 34px;
      height: 34px;
      display: grid;
      place-items: center;
      border-radius: 7px;
      background: #12223a;
      color: #f8fafc;
      font-size: 13px;
      font-weight: 700;
    }

    h1 {
      margin: 0;
      font-size: 15px;
      line-height: 1.2;
    }

    .status {
      margin-top: 3px;
      color: var(--muted);
      font-size: 12px;
    }

    .setup {
      display: grid;
      gap: 8px;
      padding: 12px 14px;
      border-bottom: 1px solid var(--line);
      background: #fbfcfe;
    }

    .row {
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 8px;
    }

    input,
    textarea {
      width: 100%;
      border: 1px solid var(--line);
      border-radius: 7px;
      padding: 9px 10px;
      color: var(--ink);
      background: #fff;
      font: inherit;
      font-size: 13px;
      outline: none;
    }

    textarea {
      min-height: 44px;
      max-height: 120px;
      resize: vertical;
    }

    input:focus,
    textarea:focus {
      border-color: var(--accent);
      box-shadow: 0 0 0 3px rgb(15 118 110 / 12%);
    }

    .actions {
      display: grid;
      grid-template-columns: repeat(5, 1fr);
      gap: 8px;
    }

    button {
      min-height: 36px;
      border: 1px solid var(--line);
      border-radius: 7px;
      background: #fff;
      color: var(--ink);
      font: inherit;
      font-size: 13px;
      cursor: pointer;
    }

    button:hover {
      border-color: #aeb8c6;
      background: #f8fafc;
    }

    button.primary {
      border-color: var(--accent);
      background: var(--accent);
      color: #fff;
    }

    button.primary:hover {
      border-color: var(--accent-dark);
      background: var(--accent-dark);
    }

    .transcript {
      display: flex;
      flex-direction: column;
      gap: 10px;
      overflow-y: auto;
      padding: 14px;
      background: #f8fafc;
    }

    .msg {
      width: fit-content;
      max-width: 92%;
      border: 1px solid var(--line);
      border-radius: 8px;
      padding: 10px 11px;
      background: #fff;
      font-size: 13px;
      line-height: 1.5;
      white-space: pre-wrap;
    }

    .msg.user {
      align-self: flex-end;
      border-color: #b7d8d3;
      background: var(--soft);
    }

    .msg.error {
      border-color: #fecdd3;
      color: var(--danger);
      background: #fff1f2;
    }

    .composer {
      display: grid;
      grid-template-columns: 1fr auto;
      gap: 8px;
      padding: 12px 14px;
      border-top: 1px solid var(--line);
      background: #fff;
    }

    .side-actions {
      display: grid;
      gap: 8px;
      align-content: start;
    }

    .tiny {
      color: var(--muted);
      font-size: 12px;
    }

    @media (max-width: 520px) {
      .window {
        width: 100vw;
        height: 100vh;
        border: 0;
        border-radius: 0;
      }

      .actions { grid-template-columns: repeat(2, 1fr); }
    }
  </style>
</head>
<body>
  <main class="window" aria-label="Devmentor 对话窗口">
    <header>
      <div class="mark" aria-hidden="true">DM</div>
      <div>
        <h1>Devmentor</h1>
        <div id="status" class="status">就绪</div>
      </div>
    </header>

    <section class="setup" aria-label="流程控制">
      <input id="repoSource" aria-label="仓库地址"
        value="https://github.com/datawhalechina/hello-agents.git" />
      <div class="row">
        <input id="repoId" aria-label="仓库 ID" placeholder="仓库 ID" value="hello-agents" />
        <input id="userId" aria-label="用户 ID" placeholder="用户 ID" value="local" />
      </div>
      <input id="goal" aria-label="学习目标" value="学习 ReAct 并实现最小 Agent" />
      <div class="actions">
        <button id="loadBtn">加载</button>
        <button id="indexBtn">索引</button>
        <button id="planBtn">规划</button>
        <button id="startBtn" class="primary">开始</button>
        <button id="finishBtn">完成本步</button>
      </div>
      <div class="tiny">会话状态保存在当前浏览器标签页。开发步骤里可以直接问“怎么写”。</div>
    </section>

    <section id="transcript" class="transcript" aria-live="polite"></section>

    <section class="composer" aria-label="反馈输入">
      <div>
        <textarea id="message" aria-label="消息"
          placeholder="直接提问：怎么定义 / 这个文件写什么 / 为什么报错"></textarea>
        <textarea id="errorLog" aria-label="错误日志"
          placeholder="可选：粘贴 error log"></textarea>
      </div>
      <div class="side-actions">
        <button id="sendBtn" class="primary">发送</button>
        <button id="askBtn">面试题</button>
        <button id="answerBtn">评分</button>
      </div>
    </section>
  </main>

  <script>
    const state = {
      repoId: localStorage.getItem("dm_repo_id") || "hello-agents",
      routeId: localStorage.getItem("dm_route_id") || "",
      sessionId: localStorage.getItem("dm_session_id") || "",
      questionId: localStorage.getItem("dm_question_id") || "",
    };

    const $ = (id) => document.getElementById(id);
    const transcript = $("transcript");

    function setStatus(text) {
      $("status").textContent = text;
    }

    function addMessage(text, role = "assistant") {
      const node = document.createElement("div");
      node.className = `msg ${role}`;
      node.textContent = text;
      transcript.appendChild(node);
      transcript.scrollTop = transcript.scrollHeight;
    }

    async function postJson(url, payload) {
      const response = await fetch(url, {
        method: "POST",
        headers: {"Content-Type": "application/json"},
        body: JSON.stringify(payload),
      });
      const data = await response.json();
      if (!response.ok) {
        throw new Error(data.detail || response.statusText);
      }
      return data;
    }

    async function run(label, task) {
      try {
        setStatus(label);
        await task();
        setStatus("就绪");
      } catch (error) {
        setStatus("出错");
        addMessage(error.message, "error");
      }
    }

    async function sendFeedback(text, visible = true) {
      if (!state.sessionId) {
        addMessage("请先点击“开始”。", "error");
        return;
      }
      if (visible) addMessage(text, "user");
      const data = await postJson("/sessions/feedback", {
        session_id: state.sessionId,
        feedback: text,
        error_log: $("errorLog").value,
      });
      $("message").value = "";
      $("errorLog").value = "";
      addMessage(data.response || "已收到反馈。");
    }

    $("loadBtn").onclick = () => run("正在加载仓库", async () => {
      const data = await postJson("/repos/load", {
        source: $("repoSource").value,
        reuse_existing: true,
      });
      state.repoId = data.repo_id;
      $("repoId").value = data.repo_id;
      localStorage.setItem("dm_repo_id", data.repo_id);
      addMessage(`已加载：${data.repo_id}\\nMarkdown 文件：${data.markdown_files.length}`);
    });

    $("indexBtn").onclick = () => run("正在建立索引", async () => {
      const repoId = $("repoId").value || state.repoId;
      const data = await postJson("/repos/index", {repo_id: repoId});
      addMessage(`已索引：${data.repo_id}\\n切片数量：${data.indexed_chunks}`);
    });

    $("planBtn").onclick = () => run("正在规划路线", async () => {
      const data = await postJson("/plans", {
        repo_id: $("repoId").value || state.repoId,
        goal: $("goal").value,
      });
      state.routeId = data.id;
      localStorage.setItem("dm_route_id", data.id);
      addMessage(`学习路线：${data.id}\\n步骤数量：${data.tasks[0].steps.length}`);
    });

    $("startBtn").onclick = () => run("正在开始学习", async () => {
      const data = await postJson("/sessions/start", {
        route_id: state.routeId || null,
        goal: state.routeId ? null : $("goal").value,
        user_id: $("userId").value || "local",
      });
      state.sessionId = data.session_id;
      localStorage.setItem("dm_session_id", data.session_id);
      addMessage(data.response || "学习会话已开始。");
    });

    $("finishBtn").onclick = () => run("正在进入下一步", async () => {
      await sendFeedback("我完成了", false);
    });

    $("sendBtn").onclick = () => run("正在发送", async () => {
      const text = $("message").value.trim();
      if (!text) return;
      await sendFeedback(text, true);
    });

    $("askBtn").onclick = () => run("正在生成面试题", async () => {
      const data = await postJson("/interview/next-question", {
        user_id: $("userId").value || "local",
        repo_id: $("repoId").value || state.repoId,
        learned_topics: ["ReAct", "Agent"],
      });
      state.questionId = data.id;
      localStorage.setItem("dm_question_id", data.id);
      addMessage(`[${data.question_id} ${data.category}]\\n${data.question_text}`);
    });

    $("answerBtn").onclick = () => run("正在评分", async () => {
      const answer = $("message").value.trim();
      if (!answer) return;
      addMessage(answer, "user");
      const data = await postJson("/interview/answer", {
        user_id: $("userId").value || "local",
        question_record_id: state.questionId,
        answer,
      });
      const evaluation = data.evaluation;
      $("message").value = "";
      addMessage(
        `得分：${evaluation.score}/100\\n\\n` +
        `缺失点：${evaluation.missing_points.join(", ")}\\n\\n` +
        `改进答案：${evaluation.improved_answer}`
      );
    });

    addMessage("你好，我是 Devmentor。点击“开始”进入当前学习路线。");
  </script>
</body>
</html>
"""
