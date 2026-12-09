import json
import logging
from datetime import date

from agents.base import AgentError, BaseAgent, request_payload
from agents.checks import run_checks
from schemas import CritiqueResult, EventRequest, Issue, MasterPlan, WorkhorseOutput

log = logging.getLogger("event_manager.agents")

SYSTEM = """You are the Devil's Advocate, the critic and validator in a three-agent event pipeline (Mastermind -> Workhorse -> Devil's Advocate).
Audit the Workhorse output against the brief and the MasterPlan. Be adversarial but fair; do not invent problems.

Audit for:
1. Math/budget errors: do the line items sum to more than the total budget? Is catering realistic for the guest count and the per-guest target?
2. Schedule conflicts: overlapping times for one owner, missing setup or teardown buffers, unrealistic transitions, an event that runs at odd hours for its type.
3. Missing essentials: permits/licences, contingency funds, AV checks, dietary accommodations, accessibility, safety, and tasks whose due dates are already in the past.

You are also given automated_findings computed by deterministic code. They are correct: include them in your issues and do not contradict them.

Scoring: 100 is flawless. Subtract ~25 per critical issue, ~12 per major, ~4 per minor. approved is true only if there are no critical or major issues and score >= approval_score.
revision_instructions must be concrete, imperative and complete enough for the Workhorse to fix every issue in one pass (leave it empty when approved)."""


class DevilsAdvocateAgent(BaseAgent):
    name = "devils_advocate"
    system_prompt = SYSTEM

    def __init__(self, llm, approval_score: int):
        super().__init__(llm)
        self.approval_score = approval_score

    async def run(
        self, req: EventRequest, plan: MasterPlan, output: WorkhorseOutput, today: date
    ) -> tuple[CritiqueResult, list[Issue]]:
        auto = run_checks(
            budget=req.budget,
            guest_count=req.guest_count,
            plan=plan,
            output=output,
            event_date=req.event_date,
            today=today,
        )
        payload = {
            "request": request_payload(req),
            "plan": plan.model_dump(mode="json"),
            "workhorse_output": output.model_dump(mode="json"),
            "automated_findings": [i.model_dump(mode="json") for i in auto],
            "approval_score": self.approval_score,
            "days_until_event": (req.event_date - today).days,
        }
        try:
            llm_critique = await self.ask(CritiqueResult, "Audit this (JSON):\n" + json.dumps(payload), payload)
        except AgentError as exc:
            log.warning("Critic LLM unavailable, using automated checks only: %s", exc)
            llm_critique = None
        return self._merge(llm_critique, auto), auto

    def _merge(self, llm: CritiqueResult | None, auto: list[Issue]) -> CritiqueResult:
        issues = list(auto)
        seen = {i.description.strip().lower() for i in auto}
        if llm is not None:
            for issue in llm.issues:
                if issue.description.strip().lower() not in seen:
                    issues.append(issue)
                    seen.add(issue.description.strip().lower())
        else:
            issues.append(Issue(severity="minor", category="other",
                                description="The AI critic was unavailable; only automated checks were applied."))

        crit = sum(i.severity == "critical" for i in issues)
        major = sum(i.severity == "major" for i in issues)
        minor = sum(i.severity == "minor" for i in issues)
        ceiling = max(0, 100 - 25 * crit - 12 * major - 4 * minor)
        score = min(llm.score, ceiling) if llm is not None else ceiling
        approved = crit == 0 and major == 0 and score >= self.approval_score and (llm is None or llm.approved)

        instructions = ""
        if not approved:
            fixes = [f"- [{i.severity}] {i.description} Fix: {i.suggested_fix}" if i.suggested_fix
                     else f"- [{i.severity}] {i.description}" for i in issues if i.severity != "minor"]
            parts = [llm.revision_instructions.strip()] if llm and llm.revision_instructions.strip() else []
            if fixes:
                parts.append("Mandatory fixes:\n" + "\n".join(fixes))
            instructions = "\n\n".join(parts) or "Address the listed issues and raise the overall quality."
        return CritiqueResult(approved=approved, score=score, issues=issues, revision_instructions=instructions)
