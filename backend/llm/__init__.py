from functools import lru_cache

from config import get_settings
from llm.base import LLMClient, LLMError

__all__ = ["LLMClient", "LLMError", "get_llm"]


@lru_cache
def get_llm() -> LLMClient:
    s = get_settings()
    provider = s.effective_provider
    if provider == "gemini":
        from llm.gemini import GeminiClient

        return GeminiClient(s.llm_api_key, s.effective_model, s.llm_temperature, s.llm_timeout_seconds)
    if provider == "openai":
        from llm.openai_compat import OpenAICompatClient

        return OpenAICompatClient(
            s.llm_api_key, s.effective_model, s.llm_base_url, s.llm_temperature, s.llm_timeout_seconds
        )
    from llm.mock import MockLLM

    return MockLLM()
