from calendar import monthrange
from dataclasses import dataclass
from datetime import date, timedelta
from sqlalchemy.orm import Session, selectinload

from app.enums import CalendarType, LeaveStatus
from app.exceptions import ValidationRuleError
from app.models import (
    Assignment,
    Brand,
    BrandProcessRule,
    Employee,
    LeaveRequest,
    Pod,
    Process,
    PublicHoliday,
)


@dataclass
class EngineContext:
    """Preloaded organizational snapshot used across scheduling, validation, and simulation."""

    pods: dict[int, Pod]
    employees: dict[int, Employee]
    brands: dict[int, Brand]
    processes: dict[int, Process]
    rules: list[BrandProcessRule]
    assignments: list[Assignment]
    holiday_names: dict[date, str]
    approved_leaves: list[LeaveRequest]

    @property
    def holiday_dates(self) -> set[date]:
        return set(self.holiday_names.keys())


def load_engine_context(db: Session) -> EngineContext:
    """Load active organization graph, rules, holidays, and approved leaves in one pass."""
    pods = {p.id: p for p in db.query(Pod).all()}
    employees = {e.id: e for e in db.query(Employee).all()}
    brands = {b.id: b for b in db.query(Brand).all()}
    processes = {p.id: p for p in db.query(Process).all()}
    rules = (
        db.query(BrandProcessRule)
        .options(selectinload(BrandProcessRule.brand), selectinload(BrandProcessRule.process))
        .all()
    )
    assignments = db.query(Assignment).all()
    holidays = db.query(PublicHoliday).all()
    holiday_names = {h.holiday_date: h.name for h in holidays}
    approved_leaves = (
        db.query(LeaveRequest)
        .filter(LeaveRequest.status == LeaveStatus.APPROVED)
        .all()
    )
    return EngineContext(
        pods=pods,
        employees=employees,
        brands=brands,
        processes=processes,
        rules=rules,
        assignments=assignments,
        holiday_names=holiday_names,
        approved_leaves=approved_leaves,
    )


def parse_month_dates(month: str) -> list[date]:
    """Parse YYYY-MM string into an ordered list of calendar dates for that month."""
    try:
        year_str, month_str = month.split("-")
        year = int(year_str)
        month_num = int(month_str)
        if month_num < 1 or month_num > 12:
            raise ValueError("Month out of range")
    except ValueError as exc:
        raise ValidationRuleError(
            f"Invalid month format '{month}'. Expected 'YYYY-MM'."
        ) from exc

    _, days_in_month = monthrange(year, month_num)
    return [date(year, month_num, day) for day in range(1, days_in_month + 1)]


def is_rule_operating_day(
    calendar_type: CalendarType,
    custom_working_days: list[int],
    work_date: date,
    holiday_dates: set[date],
) -> bool:
    """Evaluate client brand-process operating calendar independently of employee offs."""
    if calendar_type == CalendarType.DAYS_365:
        return True
    if calendar_type == CalendarType.EXCEPT_PUBLIC_HOLIDAYS:
        return work_date not in holiday_dates
    if calendar_type == CalendarType.NO_SUNDAYS_OR_HOLIDAYS:
        return work_date.weekday() != 6 and work_date not in holiday_dates
    if calendar_type == CalendarType.CUSTOM_DAYS:
        return work_date.weekday() in (custom_working_days or [])
    return False


def week_date_range(work_date: date) -> tuple[date, date]:
    """Return inclusive Monday..Sunday bounds for the ISO week containing work_date."""
    monday = work_date - timedelta(days=work_date.weekday())
    sunday = monday + timedelta(days=6)
    return monday, sunday


def find_approved_leave(
    employee_id: int,
    work_date: date,
    approved_leaves: list[LeaveRequest],
) -> LeaveRequest | None:
    """Return the first approved leave covering work_date for employee_id, if any."""
    for leave in approved_leaves:
        if (
            leave.employee_id == employee_id
            and leave.start_date <= work_date <= leave.end_date
        ):
            return leave
    return None


def rule_priority_key(rule: BrandProcessRule, candidate_count: int) -> tuple:
    """Prioritize 365-day and single-resource rules before flexible multi-staff rules."""
    is_365 = 0 if rule.calendar_type == CalendarType.DAYS_365 else 1
    return (
        is_365,
        candidate_count,
        -rule.min_staff,
        rule.priority,
        rule.brand_id,
        rule.process_id,
    )
