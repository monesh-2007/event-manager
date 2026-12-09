"""Background execution of pipelines; state is persisted after every agent step."""
import asyncio
import logging
import uuid

from sqlalchemy import update

from agents.orchestrator import Orchestrator, PipelineState
from config import get_settings
from database import SessionLocal
from llm import get_llm
from models import EventPlan
from schemas import EventRequest

log = logging.getLogger("event_manager.runner")

_tasks: set[asyncio.Task] = set()
_semaphore: asyncio.Semaphore | None = None


def _sem() -> asyncio.Semaphore:
    global _semaphore
    if _semaphore is None:
        _semaphore = asyncio.Semaphore(get_settings().max_concurrent_pipelines)
    return _semaphore


def launch(event_id: uuid.UUID) -> None:
    task = asyncio.create_task(_run(event_id), name=f"pipeline-{event_id}")
    _tasks.add(task)  # keep a strong reference so the task is not garbage collected
    task.add_done_callback(_tasks.discard)


async def mark_stale_runs_failed() -> None:
    async with SessionLocal() as session:
        await session.execute(
            update(EventPlan)
            .where(EventPlan.status.in_(["queued", "running"]))
            .values(status="failed", error="The server restarted while this plan was being generated. Please run it again.")
        )
        await session.commit()


async def cancel_running() -> None:
    for task in list(_tasks):
        task.cancel()
    await asyncio.gather(*_tasks, return_exceptions=True)


def _friendly_error(exc: Exception) -> str:
    name = exc.__class__.__name__
    if name in {"AgentError", "LLMError"}:
        return str(exc)[:500]
    return f"Unexpected error ({name}). Check the server logs."


async def _run(event_id: uuid.UUID) -> None:
    settings = get_settings()
    async with _sem():
        async with SessionLocal() as session:
            event = await session.get(EventPlan, event_id)
            if event is None:
                return
            try:
                llm = get_llm()
                event.status = "running"
                event.llm_provider = llm.provider
                await session.commit()

                req = EventRequest.model_construct(  # already validated at intake
                    event_type=event.event_type, event_date=event.event_date, budget=event.budget,
                    guest_count=event.guest_count, currency=event.currency,
                    location=event.location, notes=event.notes,
                )

                async def persist(state: PipelineState) -> None:
                    event.trace = [dict(s) for s in state.trace]
                    event.iterations = list(state.iterations)
                    event.master_plan = state.master_plan
                    event.revisions_used = state.revisions_used
                    if state.result is not None:
                        event.result, event.critique, event.outcome = state.result, state.critique, state.outcome
                    await session.commit()

                final = await Orchestrator(llm, settings).run(req, persist)
                event.status = "completed"
                event.outcome = final.outcome
                await session.commit()
            except asyncio.CancelledError:
                await session.rollback()
                raise
            except Exception as exc:  # noqa: BLE001
                log.exception("Pipeline %s failed", event_id)
                await session.rollback()
                event.status = "failed"
                event.error = _friendly_error(exc)
                await session.commit()
