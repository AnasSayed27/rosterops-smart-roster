from collections import defaultdict
from datetime import date

from app.engine.assigner import PlannedConflict
from app.engine.backup import (
    WEEKDAY_NAMES,
    classify_gap_conflict,
    count_week_working_days,
    find_backup_candidates,
    format_backup_resolution,
)
from app.engine.calendar_rules import EngineContext, find_approved_leave, is_rule_operating_day
from app.enums import ConflictSeverity, RosterStatus
from app.models import RosterEntry


def validate_date_conflicts(
    ctx: EngineContext,
    month: str,
    work_date: date,
    entries_for_date: list[RosterEntry],
    working_dates_by_emp: dict[int, set[date]],
) -> list[PlannedConflict]:
    """Re-evaluate coverage and employee constraints for a single date after edits."""
    assigned_by_pair_ids: dict[tuple[int, int], list[int]] = defaultdict(list)
    brand_count_by_emp: dict[int, set[int]] = defaultdict(set)
    for assignment in ctx.assignments:
        emp = ctx.employees.get(assignment.employee_id)
        brand = ctx.brands.get(assignment.brand_id)
        if emp and emp.is_active and brand and brand.is_active:
            assigned_by_pair_ids[(assignment.brand_id, assignment.process_id)].append(
                assignment.employee_id
            )
            brand_count_by_emp[assignment.employee_id].add(assignment.brand_id)

    working_by_pair: dict[tuple[int, int], list[int]] = defaultdict(list)
    for entry in entries_for_date:
        if (
            entry.status == RosterStatus.WORKING
            and entry.brand_id is not None
            and entry.process_id is not None
        ):
            if entry.employee_id not in working_by_pair[(entry.brand_id, entry.process_id)]:
                working_by_pair[(entry.brand_id, entry.process_id)].append(entry.employee_id)

    rule_map = {(r.brand_id, r.process_id): r for r in ctx.rules}
    conflicts: list[PlannedConflict] = []

    for rule in ctx.rules:
        brand = ctx.brands.get(rule.brand_id)
        if brand is None or not brand.is_active:
            continue
        if not is_rule_operating_day(
            rule.calendar_type, rule.custom_working_days, work_date, ctx.holiday_dates
        ):
            continue
        process = ctx.processes[rule.process_id]
        selected_ids = working_by_pair.get((rule.brand_id, rule.process_id), [])
        if len(selected_ids) < rule.min_staff:
            conflict_type, message, blocker_id = classify_gap_conflict(
                ctx, brand, process.code, work_date,
                assigned_by_pair_ids.get((rule.brand_id, rule.process_id), []),
                len(selected_ids), rule.min_staff, brand_count_by_emp, ctx.approved_leaves,
            )
            backups = find_backup_candidates(
                ctx, brand, rule.process_id, rule.shift_type, work_date,
                working_dates_by_emp, set(selected_ids), ctx.approved_leaves,
            )
            conflicts.append(
                PlannedConflict(
                    roster_month=month, work_date=work_date, brand_id=rule.brand_id,
                    process_id=rule.process_id, employee_id=blocker_id,
                    conflict_type=conflict_type, severity=ConflictSeverity.MANDATORY,
                    message=message, suggested_resolution=format_backup_resolution(backups),
                )
            )

    shifts_by_emp: dict[int, set[str]] = defaultdict(set)
    for entry in entries_for_date:
        if entry.status != RosterStatus.WORKING or entry.brand_id is None or entry.process_id is None:
            continue
        emp = ctx.employees.get(entry.employee_id)
        brand = ctx.brands.get(entry.brand_id)
        process = ctx.processes.get(entry.process_id)
        if emp is None or brand is None or process is None:
            continue
        rule = rule_map.get((entry.brand_id, entry.process_id))
        day_name = WEEKDAY_NAMES[work_date.weekday()]
        if rule is not None:
            shifts_by_emp[emp.id].add(rule.shift_type)

        approved_leave = find_approved_leave(emp.id, work_date, ctx.approved_leaves)
        if approved_leave is not None:
            conflicts.append(
                PlannedConflict(
                    roster_month=month, work_date=work_date, brand_id=brand.id,
                    process_id=process.id, employee_id=emp.id,
                    conflict_type="LEAVE_CONFLICT", severity=ConflictSeverity.MANDATORY,
                    message=(
                        f"{emp.name} is assigned to {brand.name} ({process.code}) during "
                        f"an APPROVED {approved_leave.leave_type.value}."
                    ),
                    suggested_resolution=f"Remove {emp.name} from {work_date} and assign a Pod {ctx.pods[brand.pod_id].name} backup.",
                )
            )

        if work_date.weekday() in (emp.weekly_off_days or []):
            conflicts.append(
                PlannedConflict(
                    roster_month=month, work_date=work_date, brand_id=brand.id,
                    process_id=process.id, employee_id=emp.id,
                    conflict_type="WEEKLY_OFF_VIOLATION", severity=ConflictSeverity.MANDATORY,
                    message=(
                        f"{emp.name} is assigned to {brand.name} ({process.code}) on mandatory "
                        f"weekly off ({day_name})."
                    ),
                    suggested_resolution=f"Reassign to an available Pod {ctx.pods[brand.pod_id].name} backup.",
                )
            )
        elif work_date.weekday() in (emp.preferred_off_days or []):
            conflicts.append(
                PlannedConflict(
                    roster_month=month, work_date=work_date, brand_id=brand.id,
                    process_id=process.id, employee_id=emp.id,
                    conflict_type="PREFERENCE_OVERRIDDEN", severity=ConflictSeverity.PREFERENCE,
                    message=(
                        f"{emp.name} was scheduled on preferred off day ({day_name}) "
                        f"to maintain {brand.name} ({brand.code}) {process.code} coverage."
                    ),
                    suggested_resolution=(
                        f"Optional: cross-train a backup in Pod {ctx.pods[brand.pod_id].name} "
                        f"to grant {emp.name} {day_name} off."
                    ),
                )
            )

        if rule is not None and emp.shift_type != rule.shift_type:
            conflicts.append(
                PlannedConflict(
                    roster_month=month, work_date=work_date, brand_id=brand.id,
                    process_id=process.id, employee_id=emp.id,
                    conflict_type="SHIFT_MISMATCH", severity=ConflictSeverity.MANDATORY,
                    message=(
                        f"{emp.name} ({emp.shift_type} shift) does not match "
                        f"{brand.name} {process.code} ({rule.shift_type} shift)."
                    ),
                    suggested_resolution="Assign an employee matching the rule's shift type.",
                )
            )

        week_days = count_week_working_days(emp.id, work_date, working_dates_by_emp)
        if week_days + 1 > emp.max_working_days_per_week:
            conflicts.append(
                PlannedConflict(
                    roster_month=month, work_date=work_date, brand_id=brand.id,
                    process_id=process.id, employee_id=emp.id,
                    conflict_type="MAX_WORKING_DAYS_EXCEEDED", severity=ConflictSeverity.MANDATORY,
                    message=(
                        f"{emp.name} exceeds max {emp.max_working_days_per_week} working days "
                        f"for the week of {work_date}."
                    ),
                    suggested_resolution="Swap with a rested pod backup to avoid burnout.",
                )
            )

    for emp_id, shift_set in shifts_by_emp.items():
        if len(shift_set) > 1:
            emp = ctx.employees[emp_id]
            conflicts.append(
                PlannedConflict(
                    roster_month=month, work_date=work_date, brand_id=None,
                    process_id=None, employee_id=emp_id,
                    conflict_type="INCOMPATIBLE_SHIFT_OVERLAP", severity=ConflictSeverity.MANDATORY,
                    message=f"{emp.name} is assigned to incompatible shifts ({', '.join(sorted(shift_set))}) on {work_date}.",
                    suggested_resolution="Keep only one shift type per employee on this date.",
                )
            )

    return conflicts
