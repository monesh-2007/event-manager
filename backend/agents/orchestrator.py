"""Stateful Mastermind -> Workhorse -> Devil's Advocate loop with a hard cap on revision cycles."""
import logging
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from typing import Any

from agents.base import AgentError
from agents.checks import budget_total, dec, enforce_budget_cap
from agents.devils_advocate import DevilsAdvocateAgent
from agents.mastermind import MastermindAgent
from agents.workhorse import WorkhorseAgent
from config import Settings
from llm.base import LLMClient
from schemas import (
    CritiqueResult,
    EventRequest,
    FinalResult,
    Issue,
    MasterPlan,
    WorkhorseOutput,
)

log = logging.getLogger("event_manager.orchestrator")

AGENT_LABELS = {"mastermind": "Mastermind", "workhorse": "Workhorse", "devils_advocate": "Devil's Advocate", "system": "Guardrail"}


@dataclass
class PipelineState:
    """Everything the UI needs to show progress; persisted after every step."""

    trace: list[dict[str, Any]] = field(default_factory=list)
    iterations: list[dict[str, Any]] = field(default_factory=list)
    master_plan: dict | None = None
    result: dict | None = None
    critique: dict | None = None
    revisions_used: int = 0
    outcome: str | None = None
    _clock: dict[str, float] = field(default_factory=dict, repr=False)

    def begin(self, agent: str, iteration: int, message: str) -> dict[str, Any]:
        step = {
            "id": f"{agent}-{iteration}-{len(self.trace)}",
            "agent": agent,
            "label": AGENT_LABELS[agent],
            "iteration": iteration,
            "status": "running",
            "message": message,
            "duration_ms": None,
            "started_at": datetime.now(timezone.utc).isoformat(),
        }
        self._clock[step["id"]] = time.monotonic()
        self.trace.append(step)
        return step

    def finish(self, step: dict[str, Any], message: str, status: str = "done") -> None:
        step["status"] = status
        step["message"] = message
        step["duration_ms"] = int((time.monotonic() - self._clock.pop(step["id"], time.monotonic())) * 1000)


ProgressCallback = Callable[[PipelineState], Awaitable[None]]


class Orchestrator:
    def __init__(self, llm: LLMClient, settings: Settings):
        self.settings = settings
        self.mastermind = MastermindAgent(llm)
        self.workhorse = WorkhorseAgent(llm)
        self.critic = DevilsAdvocateAgent(llm, settings.approval_score)

    async def run(
        self,
        req: EventRequest,
        progress: ProgressCallback | None = None,
        today: date | None = None,
    ) -> PipelineState:
        today = today or datetime.now(timezone.utc).date()
        state = PipelineState()
        max_revisions = min(self.settings.max_revisions, 2)  # hard ceiling regardless of config

        async def notify() -> None:
            if progress:
                await progress(state)

        # 1) Mastermind ---------------------------------------------------------------
        step = state.begin("mastermind", 0, "Breaking the event into tasks, constraints and milestones")
        await notify()
        try:
            plan: MasterPlan = await self.mastermind.run(req, today)
        except Exception as exc:
            state.finish(step, f"Planning failed: {exc}", "failed")
            await notify()
            raise
        state.master_plan = plan.model_dump(mode="json")
        state.finish(
            step,
            f"{len(plan.subtasks)} workstreams, {len(plan.milestones)} milestones, "
            f"{plan.buffer_percentage:g}% contingency",
        )
        await notify()

        # 2) Workhorse <-> Devil's Advocate loop (initial draft + at most 2 revisions) ---
        attempts: list[tuple[WorkhorseOutput, CritiqueResult]] = []
        feedback: CritiqueResult | None = None
        previous: WorkhorseOutput | None = None

        for iteration in range(max_revisions + 1):
            label = "Drafting schedule, budget and checklist" if iteration == 0 else (
                f"Revising to address critic feedback (cycle {iteration} of {max_revisions})"
            )
            work_step = state.begin("workhorse", iteration, label)
            await notify()
            try:
                output = await self.workhorse.run(req, plan, today, iteration, feedback, previous)
            except Exception as exc:
                state.finish(work_step, f"Drafting failed: {exc}", "failed")
                await notify()
                raise
            total = budget_total(output.budget)
            state.finish(
                work_step,
                f"{len(output.schedule)} schedule blocks, {len(output.budget)} budget lines "
                f"({total} of {dec(req.budget)}), {len(output.checklist)} tasks",
            )
            await notify()

            crit_step = state.begin("devils_advocate", iteration, "Auditing budget math, schedule conflicts and missing essentials")
            await notify()
            try:
                critique, auto = await self.critic.run(req, plan, output, today)
            except Exception as exc:
                state.finish(crit_step, f"Audit failed: {exc}", "failed")
                await notify()
                raise
            attempts.append((output, critique))
            state.iterations.append(
                {
                    "iteration": iteration,
                    "approved": critique.approved,
                    "score": critique.score,
                    "budget_total": float(total),
                    "issues": [i.model_dump(mode="json") for i in critique.issues],
                    "revision_instructions": critique.revision_instructions,
                }
            )
            blocking = sum(i.severity in ("critical", "major") for i in critique.issues)
            state.finish(
                crit_step,
                f"Approved with score {critique.score}/100" if critique.approved
                else f"Rejected: score {critique.score}/100, {blocking} blocking issue(s)",
            )
            await notify()

            if critique.approved:
                break
            feedback, previous = critique, output

        # 3) Select the final attempt and apply the hard budget guardrail ---------------
        if attempts[-1][1].approved:
            output, critique = attempts[-1]
            outcome = "approved"
        else:
            output, critique = max(
                attempts,
                key=lambda a: (budget_total(a[0].budget) <= dec(req.budget), a[1].score),
            )
            outcome = "needs_review"
        state.revisions_used = len(attempts) - 1

        guarded_budget, factor = enforce_budget_cap(output.budget, req.budget)
        if factor < 1.0:
            guard = state.begin("system", state.revisions_used, "Budget still exceeded the limit after the final revision")
            pct = round((1 - factor) * 100, 1)
            state.finish(guard, f"Scaled every budget line down by {pct}% so the total cannot exceed {dec(req.budget)}")
            critique = critique.model_copy(
                update={"issues": [*critique.issues, Issue(
                    severity="major", category="budget",
                    description=f"Line items were automatically scaled down by {pct}% to respect the budget cap.",
                    suggested_fix="Review category amounts manually.")]}
            )
            output = output.model_copy(update={"budget": guarded_budget})
            outcome = "needs_review"
            await notify()

        state.result = self._finalize(req, output, today).model_dump(mode="json")
        state.critique = critique.model_dump(mode="json")
        state.outcome = outcome
        await notify()
        return state

    @staticmethod
    def _finalize(req: EventRequest, output: WorkhorseOutput, today: date) -> FinalResult:
        schedule = sorted(output.schedule, key=lambda s: s.start_time)
        order = {"High": 0, "Medium": 1, "Low": 2}
        checklist = [
            c.model_copy(update={"due_date": req.event_date + timedelta(days=c.due_offset_days)})
            for c in output.checklist
        ]
        checklist.sort(key=lambda c: (c.due_date, order[c.priority]))
        total = budget_total(output.budget)
        return FinalResult(
            schedule=schedule,
            budget=output.budget,
            checklist=checklist,
            assumptions=output.assumptions,
            budget_total=float(total),
            budget_remaining=float(dec(req.budget) - total),
            cost_per_guest=float((total / req.guest_count).quantize(dec(0.01))),
        )
