from datetime import date

from app.engine.calendar_rules import (
    EngineContext,
    find_approved_leave,
    week_date_range,
)
from app.models import Brand, LeaveRequest
from app.schemas import BackupCandidate

WEEKDAY_NAMES = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]


def count_week_working_days(
    emp_id: int,
    work_date: date,
    working_dates_by_emp: dict[int, set[date]],
) -> int:
    """Count distinct days already worked by emp_id in work_date's Mon..Sun week."""
    monday, sunday = week_date_range(work_date)
    dates = working_dates_by_emp.get(emp_id, set())
    return sum(1 for d in dates if monday <= d <= sunday and d != work_date)


def find_backup_candidates(
    ctx: EngineContext,
    brand: Brand,
    process_id: int,
    rule_shift_type: str,
    work_date: date,
    working_dates_by_emp: dict[int, set[date]],
    already_assigned_ids: set[int],
    all_leaves: list[LeaveRequest],
    limit: int = 3,
) -> list[BackupCandidate]:
    """Rank available cross-trained or same-pod employees who can cover a staffing gap."""
    process_skilled_ids = {
        a.employee_id for a in ctx.assignments if a.process_id == process_id
    }
    scored: list[tuple[tuple, BackupCandidate]] = []

    for emp in ctx.employees.values():
        if not emp.is_active or emp.id in already_assigned_ids:
            continue
        if emp.shift_type != rule_shift_type:
            continue
        if work_date.weekday() in (emp.weekly_off_days or []):
            continue
        if find_approved_leave(emp.id, work_date, all_leaves) is not None:
            continue
        week_days = count_week_working_days(emp.id, work_date, working_dates_by_emp)
        if work_date not in working_dates_by_emp.get(emp.id, set()) and week_days >= emp.max_working_days_per_week:
            continue

        is_same_pod = emp.pod_id == brand.pod_id
        has_skill = emp.id in process_skilled_ids
        is_floater = "floater" in emp.role.lower() or "associate" in emp.role.lower()
        is_preferred_off = work_date.weekday() in (emp.preferred_off_days or [])
        already_busy_today = work_date in working_dates_by_emp.get(emp.id, set())

        if not is_same_pod and not has_skill:
            continue

        score = (
            0 if is_same_pod else 1,
            0 if has_skill else 1,
            0 if not already_busy_today else 1,
            0 if is_floater else 1,
            0 if not is_preferred_off else 1,
            1 if emp.is_pod_lead else 0,
            week_days,
            emp.id,
        )
        pod_name = ctx.pods[emp.pod_id].name if emp.pod_id in ctx.pods else "Unknown"
        proc_code = ctx.processes[process_id].code if process_id in ctx.processes else ""
        tags = []
        tags.append("same pod" if is_same_pod else f"Pod {pod_name}")
        if has_skill:
            tags.append(f"{proc_code}-trained")
        if is_floater:
            tags.append("floater")
        if not already_busy_today:
            tags.append("free today")
        else:
            tags.append("active same shift")

        scored.append(
            (
                score,
                BackupCandidate(
                    employee_id=emp.id,
                    employee_name=emp.name,
                    pod_name=pod_name,
                    reason=", ".join(tags),
                    is_same_pod=is_same_pod,
                    has_process_skill=has_skill,
                ),
            )
        )

    scored.sort(key=lambda item: item[0])
    return [candidate for _, candidate in scored[:limit]]


def format_backup_resolution(candidates: list[BackupCandidate]) -> str:
    """Render backup recommendations into an actionable resolution string."""
    if not candidates:
        return "No free cross-trained backup found in pod; escalate to Pod Lead or approve overtime."
    parts = [f"{c.employee_name} ({c.reason})" for c in candidates]
    return "Suggested backup: " + "; ".join(parts) + "."


def classify_gap_conflict(
    ctx: EngineContext,
    brand: Brand,
    process_code: str,
    work_date: date,
    assigned_emp_ids: list[int],
    selected_count: int,
    required_staff: int,
    brand_count_by_emp: dict[int, set[int]],
    all_leaves: list[LeaveRequest],
) -> tuple[str, str, int | None]:
    """Classify an unmet staffing requirement and build a plain-English explanation."""
    if not assigned_emp_ids:
        return (
            "NO_ASSIGNED_EMPLOYEE",
            f"{brand.name} ({brand.code}) {process_code} requires {required_staff} staff on {work_date}, but zero employees are assigned.",
            None,
        )

    reasons: list[str] = []
    primary_blocker_emp_id: int | None = None
    is_multi_brand_cascade = False

    for emp_id in assigned_emp_ids:
        emp = ctx.employees[emp_id]
        leave = find_approved_leave(emp_id, work_date, all_leaves)
        if leave is not None:
            reasons.append(f"{emp.name} is on {leave.leave_type.value}")
            primary_blocker_emp_id = emp_id
            if len(brand_count_by_emp.get(emp_id, set())) > 1:
                is_multi_brand_cascade = True
        elif work_date.weekday() in (emp.weekly_off_days or []):
            day_name = WEEKDAY_NAMES[work_date.weekday()]
            reasons.append(f"{emp.name} has mandatory weekly off ({day_name})")
            primary_blocker_emp_id = emp_id
            if len(brand_count_by_emp.get(emp_id, set())) > 1:
                is_multi_brand_cascade = True
        else:
            reasons.append(f"{emp.name} reached max weekly days or shift mismatch")
            if primary_blocker_emp_id is None:
                primary_blocker_emp_id = emp_id

    if is_multi_brand_cascade:
        conflict_type = "MULTI_BRAND_CASCADE"
    elif len(assigned_emp_ids) == 1:
        conflict_type = "SINGLE_RESOURCE_UNAVAILABLE"
    elif selected_count > 0:
        conflict_type = "INSUFFICIENT_STAFFING"
    else:
        conflict_type = "NO_AVAILABLE_EMPLOYEE"

    detail = "; ".join(reasons)
    msg = (
        f"{brand.name} ({brand.code}) {process_code} on {work_date} needs {required_staff} staff, "
        f"covered {selected_count}/{required_staff}. Blocker: {detail}."
    )
    return conflict_type, msg, primary_blocker_emp_id
