"""Pydantic v2 contracts: API payloads and the strict JSON each agent must produce."""
import re
import uuid
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from typing import Annotated, Any, Literal

from pydantic import (
    AfterValidator,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)

# --------------------------------------------------------------------------- helpers
_TIME_RE = re.compile(r"^\s*(\d{1,2})(?::(\d{2}))?(?::\d{2})?\s*([AaPp][Mm])?\s*$")


def time_to_minutes(value: str) -> int:
    m = _TIME_RE.match(value)
    if not m:
        raise ValueError(f"invalid time '{value}', expected 24h HH:MM")
    hour, minute, meridiem = int(m.group(1)), int(m.group(2) or 0), m.group(3)
    if meridiem:
        if not 1 <= hour <= 12:
            raise ValueError(f"invalid time '{value}'")
        hour = hour % 12 + (12 if meridiem.lower() == "pm" else 0)
    if hour > 23 or minute > 59:
        raise ValueError(f"invalid time '{value}', expected 00:00-23:59")
    return hour * 60 + minute


def minutes_to_time(minutes: int) -> str:
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


def _normalize_time(value: Any) -> str:
    if not isinstance(value, str):
        raise ValueError("time must be a string such as '14:30'")
    s = value.strip()
    if "T" in s:
        s = s.split("T", 1)[1]
    elif " " in s and re.search(r"\d{4}-\d{2}-\d{2}", s):
        s = s.split(" ", 1)[1]
    s = re.sub(r"(Z|[+-]\d{2}:?\d{2})$", "", s.strip())
    return minutes_to_time(time_to_minutes(s))


def _to_float(value: Any) -> Any:
    if isinstance(value, str):
        cleaned = re.sub(r"[^\d.\-]", "", value)
        if cleaned in {"", "-", "."}:
            raise ValueError(f"'{value}' is not a number")
        return float(cleaned)
    return value


def _norm_priority(value: Any) -> Any:
    if isinstance(value, str):
        t = value.strip().lower()
        if t in {"high", "critical", "urgent", "p1", "must"}:
            return "High"
        if t in {"medium", "med", "normal", "p2"}:
            return "Medium"
        if t in {"low", "optional", "p3", "nice"}:
            return "Low"
    return value


def _norm_severity(value: Any) -> Any:
    if isinstance(value, str):
        t = value.strip().lower()
        if t in {"critical", "blocker", "fatal"}:
            return "critical"
        if t in {"major", "high", "serious", "error"}:
            return "major"
        if t in {"minor", "low", "info", "warning", "medium"}:
            return "minor"
    return value


def _norm_category(value: Any) -> Any:
    if isinstance(value, str):
        t = value.strip().lower()
        if any(k in t for k in ("budget", "math", "cost", "financ")):
            return "budget"
        if any(k in t for k in ("schedul", "time", "conflict")):
            return "schedule"
        if any(k in t for k in ("missing", "essential")):
            return "missing_essentials"
        return "other"
    return value


def _clamp_score(value: Any) -> Any:
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return int(min(100, max(0, round(value))))
    return value


HHMM = Annotated[str, BeforeValidator(_normalize_time)]
Money = Annotated[
    float,
    BeforeValidator(_to_float),
    AfterValidator(lambda x: round(x, 2)),
    Field(ge=0, allow_inf_nan=False),
]
Priority = Annotated[Literal["High", "Medium", "Low"], BeforeValidator(_norm_priority)]
Severity = Annotated[Literal["critical", "major", "minor"], BeforeValidator(_norm_severity)]
IssueCategory = Annotated[
    Literal["budget", "schedule", "missing_essentials", "other"], BeforeValidator(_norm_category)
]
Score = Annotated[int, BeforeValidator(_clamp_score), Field(ge=0, le=100)]


# --------------------------------------------------------------------------- user input
class EventRequest(BaseModel):
    event_type: str = Field(min_length=2, max_length=120)
    event_date: date
    budget: Decimal = Field(gt=0, max_digits=14, decimal_places=2)
    guest_count: int = Field(ge=1, le=100_000)
    currency: str = Field("USD", pattern=r"^[A-Za-z]{3}$")
    location: str | None = Field(None, max_length=200)
    notes: str | None = Field(None, max_length=2000)

    @field_validator("event_type", "location", "notes", mode="before")
    @classmethod
    def _strip(cls, v: Any) -> Any:
        if isinstance(v, str):
            v = v.strip()
            return v or None
        return v

    @field_validator("currency")
    @classmethod
    def _upper(cls, v: str) -> str:
        return v.upper()

    @field_validator("event_date")
    @classmethod
    def _not_in_past(cls, v: date) -> date:
        # One day of tolerance so users west of UTC are not rejected on "today".
        if v < datetime.now(timezone.utc).date() - timedelta(days=1):
            raise ValueError("event date must be today or in the future")
        return v


