"""
LLM Provider Factory.

Usage:
    from backend.services.llm.factory import get_llm
    llm = get_llm()          # reads LLM_PROVIDER from env
    llm = get_llm("groq")    # explicit override
"""
from backend.services.llm.base import BaseLLMAdapter
from backend.config import settings


def get_llm(provider: str | None = None) -> BaseLLMAdapter:
    """
    Instantiate and return the appropriate LLM adapter.

    Parameters
    ----------
    provider : str | None
        One of "gemini", "groq", "openrouter".
        Defaults to settings.LLM_PROVIDER (from LLM_PROVIDER env var).

    Raises
    ------
    ValueError if provider string is unknown.
    ImportError if required SDK package is not installed.
    """
    p = (provider or settings.LLM_PROVIDER).lower()

    if p == "gemini":
        from backend.services.llm.gemini_adapter import GeminiAdapter
        return GeminiAdapter()
    elif p == "groq":
        from backend.services.llm.groq_adapter import GroqAdapter
        return GroqAdapter()
    elif p == "openrouter":
        from backend.services.llm.openrouter_adapter import OpenRouterAdapter
        return OpenRouterAdapter()
    else:
        raise ValueError(
            f"Unknown LLM provider '{p}'. "
            f"Supported: gemini, groq, openrouter"
        )
