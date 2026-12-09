"""Deterministic audit. The LLM critic can miss arithmetic; this code cannot."""
import re
from collections import defaultdict
from datetime import date, timedelta
from decimal import ROUND_DOWN, Decimal

from schemas import BudgetItem, Issue, MasterPlan, WorkhorseOutput, time_to_minutes

CENT = Decimal("0.01")

_CATERING = re.compile(r"cater|food|beverage|drink|meal|dining|\bbar\b", re.I)
_CONTINGENCY = re.compile(r"contingen|buffer|reserve", re.I)
_SETUP = re.compile(r"set[\s\-]?up|load[\s\-]?in|prep|walk[\s\-]?through|decor", re.I)
_TEARDOWN = re.compile(r"tear[\s\-]?down|break[\s\-]?down|load[\s\-]?out|clean[\s\-]?up|pack[\s\-]?up|hand[\s\-]?over", re.I)
_PERMIT = re.compile(r"permit|licen[cs]e|insurance", re.I)
_AV_CHECK = re.compile(
    r"(sound|a/?v|audio|tech\w*|mic\w*|equipment|projector|video)[\s\-]*(check|test|rehears)|soundcheck|rehearsal",
    re.I,
)
_DIETARY = re.compile(r"dietary|allerg|vegetarian|vegan|halal|kosher|gluten|jain|special meal", re.I)


def dec(x: float | Decimal | str) -> Decimal:
    return Decimal(str(x)).quantize(CENT)


def budget_total(items: list[BudgetItem]) -> Decimal:
    return sum((dec(i.amount) for i in items), Decimal("0.00"))


def _issue(severity: str, category: str, description: str, fix: str | None = None) -> Issue:
    return Issue(severity=severity, category=category, description=description, suggested_fix=fix)


