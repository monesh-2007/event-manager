import json
from datetime import date

from agents.base import BaseAgent, request_payload
from schemas import CritiqueResult, EventRequest, MasterPlan, WorkhorseOutput

SYSTEM = """You are the Workhorse, the execution agent in a three-agent event pipeline (Mastermind -> Workhorse -> Devil's Advocate).
Using the MasterPlan, produce the complete operating plan.

schedule: the event-day timeline, sorted by start_time, with start_time and end_time as 24h "HH:MM" on the SAME day (end after start, nothing past 23:59), the activity and the owner/role.
 - Begin with setup/load-in blocks (venue access, AV and sound check, catering setup, final walkthrough) sized to schedule_window.setup_minutes, then the guest-facing programme, then teardown/handover sized to teardown_minutes.
 - The same owner must never be in two places at once. Leave realistic transition time between blocks.
budget: categorised line items in the client's currency. The EXACT sum of all amounts must NOT exceed the total budget; aim for 95-100% of it.
 - Follow the MasterPlan category allocations and per-guest food target (catering ~ per_guest_food_cost_target x guest_count).
 - Always include a Contingency line of about buffer_percentage, and lines that cover permits/licences/insurance.
 - Add each line's amount to a running total before you answer and fix it if it is over budget.
checklist: prioritised tasks (High, Medium, Low). due_offset_days is relative to the event date (0 = event day, -14 = 14 days before, 2 = two days after). Never use an offset earlier than -days_until_event.
 - Include permits/licences, dietary-needs collection, AV check, vendor confirmations and post-event follow-up.
assumptions: short list of assumptions you made.

When critic feedback is provided you are on a revision: fix EVERY listed issue, keep what already worked, and re-verify the budget sum."""


class WorkhorseAgent(BaseAgent):
    name = "workhorse"
    system_prompt = SYSTEM

    async def run(
        self,
        req: EventRequest,
        plan: MasterPlan,
        today: date,
        iteration: int,
        feedback: CritiqueResult | None = None,
        previous: WorkhorseOutput | None = None,
    ) -> WorkhorseOutput:
        payload: dict = {
            "request": request_payload(req),
            "plan": plan.model_dump(mode="json"),
            "today": today.isoformat(),
            "days_until_event": (req.event_date - today).days,
            "iteration": iteration,
            "feedback": feedback.model_dump(mode="json") if feedback else None,
            "previous_output": previous.model_dump(mode="json") if previous else None,
        }
        heading = "Revision requested. " if feedback else ""
        return await self.ask(WorkhorseOutput, f"{heading}Inputs (JSON):\n" + json.dumps(payload), payload)
