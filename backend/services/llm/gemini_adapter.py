"""Gemini LLM Adapter."""
import json
from backend.services.llm.base import BaseLLMAdapter, Message, ToolCall, LLMResponse
from backend.config import settings


class GeminiAdapter(BaseLLMAdapter):
    """
    Adapter for Google Gemini API using the google-genai SDK.
    Uses the Gemini-native function-calling format internally,
    but exposes the OpenAI-compatible tool schema expected by the application.
    """

    def __init__(self):
        try:
            import google.generativeai as genai
            genai.configure(api_key=settings.LLM_API_KEY)
            model_id = settings.get_effective_llm_model()
            self._client = genai.GenerativeModel(model_id)
            self._model_id = model_id
        except ImportError:
            raise ImportError(
                "google-generativeai is not installed. "
                "Run: pip install google-generativeai"
            )

    @property
    def provider_name(self) -> str:
        return "gemini"

    @property
    def model_name(self) -> str:
        return self._model_id

    def _convert_tools(self, tools: list[dict]) -> list:
        """Convert OpenAI-compatible tool schema to Gemini function declarations."""
        import google.generativeai.types as genai_types
        declarations = []
        for tool in tools:
            fn = tool.get("function", tool)
            declarations.append(
                genai_types.FunctionDeclaration(
                    name        = fn["name"],
                    description = fn.get("description", ""),
                    parameters  = fn.get("parameters", {}),
                )
            )
        return [genai_types.Tool(function_declarations=declarations)]

    def chat(self, messages, tools=None, tool_choice="auto") -> LLMResponse:
        gemini_tools = self._convert_tools(tools) if tools else None

        # Build Gemini message history
        history = []
        system_prompt = ""
        for msg in messages:
            if msg.role == "system":
                system_prompt = msg.content
            elif msg.role in ("user", "assistant"):
                history.append({
                    "role":  "user" if msg.role == "user" else "model",
                    "parts": [msg.content],
                })

        # Prepend system prompt to first user message if present
        if system_prompt and history:
            history[0]["parts"].insert(0, f"[SYSTEM]\n{system_prompt}\n[/SYSTEM]\n\n")

        chat_session = self._client.start_chat(history=history[:-1])
        last_msg = history[-1]["parts"][0] if history else ""
        response = chat_session.send_message(
            last_msg,
            generation_config={"max_output_tokens": settings.LLM_MAX_TOKENS,
                                "temperature": settings.LLM_TEMPERATURE},
            tools=gemini_tools,
        )

        content    = ""
        tool_calls = []
        for part in response.parts:
            if hasattr(part, "text"):
                content += part.text
            elif hasattr(part, "function_call"):
                fc = part.function_call
                tool_calls.append(ToolCall(
                    id        = fc.name,
                    name      = fc.name,
                    arguments = dict(fc.args),
                ))

        return LLMResponse(content=content, tool_calls=tool_calls, raw=response)
