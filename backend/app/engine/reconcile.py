from collections import defaultdict
from datetime import date, timedelta
from sqlalchemy.orm import Session

from app.engine.assigner import build_idle_or_off_entry
from app.engine.calendar_rules import EngineContext, find_approved_leave, load_engine_context
from app.engine.validator import validate_date_conflicts
from app.enums import LeaveType, RosterStatus
from app.exceptions import InvalidScheduleEditError, ResourceNotFoundError
from app.models import Brand, Process, RosterConflict, RosterEntry


def conflict_key(
    brand_id: int | None,
    process_id: int | None,
    employee_id: int | None,
    conflict_type: str,
) -> tuple:
    return (brand_id, process_id, employee_id, conflict_type)


def validate_edit_fields(
    db: Session,
    ctx: EngineContext,
    employee_id: int,
    work_date: date,
    roster_month: str,
    status: RosterStatus,
    brand_id: int | None,
    process_id: int | None,
) -> None:
    """Validate edit consistency against month bounds, brand/process pairs, and leaves."""
    if work_date.strftime("%Y-%m") != roster_month:
        raise InvalidScheduleEditError(
            f"work_date {work_date} does not belong to roster_month '{roster_month}'."
        )
    if (brand_id is None) != (process_id is None):
        raise InvalidScheduleEditError(
            "Both brand_id and process_id must be provided together, or both omitted."
        )
    if status != RosterStatus.WORKING and (brand_id is not None or process_id is not None):
        raise InvalidScheduleEditError(
            f"Cannot assign brand_id/process_id when status is {status.value}."
        )
    if status == RosterStatus.WORKING:
        if find_approved_leave(employee_id, work_date, ctx.approved_leaves) is not None:
            emp = ctx.employees[employee_id]
            raise InvalidScheduleEditError(
                f"{emp.name} has an APPROVED leave on {work_date} and cannot be marked WORKING."
            )
    if brand_id is not None and db.get(Brand, brand_id) is None:
        raise ResourceNotFoundError("Brand", brand_id)
    if process_id is not None and db.get(Process, process_id) is None:
        raise ResourceNotFoundError("Process", process_id)


def reconcile_date_conflicts(
    db: Session,
    ctx: EngineContext,
    month: str,
    work_date: date,
) -> tuple[list[RosterConflict], list[RosterConflict], int]:
    """Recalculate conflicts for work_date, marking resolved gaps and adding new ones."""
    month_entries = (
        db.query(RosterEntry).filter(RosterEntry.roster_month == month).all()
    )
    working_dates_by_emp: dict[int, set[date]] = defaultdict(set)
    entries_for_date: list[RosterEntry] = []
    for item in month_entries:
        if item.status == RosterStatus.WORKING and item.brand_id is not None:
            working_dates_by_emp[item.employee_id].add(item.work_date)
        if item.work_date == work_date:
            entries_for_date.append(item)

    revalidated = validate_date_conflicts(
        ctx, month, work_date, entries_for_date, working_dates_by_emp
    )
    new_by_key = {
        conflict_key(c.brand_id, c.process_id, c.employee_id, c.conflict_type): c
        for c in revalidated
    }

    existing_unresolved = (
        db.query(RosterConflict)
        .filter(
            RosterConflict.roster_month == month,
            RosterConflict.work_date == work_date,
            RosterConflict.is_resolved == False,  # noqa: E712
        )
        .all()
    )
    existing_by_key = {
        conflict_key(c.brand_id, c.process_id, c.employee_id, c.conflict_type): c
        for c in existing_unresolved
    }

    resolved_count = 0
    for key, old_conflict in existing_by_key.items():
        if key not in new_by_key:
            old_conflict.is_resolved = True
            resolved_count += 1
        else:
            updated = new_by_key[key]
            old_conflict.message = updated.message
            old_conflict.suggested_resolution = updated.suggested_resolution
            old_conflict.severity = updated.severity

    newly_introduced: list[RosterConflict] = []
    for key, planned in new_by_key.items():
        if key not in existing_by_key:
            created = RosterConflict(
                roster_month=planned.roster_month,
                work_date=planned.work_date,
                brand_id=planned.brand_id,
                process_id=planned.process_id,
                employee_id=planned.employee_id,
                conflict_type=planned.conflict_type,
                severity=planned.severity,
                message=planned.message,
                suggested_resolution=planned.suggested_resolution,
                is_resolved=False,
            )
            db.add(created)
            newly_introduced.append(created)

    db.flush()
    all_active_month = (
        db.query(RosterConflict)
        .filter(
            RosterConflict.roster_month == month,
            RosterConflict.is_resolved == False,  # noqa: E712
        )
        .order_by(RosterConflict.work_date, RosterConflict.id)
        .all()
    )
    return all_active_month, newly_introduced, resolved_count


def reconcile_leave_window(
    db: Session,
    employee_id: int,
    start_date: date,
    end_date: date,
) -> None:
    """
    Reconcile already-generated roster dates overlapping [start_date, end_date]
    without discarding manual overrides on unrelated days or employees.
    """
    ctx = load_engine_context(db)
    emp = ctx.employees.get(employee_id)
    if emp is None or not emp.is_active:
        return

    cur = start_date
    while cur <= end_date:
        month = cur.strftime("%Y-%m")
        has_month_roster = (
            db.query(RosterEntry.id)
            .filter(RosterEntry.roster_month == month, RosterEntry.work_date == cur)
            .first()
            is not None
        )
        if has_month_roster:
            existing_emp_rows = (
                db.query(RosterEntry)
                .filter(
                    RosterEntry.roster_month == month,
                    RosterEntry.work_date == cur,
                    RosterEntry.employee_id == employee_id,
                )
                .order_by(RosterEntry.id)
                .all()
            )
            leave = find_approved_leave(employee_id, cur, ctx.approved_leaves)
            if leave is not None:
                target_status = (
                    RosterStatus.COMP_OFF
                    if leave.leave_type == LeaveType.COMP_OFF
                    else RosterStatus.PLANNED_LEAVE
                )
                target_notes = leave.reason or leave.leave_type.value
                if existing_emp_rows:
                    primary = existing_emp_rows[0]
                    primary.status = target_status
                    primary.brand_id = None
                    primary.process_id = None
                    primary.is_manual_override = False
                    primary.notes = target_notes
                    for extra in existing_emp_rows[1:]:
                        db.delete(extra)
                else:
                    db.add(
                        RosterEntry(
                            roster_month=month,
                            work_date=cur,
                            employee_id=employee_id,
                            brand_id=None,
                            process_id=None,
                            status=target_status,
                            is_manual_override=False,
                            notes=target_notes,
                        )
                    )
            else:
                for row in existing_emp_rows:
                    if (
                        not row.is_manual_override
                        and row.status in (RosterStatus.PLANNED_LEAVE, RosterStatus.COMP_OFF)
                    ):
                        idle = build_idle_or_off_entry(
                            ctx, emp, month, cur, ctx.approved_leaves
                        )
                        row.status = idle.status
                        row.brand_id = None
                        row.process_id = None
                        row.notes = idle.notes

            db.flush()
            reconcile_date_conflicts(db, ctx, month, cur)
        cur += timedelta(days=1)
