"""OpenAI-compatible chat LLM adapters."""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from typing import Any

from devmentor.core.config import get_settings


class LLMError(RuntimeError):
    """Raised when an LLM provider request fails."""


class OpenAICompatibleChatLLM:
    """Small chat-completions client compatible with DeepSeek and OpenAI-style APIs."""

    def __init__(
        self,
        api_key: str,
        base_url: str,
        model: str,
        timeout_seconds: float = 30.0,
    ) -> None:
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.timeout_seconds = timeout_seconds

    def generate(self, prompt: str, variables: dict[str, Any]) -> str:
        """Generate text from a system prompt and structured variables."""
        payload = {
            "model": self.model,
            "temperature": 0.3,
            "messages": [
                {
                    "role": "system",
                    "content": (
                        "你是 Devmentor 的中文学习教练。回答要灵活、具体、可执行；"
                        "区分概念解释和编码操作；不要一次性替用户写完整答案。"
                    ),
                },
                {
                    "role": "user",
                    "content": self._build_user_message(prompt=prompt, variables=variables),
                },
            ],
        }
        request = urllib.request.Request(
            url=f"{self.base_url}/chat/completions",
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=self.timeout_seconds) as response:
                response_body = response.read().decode("utf-8")
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")
            raise LLMError(f"LLM HTTP {exc.code}: {detail}") from exc
        except urllib.error.URLError as exc:
            raise LLMError(f"LLM request failed: {exc.reason}") from exc

        data = json.loads(response_body)
        choices = data.get("choices") or []
        if not choices:
            raise LLMError("LLM response did not include choices")
        message = choices[0].get("message") or {}
        return str(message.get("content") or "").strip()

    def _build_user_message(self, prompt: str, variables: dict[str, Any]) -> str:
        return (
            f"{prompt.strip()}\n\n"
            "请根据下面 JSON 上下文回答。优先回答用户当前问题，并结合当前 step 给出下一步动作。\n"
            f"{json.dumps(variables, ensure_ascii=False, indent=2, default=str)}"
        )


def get_chat_llm() -> OpenAICompatibleChatLLM | None:
    """Return a configured chat LLM, preferring DeepSeek when available."""
    settings = get_settings()
    provider = settings.llm_provider.lower()

    deepseek_key = settings.deepseek_api_key or os.getenv("DEEPSEEK_API_KEY")
    openai_key = settings.openai_api_key or os.getenv("OPENAI_API_KEY")

    if provider in {"auto", "deepseek"} and deepseek_key:
        return OpenAICompatibleChatLLM(
            api_key=deepseek_key,
            base_url=settings.deepseek_base_url,
            model=settings.deepseek_chat_model,
            timeout_seconds=settings.llm_timeout_seconds,
        )
    if provider in {"auto", "openai"} and openai_key:
        return OpenAICompatibleChatLLM(
            api_key=openai_key,
            base_url=settings.openai_base_url,
            model=settings.openai_chat_model,
            timeout_seconds=settings.llm_timeout_seconds,
        )
    return None
