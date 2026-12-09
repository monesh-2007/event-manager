import asyncio
import os
import tempfile
import time
from datetime import date, timedelta
from decimal import Decimal

os.environ.setdefault("DATABASE_URL", f"sqlite+aiosqlite:///{tempfile.mkdtemp()}/test.db")
os.environ["LLM_PROVIDER"] = "mock"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from agents.checks import budget_total, enforce_budget_cap, run_checks  # noqa: E402
from agents.orchestrator import Orchestrator  # noqa: E402
from config import get_settings  # noqa: E402
from llm.base import LLMClient  # noqa: E402
from llm.mock import MockLLM  # noqa: E402
from schemas import BudgetItem, EventRequest  # noqa: E402

TODAY = date.today()


def make_req(**kw) -> EventRequest:
    base = dict(event_type="Wedding reception", event_date=TODAY + timedelta(days=60),
                budget=Decimal("20000"), guest_count=120)
    base.update(kw)
    return EventRequest(**base)


def test_mock_pipeline_rejects_flawed_draft_then_approves():
    state = asyncio.run(Orchestrator(MockLLM(), get_settings()).run(make_req()))
    assert state.outcome == "approved"
    assert state.revisions_used == 1
    assert state.iterations[0]["approved"] is False
    assert state.result["budget_total"] <= 20000
    assert all(c["due_date"] for c in state.result["checklist"])


def test_short_lead_time_has_no_overdue_tasks():
    req = make_req(event_date=TODAY + timedelta(days=10))
    state = asyncio.run(Orchestrator(MockLLM(), get_settings()).run(req))
    assert state.outcome == "approved"
    assert all(date.fromisoformat(c["due_date"]) >= TODAY for c in state.result["checklist"])


class StubbornLLM(MockLLM):
    """Workhorse never fixes its over-budget draft: the loop must stop after 2 revisions and cap the budget."""

    async def generate_json(self, *, agent, system, prompt, payload=None):
        if agent == "workhorse" and payload:
            payload = {**payload, "iteration": 0, "feedback": None}
        return await super().generate_json(agent=agent, system=system, prompt=prompt, payload=payload)


def test_revision_cap_and_budget_guardrail():
    calls = {"workhorse": 0}

    class Counting(StubbornLLM):
        async def generate_json(self, *, agent, **kw):
            calls["workhorse"] += agent == "workhorse"
            return await super().generate_json(agent=agent, **kw)

    state = asyncio.run(Orchestrator(Counting(), get_settings()).run(make_req()))
    assert calls["workhorse"] == 3  # initial draft + exactly 2 revisions
    assert state.revisions_used == 2
    assert state.outcome == "needs_review"
    assert state.result["budget_total"] <= 20000
    assert any(s["agent"] == "system" for s in state.trace)


class GarbageLLM(LLMClient):
    provider = "garbage"

    async def generate_json(self, **kw):
        return "not json at all"


def test_invalid_json_fails_cleanly():
    from agents.base import AgentError

    with pytest.raises(AgentError):
        asyncio.run(Orchestrator(GarbageLLM(), get_settings()).run(make_req()))


def test_budget_cap_never_exceeds():
    items = [BudgetItem(category="AA", amount=333.33), BudgetItem(category="BB", amount=666.67),
             BudgetItem(category="CC", amount=0.01)]
    capped, factor = enforce_budget_cap(items, Decimal("500"))
    assert factor < 1 and budget_total(capped) <= Decimal("500")


def test_request_validation():
    with pytest.raises(ValueError):
        make_req(event_date=TODAY - timedelta(days=5))
    with pytest.raises(ValueError):
        make_req(budget=Decimal("-1"))
    with pytest.raises(ValueError):
        make_req(guest_count=0)


def test_api_end_to_end():
    from main import app

    with TestClient(app) as client:
        assert client.get("/api/health").json()["demo_mode"] is True
        bad = client.post("/api/events", json={"event_type": "x", "event_date": "2020-01-01", "budget": 0, "guest_count": 0})
        assert bad.status_code == 422
        r = client.post("/api/events", json={
            "event_type": "Product launch", "event_date": str(TODAY + timedelta(days=45)),
            "budget": 15000, "guest_count": 80, "currency": "inr", "location": "Bengaluru"})
        assert r.status_code == 202
        eid = r.json()["id"]
        for _ in range(100):
            data = client.get(f"/api/events/{eid}").json()
            if data["status"] in {"completed", "failed"}:
                break
            time.sleep(0.3)
        assert data["status"] == "completed", data.get("error")
        assert data["outcome"] == "approved" and data["currency"] == "INR"
        assert data["result"]["budget_total"] <= 15000
        assert len(data["trace"]) >= 5 and len(data["iterations"]) == 2
        assert client.get("/api/events").json()[0]["id"] == eid
        assert client.get("/api/events/00000000-0000-0000-0000-000000000000").status_code == 404
