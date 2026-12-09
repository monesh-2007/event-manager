import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

import services
from database import get_session
from models import EventPlan
from schemas import EventOut, EventRequest, EventSummary

router = APIRouter(prefix="/api/events", tags=["events"])


@router.post("", response_model=EventSummary, status_code=202)
async def create_event(body: EventRequest, session: AsyncSession = Depends(get_session)):
    event = EventPlan(
        event_type=body.event_type, event_date=body.event_date, budget=body.budget,
        guest_count=body.guest_count, currency=body.currency, location=body.location,
        notes=body.notes, status="queued", trace=[], iterations=[],
    )
    session.add(event)
    await session.commit()
    await session.refresh(event)
    services.launch(event.id)
    return event


@router.get("", response_model=list[EventSummary])
async def list_events(limit: int = 20, session: AsyncSession = Depends(get_session)):
    limit = max(1, min(limit, 100))
    rows = await session.scalars(select(EventPlan).order_by(EventPlan.created_at.desc()).limit(limit))
    return list(rows)


@router.get("/{event_id}", response_model=EventOut)
async def get_event(event_id: uuid.UUID, session: AsyncSession = Depends(get_session)):
    event = await session.get(EventPlan, event_id)
    if event is None:
        raise HTTPException(404, "Event plan not found")
    return event
