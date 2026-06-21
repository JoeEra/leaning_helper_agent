import json

from devmentor.core.config import get_settings
from devmentor.llm import OpenAICompatibleChatLLM, get_chat_llm


class FakeHTTPResponse:
    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, traceback):
        return False

    def read(self) -> bytes:
        return json.dumps(
            {"choices": [{"message": {"content": "第一步，先创建文件。"}}]},
            ensure_ascii=False,
        ).encode("utf-8")


def test_get_chat_llm_prefers_deepseek(monkeypatch) -> None:
    get_settings.cache_clear()
    monkeypatch.setenv("LLM_PROVIDER", "auto")
    monkeypatch.setenv("DEEPSEEK_API_KEY", "test-key")
    monkeypatch.setenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com/v1")
    monkeypatch.setenv("DEEPSEEK_CHAT_MODEL", "deepseek-chat")

    llm = get_chat_llm()

    assert isinstance(llm, OpenAICompatibleChatLLM)
    assert llm.base_url == "https://api.deepseek.com/v1"
    assert llm.model == "deepseek-chat"
    get_settings.cache_clear()


def test_openai_compatible_chat_llm_generate(monkeypatch) -> None:
    captured = {}

    def fake_urlopen(request, timeout):
        captured["url"] = request.full_url
        captured["timeout"] = timeout
        captured["payload"] = json.loads(request.data.decode("utf-8"))
        captured["authorization"] = request.headers["Authorization"]
        return FakeHTTPResponse()

    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)
    llm = OpenAICompatibleChatLLM(
        api_key="test-key",
        base_url="https://api.deepseek.com/v1",
        model="deepseek-chat",
        timeout_seconds=3,
    )

    result = llm.generate("prompt", {"current_step": {"title": "创建示例项目结构"}})

    assert result == "第一步，先创建文件。"
    assert captured["url"] == "https://api.deepseek.com/v1/chat/completions"
    assert captured["timeout"] == 3
    assert captured["authorization"] == "Bearer test-key"
    assert captured["payload"]["model"] == "deepseek-chat"
    assert captured["payload"]["messages"][0]["role"] == "system"