# --------------------------------------------------------------------------- Mastermind
class CategoryAllocation(BaseModel):
    category: str
    target_percent: float = Field(ge=0, le=100)


class Milestone(BaseModel):
    name: str
    weeks_before_event: float = Field(ge=0, le=520)
    description: str = ""


class SubTask(BaseModel):
    id: str
    title: str
    description: str = ""


class ScheduleWindow(BaseModel):
    start_time: HHMM
    end_time: HHMM
    setup_minutes: int = Field(ge=0, le=720)
    teardown_minutes: int = Field(ge=0, le=720)

    @model_validator(mode="after")
    def _ordered(self) -> "ScheduleWindow":
        if time_to_minutes(self.end_time) <= time_to_minutes(self.start_time):
            raise ValueError("schedule_window.end_time must be after start_time on the same day")
        return self


class MasterPlan(BaseModel):
    event_summary: str
    per_guest_food_cost_target: Money
    buffer_percentage: float = Field(ge=0, le=50)
    category_allocations: list[CategoryAllocation] = Field(min_length=3)
    milestones: list[Milestone] = Field(min_length=2)
    subtasks: list[SubTask] = Field(min_length=3)
    constraints: list[str] = []
    required_items: list[str] = []
    schedule_window: ScheduleWindow


# --------------------------------------------------------------------------- Workhorse
class ScheduleItem(BaseModel):
    start_time: HHMM
    end_time: HHMM
    duration_minutes: int = 0
    activity: str = Field(min_length=2)
    owner: str = Field(min_length=1)

    @model_validator(mode="after")
    def _derive_duration(self) -> "ScheduleItem":
        start, end = time_to_minutes(self.start_time), time_to_minutes(self.end_time)
        if end <= start:
            raise ValueError(
                f"schedule item '{self.activity}': end_time must be after start_time "
                "(single-day schedule, 00:00-23:59)"
            )
        self.duration_minutes = end - start
        return self


class BudgetItem(BaseModel):
    category: str = Field(min_length=2)
    description: str = ""
    amount: Money
    notes: str | None = None


class ChecklistItem(BaseModel):
    task: str = Field(min_length=2)
    priority: Priority
    due_offset_days: int = Field(ge=-730, le=365, description="0 = event day, -14 = 14 days before, 2 = 2 days after")
    owner: str | None = None
    due_date: date | None = None  # filled in by the backend, never by the model


class WorkhorseOutput(BaseModel):
    schedule: list[ScheduleItem] = Field(min_length=4)
    budget: list[BudgetItem] = Field(min_length=3)
    checklist: list[ChecklistItem] = Field(min_length=5)
    assumptions: list[str] = []


class FinalResult(BaseModel):
    schedule: list[ScheduleItem]
    budget: list[BudgetItem]
    checklist: list[ChecklistItem]
    assumptions: list[str] = []
    budget_total: float
    budget_remaining: float
    cost_per_guest: float


# --------------------------------------------------------------------------- Devil's Advocate
class Issue(BaseModel):
    severity: Severity
    category: IssueCategory
    description: str = Field(min_length=3)
    suggested_fix: str | None = None


class CritiqueResult(BaseModel):
    approved: bool
    score: Score
    issues: list[Issue] = []
    revision_instructions: str = ""


# --------------------------------------------------------------------------- API responses
class EventSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    status: str
    outcome: str | None = None
    event_type: str
    event_date: date
    budget: float
    guest_count: int
    currency: str
    created_at: datetime


class EventOut(EventSummary):
    location: str | None = None
    notes: str | None = None
    revisions_used: int = 0
    llm_provider: str | None = None
    error: str | None = None
    master_plan: dict | None = None
    result: dict | None = None
    critique: dict | None = None
    iterations: list[dict] | None = None
    trace: list[dict] | None = None
