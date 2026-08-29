"""OpenRouter LLM Adapter (OpenAI-compatible API with model routing)."""
import json
from backend.services.llm.base import BaseLLMAdapter, Message, ToolCall, LLMResponse
from backend.config import settings


class OpenRouterAdapter(BaseLLMAdapter):
    """
    Adapter for OpenRouter — a routing layer that exposes hundreds of models
    through a single OpenAI-compatible API endpoint.

    Set LLM_MODEL to any model OpenRouter supports, e.g.:
        google/gemini-2.0-flash-001
        anthropic/claude-3.5-sonnet
        meta-llama/llama-3.3-70b-instruct
    """

    OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"

    def __init__(self):
        try:
            from openai import OpenAI
            self._client = OpenAI(
                api_key  = settings.LLM_API_KEY,
                base_url = self.OPENROUTER_BASE_URL,
            )
            self._model_id = settings.get_effective_llm_model()
        except ImportError:
            raise ImportError(
                "openai is not installed. Run: pip install openai"
            )

    @property
    def provider_name(self) -> str:
        return "openrouter"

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
