import json
import logging
import re
from typing import Any, TypeVar

from pydantic import BaseModel, ValidationError

from llm.base import LLMClient
from schemas import EventRequest

log = logging.getLogger("event_manager.agents")
T = TypeVar("T", bound=BaseModel)


class AgentError(RuntimeError):
    """An agent could not produce valid output."""


def request_payload(req: EventRequest) -> dict[str, Any]:
    return {
        "event_type": req.event_type,
        "event_date": req.event_date.isoformat(),
        "budget": float(req.budget),
        "guest_count": req.guest_count,
        "currency": req.currency,
        "location": req.location,
        "notes": req.notes,
    }


def extract_json(text: str) -> Any:
    s = text.strip()
    s = re.sub(r"^```(?:json)?\s*|\s*```$", "", s, flags=re.I)
    try:
        return json.loads(s)
    except json.JSONDecodeError:
        start, end = s.find("{"), s.rfind("}")
        if start != -1 and end > start:
            return json.loads(s[start : end + 1])
        raise


def _summarise(exc: Exception) -> str:
    if isinstance(exc, ValidationError):
        return "; ".join(f"{'.'.join(str(p) for p in e['loc'])}: {e['msg']}" for e in exc.errors()[:8])
    return str(exc)[:300]


class BaseAgent:
    name = "agent"
    system_prompt = ""

    def __init__(self, llm: LLMClient):
        self.llm = llm

    async def ask(self, model_cls: type[T], prompt: str, payload: dict[str, Any], attempts: int = 2) -> T:
        """Call the LLM and validate against `model_cls`; on invalid JSON, retry once with the error."""
        schema = json.dumps(model_cls.model_json_schema())
        system = (
            f"{self.system_prompt}\n\nReturn exactly ONE JSON object and nothing else (no markdown fences, "
            f"no commentary) that validates against this JSON Schema:\n{schema}"
        )
        feedback = ""
        last = ""
        for attempt in range(1, attempts + 1):
            raw = await self.llm.generate_json(agent=self.name, system=system, prompt=prompt + feedback, payload=payload)
            try:
                return model_cls.model_validate(extract_json(raw))
            except ValueError as exc:  # JSONDecodeError and pydantic ValidationError both subclass ValueError
                last = _summarise(exc)
                log.warning("%s produced invalid output (attempt %d/%d): %s", self.name, attempt, attempts, last)
                feedback = (
                    f"\n\nYour previous response was rejected: {last}\n"
                    "Return the corrected JSON object only."
                )
        raise AgentError(f"{self.name} returned invalid JSON twice: {last}")
