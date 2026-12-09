"""Offline demo agents (no API key needed).

The first Workhorse draft is deliberately flawed (8% over budget, no permits) so the
Devil's Advocate rejection and revision loop are visible end to end. Real providers
never go through this file.
"""
import asyncio
import json
import math
from typing import Any

from llm.base import LLMClient, LLMError
from schemas import minutes_to_time, time_to_minutes

WEIGHTS = [
    ("Venue", 0.27), ("Catering", 0.38), ("Decor", 0.09), ("AV", 0.08),
    ("Entertainment", 0.09), ("Staffing & Security", 0.05),
    ("Permits & Insurance", 0.02), ("Invitations & Misc", 0.02),
]


def _floor_cents(x: float) -> float:
    return math.floor(x * 100 + 1e-9) / 100


class MockLLM(LLMClient):
    provider = "mock"
    model = "mock"

    async def generate_json(self, *, agent: str, system: str, prompt: str, payload: dict[str, Any] | None = None) -> str:
        await asyncio.sleep(0.6)  # make the progress UI observable in demo mode
        payload = payload or {}
        handlers = {"mastermind": self._plan, "workhorse": self._execute, "devils_advocate": self._critique}
        if agent not in handlers:
            raise LLMError(f"mock has no handler for agent '{agent}'")
        return json.dumps(handlers[agent](payload))

    # ------------------------------------------------------------------ agents
    def _plan(self, p: dict) -> dict:
        req, buffer = p["request"], 10.0
        budget, guests = float(req["budget"]), int(req["guest_count"])
        days = max(p["days_until_event"], 0)
        weeks = max(days / 7, 0.5)
        return {
            "event_summary": f"{req['event_type']} for {guests} guests on {req['event_date']}"
            + (f" in {req['location']}" if req.get("location") else ""),
            "per_guest_food_cost_target": round(budget * 0.38 / guests, 2),
            "buffer_percentage": buffer,
            "category_allocations": [
                {"category": c, "target_percent": round(w * (100 - buffer), 1)} for c, w in WEIGHTS
            ] + [{"category": "Contingency", "target_percent": buffer}],
            "milestones": [
                {"name": "Lock venue and date", "weeks_before_event": round(weeks, 1), "description": "Sign the venue contract."},
                {"name": "Book caterer and vendors", "weeks_before_event": round(weeks * 0.6, 1), "description": "Confirm menu, AV and entertainment."},
                {"name": "Final headcount", "weeks_before_event": 1, "description": "Freeze guest count and dietary needs."},
            ],
            "subtasks": [
                {"id": "venue", "title": "Venue & permits", "description": "Secure the venue, local permits and insurance."},
                {"id": "catering", "title": "Catering", "description": "Menu, dietary needs and service staff."},
                {"id": "av", "title": "AV & entertainment", "description": "Sound, lighting and programme."},
                {"id": "guests", "title": "Guest communications", "description": "Invitations, RSVPs and reminders."},
                {"id": "ops", "title": "Event-day operations", "description": "Run sheet, staffing and teardown."},
            ],
            "constraints": ["Total spend must not exceed the budget", "Food and drink under 60% of budget"],
            "required_items": ["Venue and local permits", "Contingency fund", "AV and sound check", "Dietary accommodations"],
            "schedule_window": {"start_time": "17:00", "end_time": "22:00", "setup_minutes": 180, "teardown_minutes": 60},
        }

    def _execute(self, p: dict) -> dict:
        req, plan = p["request"], p["plan"]
        flawed = p.get("iteration", 0) == 0 and not p.get("feedback")
        budget, guests, days = float(req["budget"]), int(req["guest_count"]), max(p["days_until_event"], 0)
        w = plan["schedule_window"]
        S, E = time_to_minutes(w["start_time"]), time_to_minutes(w["end_time"])
        setup, tear = w["setup_minutes"], w["teardown_minutes"]

        def blk(a: int, b: int, activity: str, owner: str) -> dict:
            return {"start_time": minutes_to_time(a), "end_time": minutes_to_time(b), "activity": activity, "owner": owner}

        s1, s2, s3 = S - setup, S - int(setup * 0.5), S - int(setup * 0.33)
        s4 = S - int(setup * 0.17)
        span = E - S
        cut = [S + int(span * f) for f in (0.15, 0.25, 0.55, 0.9)]
        schedule = [
            blk(s1, s2, "Venue load-in and decor setup", "Decor Team"),
            blk(s2, s3, "AV and sound check", "AV Technician"),
            blk(s3, s4, "Catering setup and dietary-label check", "Catering Lead"),
            blk(s4, S, "Staff briefing and final walkthrough", "Event Coordinator"),
            blk(S, cut[0], "Guest arrival and registration", "Host Team"),
            blk(cut[0], cut[1], "Welcome and opening remarks", "Master of Ceremonies"),
            blk(cut[1], cut[2], "Main meal service", "Catering Lead"),
            blk(cut[2], cut[3], "Main programme and entertainment", "Entertainment Lead"),
            blk(cut[3], E, "Closing remarks and guest farewell", "Master of Ceremonies"),
            blk(E, E + tear, "Teardown, vendor checkout and venue handover", "Event Coordinator"),
        ]

        factor = 1.08 if flawed else 1.0
        buffer = plan["buffer_percentage"]
        budget_items = [
            {"category": c, "description": f"{c} for {guests} guests" if c == "Catering" else c,
             "amount": _floor_cents(budget * w_ * (1 - buffer / 100) * factor)}
            for c, w_ in WEIGHTS if not (flawed and c == "Permits & Insurance")
        ]
        budget_items.append({"category": "Contingency", "description": "Unforeseen costs reserve",
                             "amount": _floor_cents(budget * buffer / 100 * factor)})

        def off(x: int) -> int:
            return max(x, -days) if x < 0 else x

        checklist = [
            {"task": "Confirm venue and sign contract", "priority": "High", "due_offset_days": off(-90), "owner": "Client"},
            {"task": "Apply for permits and event insurance", "priority": "High", "due_offset_days": off(-60), "owner": "Event Coordinator"},
            {"task": "Book caterer and finalise menu including dietary needs", "priority": "High", "due_offset_days": off(-45), "owner": "Catering Lead"},
            {"task": "Book AV and entertainment vendors", "priority": "Medium", "due_offset_days": off(-45), "owner": "Event Coordinator"},
            {"task": "Send invitations and track RSVPs", "priority": "Medium", "due_offset_days": off(-35), "owner": "Host Team"},
            {"task": "Freeze guest count and seating plan", "priority": "High", "due_offset_days": off(-7), "owner": "Event Coordinator"},
            {"task": "Confirm arrival times with every vendor", "priority": "Medium", "due_offset_days": off(-3), "owner": "Event Coordinator"},
            {"task": "Run AV and sound check on site", "priority": "High", "due_offset_days": 0, "owner": "AV Technician"},
            {"task": "Send thank-you notes and collect feedback", "priority": "Low", "due_offset_days": 2, "owner": "Host Team"},
        ]
        if flawed:
            checklist = [c for c in checklist if "permits" not in c["task"].lower()]
        return {"schedule": schedule, "budget": budget_items, "checklist": checklist,
                "assumptions": ["Demo mode: templated plan, not generated by a language model."]}

    def _critique(self, p: dict) -> dict:
        issues = p.get("automated_findings", [])
        crit = sum(i["severity"] == "critical" for i in issues)
        major = sum(i["severity"] == "major" for i in issues)
        minor = sum(i["severity"] == "minor" for i in issues)
        fixes = [i.get("suggested_fix") for i in issues if i["severity"] != "minor" and i.get("suggested_fix")]
        approved = crit == 0 and major == 0
        return {
            "approved": approved,
            "score": max(0, 100 - 25 * crit - 12 * major - 4 * minor),
            "issues": issues,
            "revision_instructions": "" if approved else " ".join(fixes),
        }
