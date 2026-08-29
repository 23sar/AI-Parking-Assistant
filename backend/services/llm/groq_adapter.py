"""Groq LLM Adapter (uses OpenAI-compatible API)."""
import json
from backend.services.llm.base import BaseLLMAdapter, Message, ToolCall, LLMResponse
from backend.config import settings


class GroqAdapter(BaseLLMAdapter):
    """
    Adapter for Groq's OpenAI-compatible API.
    Groq supports function calling with the standard OpenAI tool schema.
    """

    def __init__(self):
        try:
            from groq import Groq
            self._client = Groq(api_key=settings.LLM_API_KEY)
            self._model_id = settings.get_effective_llm_model()
        except ImportError:
            raise ImportError(
                "groq is not installed. Run: pip install groq"
            )

    @property
    def provider_name(self) -> str:
        return "groq"

    @property
    def model_name(self) -> str:
        return self._model_id

    def chat(self, messages, tools=None, tool_choice="auto") -> LLMResponse:
        msgs = [{"role": m.role, "content": m.content} for m in messages]

        kwargs = {
            "model":       self._model_id,
            "messages":    msgs,
            "max_tokens":  settings.LLM_MAX_TOKENS,
            "temperature": settings.LLM_TEMPERATURE,
        }
        if tools:
            kwargs["tools"]       = tools
            kwargs["tool_choice"] = tool_choice

        response = self._client.chat.completions.create(**kwargs)
        msg = response.choices[0].message

        content    = msg.content or ""
        tool_calls = []
        if msg.tool_calls:
            for tc in msg.tool_calls:
                tool_calls.append(ToolCall(
                    id        = tc.id,
                    name      = tc.function.name,
                    arguments = json.loads(tc.function.arguments),
                ))

        return LLMResponse(content=content, tool_calls=tool_calls, raw=response)
