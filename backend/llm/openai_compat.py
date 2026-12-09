import asyncio
import logging
from typing import Any

import httpx

from llm.base import LLMClient, LLMError

log = logging.getLogger("event_manager.llm")


class OpenAICompatClient(LLMClient):
    """Any OpenAI-compatible /chat/completions endpoint (OpenAI, Groq, Together, Ollama, ...)."""

    provider = "openai"

    def __init__(self, api_key: str, model: str, base_url: str, temperature: float, timeout: float):
        self.api_key = api_key
        self.model = model
        self.base_url = base_url.rstrip("/")
        self.temperature = temperature
        self.timeout = timeout
        self._json_mode = True

    async def generate_json(self, *, agent: str, system: str, prompt: str, payload: dict[str, Any] | None = None) -> str:
        last_error: str = ""
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            for attempt in range(3):
                body: dict[str, Any] = {
                    "model": self.model,
                    "temperature": self.temperature,
                    "messages": [
                        {"role": "system", "content": system},
                        {"role": "user", "content": prompt},
                    ],
                }
                if self._json_mode:
                    body["response_format"] = {"type": "json_object"}
                try:
                    resp = await client.post(
                        f"{self.base_url}/chat/completions",
                        headers={"Authorization": f"Bearer {self.api_key}"},
                        json=body,
                    )
                    if resp.status_code == 400 and self._json_mode and "response_format" in resp.text:
                        self._json_mode = False  # provider has no JSON mode; rely on the prompt
                        continue
                    if resp.status_code in {429, 500, 502, 503, 504}:
                        last_error = f"HTTP {resp.status_code}"
                    elif resp.status_code >= 400:
                        raise LLMError(f"LLM provider returned HTTP {resp.status_code}: {resp.text[:300]}")
                    else:
                        content = resp.json()["choices"][0]["message"]["content"]
                        if not content or not content.strip():
                            raise LLMError("LLM returned an empty response")
                        return content
                except (httpx.TimeoutException, httpx.TransportError) as exc:
                    last_error = f"{exc.__class__.__name__}: {exc}"
                except (KeyError, IndexError, ValueError) as exc:
                    raise LLMError(f"Unexpected response shape from LLM provider: {exc}") from exc
                log.warning("LLM call failed (%s), attempt %d/3: %s", agent, attempt + 1, last_error)
                await asyncio.sleep(2 * (attempt + 1))
        raise LLMError(f"LLM request failed after 3 attempts: {last_error}")
