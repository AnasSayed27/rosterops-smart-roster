from dataclasses import dataclass
from datetime import date

from app.engine.backup import WEEKDAY_NAMES, count_week_working_days
from app.engine.calendar_rules import EngineContext, find_approved_leave
from app.enums import ConflictSeverity, LeaveType, RosterStatus
from app.models import Assignment, BrandProcessRule, Employee, LeaveRequest


@dataclass
class PlannedEntry:
    roster_month: str
    work_date: date
    employee_id: int
    brand_id: int | None
    process_id: int | None
    status: RosterStatus
    notes: str | None = None


@dataclass
class PlannedConflict:
    roster_month: str
    work_date: date
    brand_id: int | None
    process_id: int | None
    employee_id: int | None
    conflict_type: str
    severity: ConflictSeverity
    message: str
    suggested_resolution: str | None = None


@dataclass
class SchedulePlan:
    month: str
    entries: list[PlannedEntry]
    conflicts: list[PlannedConflict]


def select_rule_staff(
    ctx: EngineContext,
    rule: BrandProcessRule,
    req_staff: int,
    work_date: date,
    assigned_list: list[Assignment],
    all_leaves: list[LeaveRequest],
    working_dates_by_emp: dict[int, set[date]],
    emp_shift_on_date: dict[tuple[int, date], str],
    entries_today_by_emp: dict[int, int],
    exclude_emp_ids: set[int] | None = None,
) -> tuple[list[int], list[int]]:
    """Select eligible assigned staff for a rule, overriding preferred offs only when needed."""
    if req_staff <= 0:
        return [], []

    preferred: list[tuple[tuple, int]] = []
    pref_override: list[tuple[tuple, int]] = []
    seen_emp_ids: set[int] = set(exclude_emp_ids or set())

    for assignment in assigned_list:
        emp_id = assignment.employee_id
        if emp_id in seen_emp_ids:
            continue
        seen_emp_ids.add(emp_id)
        emp = ctx.employees.get(emp_id)
        if emp is None or not emp.is_active or emp.shift_type != rule.shift_type:
            continue
        existing_shift = emp_shift_on_date.get((emp_id, work_date))
        if existing_shift is not None and existing_shift != rule.shift_type:
            continue
        if work_date.weekday() in (emp.weekly_off_days or []):
            continue
        if find_approved_leave(emp_id, work_date, all_leaves) is not None:
            continue

        already_working = work_date in working_dates_by_emp.get(emp_id, set())
        week_days = count_week_working_days(emp_id, work_date, working_dates_by_emp)
        if not already_working and week_days >= emp.max_working_days_per_week:
            continue

        sort_key = (
            0 if assignment.is_primary else 1,
            entries_today_by_emp.get(emp_id, 0),
            week_days,
            emp_id,
        )
        if work_date.weekday() in (emp.preferred_off_days or []):
            pref_override.append((sort_key, emp_id))
        else:
            preferred.append((sort_key, emp_id))

    preferred.sort(key=lambda item: item[0])
    pref_override.sort(key=lambda item: item[0])

    selected = [emp_id for _, emp_id in preferred[:req_staff]]
    overridden: list[int] = []
    if len(selected) < req_staff:
        for _, emp_id in pref_override[: req_staff - len(selected)]:
            selected.append(emp_id)
            overridden.append(emp_id)

    return selected, overridden


def select_pod_reserve_relief(
    ctx: EngineContext,
    rule: BrandProcessRule,
    needed: int,
    work_date: date,
    already_selected_ids: set[int],
    all_leaves: list[LeaveRequest],
    working_dates_by_emp: dict[int, set[date]],
    emp_shift_on_date: dict[tuple[int, date], str],
    entries_today_by_emp: dict[int, int],
    process_skilled_ids: set[int],
) -> list[int]:
    """
    Pass-2 relief: assign available same-pod floaters or ops associates to cover
    recurring weekly-off gaps after all primary/assigned shifts on work_date are placed.
    """
    brand = ctx.brands.get(rule.brand_id)
    if brand is None or needed <= 0:
        return []

    candidates: list[tuple[tuple, int]] = []
    for emp in ctx.employees.values():
        if not emp.is_active or emp.is_pod_lead or emp.id in already_selected_ids:
            continue
        if emp.pod_id != brand.pod_id:
            continue
        role_lower = emp.role.lower()
        if "floater" not in role_lower and "associate" not in role_lower:
            continue
        if emp.shift_type != rule.shift_type:
            continue
        existing_shift = emp_shift_on_date.get((emp.id, work_date))
        if existing_shift is not None and existing_shift != rule.shift_type:
            continue
        if work_date.weekday() in (emp.weekly_off_days or []):
            continue
        if work_date.weekday() in (emp.preferred_off_days or []):
            continue
        if find_approved_leave(emp.id, work_date, all_leaves) is not None:
            continue

        already_working = work_date in working_dates_by_emp.get(emp.id, set())
        week_days = count_week_working_days(emp.id, work_date, working_dates_by_emp)
        if not already_working and week_days >= emp.max_working_days_per_week:
            continue

        has_skill = emp.id in process_skilled_ids
        is_floater = "floater" in role_lower
        month_days = len(working_dates_by_emp.get(emp.id, set()))
        sort_key = (
            entries_today_by_emp.get(emp.id, 0),
            0 if has_skill else 1,
            0 if is_floater else 1,
            week_days,
            month_days,
            emp.id,
        )
        candidates.append((sort_key, emp.id))

    candidates.sort(key=lambda item: item[0])
    return [emp_id for _, emp_id in candidates[:needed]]


def build_idle_or_off_entry(
    ctx: EngineContext,
    emp: Employee,
    month: str,
    work_date: date,
    all_leaves: list[LeaveRequest],
) -> PlannedEntry:
    """Create non-working or standby entry so every employee has full daily visibility."""
    leave = find_approved_leave(emp.id, work_date, all_leaves)
    if leave is not None:
        status = (
            RosterStatus.COMP_OFF
            if leave.leave_type == LeaveType.COMP_OFF
            else RosterStatus.PLANNED_LEAVE
        )
        notes = leave.reason or leave.leave_type.value
    elif work_date.weekday() in (emp.weekly_off_days or []):
        status = RosterStatus.WEEKLY_OFF
        notes = f"Weekly off ({WEEKDAY_NAMES[work_date.weekday()]})"
    elif work_date in ctx.holiday_dates:
        status = RosterStatus.PUBLIC_HOLIDAY
        notes = ctx.holiday_names[work_date]
    else:
        status = RosterStatus.WORKING
        notes = "Pod Lead Oversight" if emp.is_pod_lead else "Standby / Cross-Trained Reserve"

    return PlannedEntry(
        roster_month=month,
        work_date=work_date,
        employee_id=emp.id,
        brand_id=None,
        process_id=None,
        status=status,
        notes=notes,
    )
