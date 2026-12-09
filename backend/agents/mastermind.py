import json
from datetime import date
from decimal import Decimal

from agents.base import AgentError, BaseAgent, request_payload
from schemas import EventRequest, MasterPlan, time_to_minutes

SYSTEM = """You are the Mastermind, the planning agent in a three-agent event pipeline (Mastermind -> Workhorse -> Devil's Advocate).
Turn the client's brief into a rigorous MasterPlan that the Workhorse will execute.

Rules:
- Work in the client's currency. Never plan to spend more than the total budget.
- per_guest_food_cost_target must be realistic for the event type, guest count and location; food and drink must stay under 60% of the total budget.
- buffer_percentage is the contingency reserve (typically 8-15).
- category_allocations: target_percent per budget category (include Venue, Catering, a Contingency category and others that fit); percentages sum to 100.
- milestones: critical lead-time milestones in weeks_before_event, scaled to days_until_event. Never put milestones in the past; compress them when the event is soon.
- subtasks: 5-10 concrete workstreams (venue, catering, AV, permits, guest communications, ...), each with a short unique id.
- constraints and required_items must cover permits/licences, dietary accommodations, AV checks and contingency funds wherever relevant.
- schedule_window: the guest-facing programme start_time and end_time on the event day (24h HH:MM, same day), plus setup_minutes and teardown_minutes that must be buffered before and after it.
- Be specific to this event type; no generic filler."""


class MastermindAgent(BaseAgent):
    name = "mastermind"
    system_prompt = SYSTEM

    async def run(self, req: EventRequest, today: date) -> MasterPlan:
        payload = {
            "request": request_payload(req),
            "today": today.isoformat(),
            "days_until_event": (req.event_date - today).days,
            "event_weekday": req.event_date.strftime("%A"),
        }
        plan = await self.ask(MasterPlan, "Client brief (JSON):\n" + json.dumps(payload), payload)
        return self.normalize(plan, req)

    @staticmethod
    def normalize(plan: MasterPlan, req: EventRequest) -> MasterPlan:
        """Clamp model output to values the rest of the pipeline can rely on."""
        if not plan.subtasks or not plan.milestones:
            raise AgentError("mastermind returned an empty plan")
        # Food + drink may not eat more than 60% of the budget.
        max_food = (req.budget * Decimal("0.6") / req.guest_count).quantize(Decimal("0.01"))
        plan.per_guest_food_cost_target = float(min(Decimal(str(plan.per_guest_food_cost_target)), max_food))
        plan.buffer_percentage = min(25.0, max(3.0, plan.buffer_percentage))
        w = plan.schedule_window
        w.setup_minutes = min(w.setup_minutes, time_to_minutes(w.start_time))
        w.teardown_minutes = min(w.teardown_minutes, 1439 - time_to_minutes(w.end_time))
        return plan