def run_checks(
    *,
    budget: Decimal,
    guest_count: int,
    plan: MasterPlan,
    output: WorkhorseOutput,
    event_date: date,
    today: date,
) -> list[Issue]:
    issues: list[Issue] = []
    budget = dec(budget)

    # ---- Budget math ------------------------------------------------------------
    total = budget_total(output.budget)
    if total > budget:
        over = total - budget
        issues.append(
            _issue(
                "critical",
                "budget",
                f"Budget line items sum to {total} which exceeds the total budget of {budget} by {over}.",
                f"Cut at least {over} across line items so the total is <= {budget}.",
            )
        )
    elif total < budget * Decimal("0.6"):
        issues.append(
            _issue(
                "minor",
                "budget",
                f"Only {total} of the {budget} budget is allocated; over 40% is unaccounted for.",
                "Allocate the remainder to quality upgrades or the contingency fund.",
            )
        )

    catering_total = sum((dec(i.amount) for i in output.budget if _CATERING.search(i.category)), Decimal("0.00"))
    per_guest = catering_total / guest_count
    target = Decimal(str(plan.per_guest_food_cost_target))
    if catering_total == 0:
        issues.append(
            _issue("major", "budget", "No catering/food & beverage line exists in the budget.",
                   f"Add a catering line of about {target * guest_count:.2f}.")
        )
    elif target > 0 and per_guest < target * Decimal("0.5"):
        issues.append(
            _issue(
                "major",
                "budget",
                f"Catering works out to {per_guest:.2f} per guest, far below the {target:.2f} per-guest target.",
                f"Raise catering to roughly {target * guest_count:.2f} (take it from lower-priority categories).",
            )
        )
    elif target > 0 and per_guest > target * Decimal("1.75"):
        issues.append(
            _issue("minor", "budget",
                   f"Catering at {per_guest:.2f} per guest is well above the {target:.2f} target.",
                   "Rebalance toward other categories unless a premium menu is intended.")
        )

    contingency = sum((dec(i.amount) for i in output.budget if _CONTINGENCY.search(i.category + " " + i.description)),
                      Decimal("0.00"))
    min_contingency = budget * Decimal(str(plan.buffer_percentage)) / 100 / 2
    if contingency == 0:
        issues.append(_issue("major", "missing_essentials", "No contingency fund in the budget.",
                             f"Add a 'Contingency' line of about {budget * Decimal(str(plan.buffer_percentage)) / 100:.2f}."))
    elif contingency < min_contingency:
        issues.append(_issue("major", "budget",
                             f"Contingency of {contingency} is under half the planned {plan.buffer_percentage}% buffer.",
                             f"Raise contingency to at least {min_contingency:.2f}."))

    # ---- Schedule ---------------------------------------------------------------
    by_owner: dict[str, list[tuple[int, int, str]]] = defaultdict(list)
    for item in output.schedule:
        by_owner[item.owner.strip().lower()].append(
            (time_to_minutes(item.start_time), time_to_minutes(item.end_time), item.activity)
        )
    conflicts = 0
    for owner, rows in by_owner.items():
        rows.sort()
        for (s1, e1, a1), (s2, _e2, a2) in zip(rows, rows[1:]):
            if s2 < e1 and conflicts < 3:
                conflicts += 1
                issues.append(_issue("major", "schedule",
                                     f"'{owner}' is double-booked: '{a1}' overlaps '{a2}'.",
                                     "Shift one activity, or assign it to a different owner."))
    activities = " | ".join(i.activity for i in output.schedule)
    if not _SETUP.search(activities):
        issues.append(_issue("major", "schedule", "The schedule has no setup / load-in buffer before guests arrive.",
                             "Add venue setup, AV and catering prep blocks before the start."))
    if not _TEARDOWN.search(activities):
        issues.append(_issue("major", "schedule", "The schedule has no teardown / handover buffer after the event.",
                             "Add a teardown and venue handover block after the last guest-facing item."))

    # ---- Essentials -------------------------------------------------------------
    blob = " | ".join(
        [activities]
        + [f"{b.category} {b.description}" for b in output.budget]
        + [c.task for c in output.checklist]
    )
    if not _PERMIT.search(blob):
        issues.append(_issue("major", "missing_essentials", "No permits, licences or event insurance are planned.",
                             "Add a permits/insurance budget line and a High-priority checklist task."))
    if not _AV_CHECK.search(blob):
        issues.append(_issue("major", "missing_essentials", "No AV / sound check or technical rehearsal is planned.",
                             "Add an AV check to the setup schedule and the event-day checklist."))
    if not _DIETARY.search(blob):
        issues.append(_issue("major", "missing_essentials", "No dietary or allergy accommodations are planned.",
                             "Add a checklist task to collect dietary needs and brief the caterer."))
    if not any(c.priority == "High" for c in output.checklist):
        issues.append(_issue("minor", "other", "The checklist has no High-priority tasks.",
                             "Mark venue, permits, catering and AV tasks as High."))

    # ---- Lead times -------------------------------------------------------------
    overdue = [c for c in output.checklist if event_date + timedelta(days=c.due_offset_days) < today]
    if overdue:
        share = len(overdue) / len(output.checklist)
        days_left = (event_date - today).days
        issues.append(_issue(
            "major" if share > 0.25 else "minor", "schedule",
            f"{len(overdue)} checklist task(s) are already overdue (the event is {days_left} days away).",
            f"Compress lead times so every due_offset_days is >= -{max(days_left, 0)}.",
        ))
    return issues


def enforce_budget_cap(items: list[BudgetItem], budget: Decimal) -> tuple[list[BudgetItem], float]:
    """Last-resort guard: scale every line down so the total can never exceed the budget."""
    budget = dec(budget)
    total = budget_total(items)
    if total <= budget or total == 0:
        return items, 1.0
    factor = budget / total
    scaled = [
        it.model_copy(update={"amount": float((dec(it.amount) * factor).quantize(CENT, rounding=ROUND_DOWN))})
        for it in items
    ]
    return scaled, float(factor)
