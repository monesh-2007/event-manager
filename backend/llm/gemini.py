import asyncio
import logging
from typing import Any

from llm.base import LLMClient, LLMError

log = logging.getLogger("event_manager.llm")


class GeminiClient(LLMClient):
    provider = "gemini"

    def __init__(self, api_key: str, model: str, temperature: float, timeout: float):
        from google import genai  # imported lazily so other providers do not need the SDK
        from google.genai import types

        self._types = types
        self._client = genai.Client(api_key=api_key)
        self.model = model
        self.temperature = temperature
        self.timeout = timeout

    async def generate_json(self, *, agent: str, system: str, prompt: str, payload: dict[str, Any] | None = None) -> str:
        config = self._types.GenerateContentConfig(
            system_instruction=system,
            response_mime_type="application/json",
            temperature=self.temperature,
        )
        last_error: Exception | None = None
        for attempt in range(3):
            try:
                response = await asyncio.wait_for(
                    self._client.aio.models.generate_content(model=self.model, contents=prompt, config=config),
                    timeout=self.timeout,
                )
                text = (response.text or "").strip()
                if not text:
                    raise LLMError("Gemini returned an empty response")
                return text
            except asyncio.CancelledError:
                raise
            except Exception as exc:  # noqa: BLE001 - SDK raises many error types
                last_error = exc
                log.warning("Gemini call failed (%s), attempt %d/3: %s", agent, attempt + 1, exc)
                await asyncio.sleep(2 * (attempt + 1))
        raise LLMError(f"Gemini request failed after 3 attempts: {last_error}")
