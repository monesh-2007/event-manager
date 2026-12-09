from abc import ABC, abstractmethod
from typing import Any


class LLMError(RuntimeError):
    """Raised when the model provider fails after retries."""


class LLMClient(ABC):
    """Provider-agnostic adapter. Swap models by implementing this single method."""

    provider: str = "base"
    model: str = ""

    @abstractmethod
    async def generate_json(
        self,
        *,
        agent: str,
        system: str,
        prompt: str,
        payload: dict[str, Any] | None = None,
    ) -> str:
        """Return the model's raw text, which must be a single JSON object.

        `agent` and `payload` are informational (used by the offline mock);
        real providers only need `system` and `prompt`.
        """
