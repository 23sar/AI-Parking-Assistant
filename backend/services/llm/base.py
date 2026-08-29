"""
Abstract LLM Provider Interface.

All adapters implement this protocol. The rest of the application
talks only to this interface — never to provider-specific classes.
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any


@dataclass
class Message:
    role:    str   # "system" | "user" | "assistant" | "tool"
    content: str


@dataclass
class ToolCall:
    id:        str
    name:      str
    arguments: dict[str, Any]


@dataclass
class LLMResponse:
    content:    str
    tool_calls: list[ToolCall]
    raw:        Any   # provider-specific raw response, for debugging


class BaseLLMAdapter(ABC):
    """
    Abstract base for LLM providers.

    Subclasses must implement `chat()`. The rest of the application
    uses only the methods defined here.
    """

    @abstractmethod
    def chat(
        self,
        messages:     list[Message],
        tools:        list[dict] | None = None,
        tool_choice:  str = "auto",
    ) -> LLMResponse:
        """
        Send a conversation to the LLM and return its response.

        Parameters
        ----------
        messages    : conversation history (system + user + assistant turns)
        tools       : list of tool/function definitions (OpenAI-compatible schema)
        tool_choice : "auto" | "none" | specific tool name

        Returns
        -------
        LLMResponse with content and/or tool_calls populated.
        """

    @property
    @abstractmethod
    def provider_name(self) -> str:
        """Human-readable provider name for logging."""

    @property
    @abstractmethod
    def model_name(self) -> str:
        """Model identifier being used."""
