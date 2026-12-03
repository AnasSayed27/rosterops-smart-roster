from collections import defaultdict
from datetime import date
from sqlalchemy.orm import Session

from app.engine.assigner import (
    PlannedConflict,
    PlannedEntry,
    SchedulePlan,
    build_idle_or_off_entry,
    select_pod_reserve_relief,
    select_rule_staff,
)
from app.engine.backup import (
    WEEKDAY_NAMES,
    classify_gap_conflict,
    find_backup_candidates,
    format_backup_resolution,
)
from app.engine.calendar_rules import (
    EngineContext,
    find_approved_leave,
    is_rule_operating_day,
    load_engine_context,
    parse_month_dates,
    rule_priority_key,
)
from app.enums import CalendarType, ConflictSeverity, RosterStatus
from app.models import Assignment, BrandProcessRule, LeaveRequest, RosterConflict, RosterEntry
from app.schemas import RosterConflictRead, RosterGenerateResponse


def run_schedule_in_memory(
    ctx: EngineContext,
    month: str,
    extra_leaves: list[LeaveRequest] | None = None,
    rule_overrides: dict[int, tuple[CalendarType | None, int | None, list[int] | None]] | None = None,
    manual_entries: list[RosterEntry] | None = None,
) -> SchedulePlan:
    """
    Deterministic greedy constraint-satisfaction scheduler across every day of YYYY-MM.
    Pass 1 schedules dedicated/assigned staff (365-day & single-resource rules first).
    Pass 2 assigns idle same-pod floaters/associates to cover recurring weekly-off slots.
    """
    dates = parse_month_dates(month)
    all_leaves = list(ctx.approved_leaves) + (extra_leaves or [])
    overrides = rule_overrides or {}

    assigned_by_pair: dict[tuple[int, int], list[Assignment]] = defaultdict(list)
    process_skilled_by_proc: dict[int, set[int]] = defaultdict(set)
    brand_count_by_emp: dict[int, set[int]] = defaultdict(set)
    for assignment in ctx.assignments:
        emp = ctx.employees.get(assignment.employee_id)
        brand = ctx.brands.get(assignment.brand_id)
        if emp and emp.is_active and brand and brand.is_active:
            assigned_by_pair[(assignment.brand_id, assignment.process_id)].append(assignment)
            process_skilled_by_proc[assignment.process_id].add(assignment.employee_id)
            brand_count_by_emp[assignment.employee_id].add(assignment.brand_id)

    manual_working_by_pair: dict[tuple[date, int, int], list[int]] = defaultdict(list)
    manual_blocked_emps_by_date: dict[date, set[int]] = defaultdict(set)
    manual_emps_by_date: dict[date, set[int]] = defaultdict(set)
    working_dates_by_emp: dict[int, set[date]] = defaultdict(set)
    emp_shift_on_date: dict[tuple[int, date], str] = {}
    rule_shift_map = {(r.brand_id, r.process_id): r.shift_type for r in ctx.rules}

    for me in manual_entries or []:
        manual_emps_by_date[me.work_date].add(me.employee_id)
        if me.status == RosterStatus.WORKING and me.brand_id is not None and me.process_id is not None:
            manual_working_by_pair[(me.work_date, me.brand_id, me.process_id)].append(me.employee_id)
            working_dates_by_emp[me.employee_id].add(me.work_date)
            emp_shift_on_date[(me.employee_id, me.work_date)] = rule_shift_map.get(
                (me.brand_id, me.process_id), "DAY"
            )
        elif me.status != RosterStatus.WORKING:
            manual_blocked_emps_by_date[me.work_date].add(me.employee_id)

    entries: list[PlannedEntry] = []
    conflicts: list[PlannedConflict] = []

    for work_date in dates:
        entries_today_by_emp: dict[int, int] = defaultdict(int)
        for me in manual_entries or []:
            if me.work_date == work_date and me.status == RosterStatus.WORKING and me.brand_id is not None:
                entries_today_by_emp[me.employee_id] += 1

        active_rules: list[tuple[BrandProcessRule, int]] = []
        for rule in ctx.rules:
            brand = ctx.brands.get(rule.brand_id)
            if brand is None or not brand.is_active:
                continue
            ov_cal, ov_staff, ov_custom = overrides.get(rule.id, (None, None, None))
            cal_type = ov_cal or rule.calendar_type
            custom_days = ov_custom if ov_custom is not None else rule.custom_working_days
            req_staff = ov_staff or rule.min_staff
            if is_rule_operating_day(
                cal_type, custom_days, work_date, ctx.holiday_dates
            ):
                active_rules.append((rule, req_staff))

        active_rules.sort(
            key=lambda item: rule_priority_key(
                item[0],
                len(assigned_by_pair.get((item[0].brand_id, item[0].process_id), [])),
            )
        )

        pass1_selected_by_rule: dict[int, list[int]] = {}
        shortfall_rules: list[tuple[BrandProcessRule, int]] = []

        # Pass 1: Schedule dedicated/assigned staff for all active rules on work_date.
        for rule, req_staff in active_rules:
            pair_assignments = assigned_by_pair.get((rule.brand_id, rule.process_id), [])
            brand = ctx.brands[rule.brand_id]
            process = ctx.processes[rule.process_id]

            manual_ids = manual_working_by_pair.get((work_date, rule.brand_id, rule.process_id), [])
            needed = max(0, req_staff - len(manual_ids))
            excluded = set(manual_ids) | manual_blocked_emps_by_date.get(work_date, set())

            selected, overridden = select_rule_staff(
                ctx, rule, needed, work_date, pair_assignments,
                all_leaves, working_dates_by_emp, emp_shift_on_date,
                entries_today_by_emp, exclude_emp_ids=excluded,
            )
            for emp_id in selected:
                entries.append(
                    PlannedEntry(
                        roster_month=month, work_date=work_date, employee_id=emp_id,
                        brand_id=rule.brand_id, process_id=rule.process_id,
                        status=RosterStatus.WORKING,
                    )
                )
                working_dates_by_emp[emp_id].add(work_date)
                emp_shift_on_date[(emp_id, work_date)] = rule.shift_type
                entries_today_by_emp[emp_id] += 1

            for emp_id in overridden:
                emp = ctx.employees[emp_id]
                day_name = WEEKDAY_NAMES[work_date.weekday()]
                conflicts.append(
                    PlannedConflict(
                        roster_month=month, work_date=work_date, brand_id=rule.brand_id,
                        process_id=rule.process_id, employee_id=emp_id,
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

            combined_selected = list(dict.fromkeys(manual_ids + selected))
            pass1_selected_by_rule[rule.id] = combined_selected
            if len(combined_selected) < req_staff:
                shortfall_rules.append((rule, req_staff))

        # Pass 2: Assign pod reserves/floaters to relieve recurring weekly-off gaps,
        # while surfacing leave-induced gaps on dedicated accounts for manager review.
        for rule, req_staff in shortfall_rules:
            pair_assignments = assigned_by_pair.get((rule.brand_id, rule.process_id), [])
            assigned_ids = [a.employee_id for a in pair_assignments]
            brand = ctx.brands[rule.brand_id]
            process = ctx.processes[rule.process_id]
            selected = list(pass1_selected_by_rule.get(rule.id, []))

            has_leave_blocker = any(
                find_approved_leave(emp_id, work_date, all_leaves) is not None
                for emp_id in assigned_ids
            )
            has_weekly_off_blocker = any(
                work_date.weekday() in (ctx.employees[emp_id].weekly_off_days or [])
                for emp_id in assigned_ids
                if emp_id in ctx.employees
            )
            if assigned_ids and has_weekly_off_blocker and not has_leave_blocker:
                relief_ids = select_pod_reserve_relief(
                    ctx=ctx,
                    rule=rule,
                    needed=req_staff - len(selected),
                    work_date=work_date,
                    already_selected_ids=set(selected) | manual_blocked_emps_by_date.get(work_date, set()),
                    all_leaves=all_leaves,
                    working_dates_by_emp=working_dates_by_emp,
                    emp_shift_on_date=emp_shift_on_date,
                    entries_today_by_emp=entries_today_by_emp,
                    process_skilled_ids=process_skilled_by_proc.get(rule.process_id, set()),
                )
                for emp_id in relief_ids:
                    entries.append(
                        PlannedEntry(
                            roster_month=month, work_date=work_date, employee_id=emp_id,
                            brand_id=rule.brand_id, process_id=rule.process_id,
                            status=RosterStatus.WORKING,
                            notes="Pod Reserve Weekly-Off Relief",
                        )
                    )
                    working_dates_by_emp[emp_id].add(work_date)
                    emp_shift_on_date[(emp_id, work_date)] = rule.shift_type
                    entries_today_by_emp[emp_id] += 1
                    selected.append(emp_id)

            if len(selected) < req_staff:
                conflict_type, message, blocker_emp_id = classify_gap_conflict(
                    ctx, brand, process.code, work_date, assigned_ids,
                    len(selected), req_staff, brand_count_by_emp, all_leaves,
                )
                backups = find_backup_candidates(
                    ctx, brand, rule.process_id, rule.shift_type, work_date,
                    working_dates_by_emp, set(selected), all_leaves,
                )
                conflicts.append(
                    PlannedConflict(
                        roster_month=month, work_date=work_date, brand_id=rule.brand_id,
                        process_id=rule.process_id, employee_id=blocker_emp_id,
                        conflict_type=conflict_type, severity=ConflictSeverity.MANDATORY,
                        message=message, suggested_resolution=format_backup_resolution(backups),
                    )
                )

        for emp in sorted(ctx.employees.values(), key=lambda e: e.id):
            if (
                emp.is_active
                and entries_today_by_emp.get(emp.id, 0) == 0
                and emp.id not in manual_emps_by_date.get(work_date, set())
            ):
                entries.append(build_idle_or_off_entry(ctx, emp, month, work_date, all_leaves))

    return SchedulePlan(month=month, entries=entries, conflicts=conflicts)


def generate_monthly_roster(
    db: Session,
    month: str,
    force_regenerate: bool = True,
    preserve_manual_overrides: bool = False,
) -> RosterGenerateResponse:
    """Persist deterministic monthly roster entries and detected conflicts into SQLite."""
    from app.engine.reconcile import reconcile_date_conflicts
    from app.engine.validator import build_coverage_matrix, compute_roster_summary

    month_dates = parse_month_dates(month)
    ctx = load_engine_context(db)

    existing_entries = db.query(RosterEntry).filter(RosterEntry.roster_month == month).all()
    if existing_entries and not force_regenerate:
        existing_conflicts = (
            db.query(RosterConflict)
            .filter(RosterConflict.roster_month == month)
            .order_by(RosterConflict.work_date, RosterConflict.id)
            .all()
        )
        coverage = build_coverage_matrix(ctx, month, existing_entries)
        summary = compute_roster_summary(month, existing_entries, existing_conflicts, coverage)
        return RosterGenerateResponse(
            summary=summary,
            conflicts=[RosterConflictRead.model_validate(c) for c in existing_conflicts],
        )

    preserved_manual: list[RosterEntry] = []
    if preserve_manual_overrides:
        preserved_manual = (
            db.query(RosterEntry)
            .filter(
                RosterEntry.roster_month == month,
                RosterEntry.is_manual_override == True,  # noqa: E712
            )
            .all()
        )
        db.query(RosterEntry).filter(
            RosterEntry.roster_month == month,
            RosterEntry.is_manual_override == False,  # noqa: E712
        ).delete()
    else:
        db.query(RosterEntry).filter(RosterEntry.roster_month == month).delete()

    db.query(RosterConflict).filter(RosterConflict.roster_month == month).delete()
    db.flush()

    plan = run_schedule_in_memory(ctx, month, manual_entries=preserved_manual)
    db.add_all(
        [
            RosterEntry(
                roster_month=item.roster_month, work_date=item.work_date,
                employee_id=item.employee_id, brand_id=item.brand_id,
                process_id=item.process_id, status=item.status,
                is_manual_override=False, notes=item.notes,
            )
            for item in plan.entries
        ]
    )
    db.add_all(
        [
            RosterConflict(
                roster_month=c.roster_month, work_date=c.work_date,
                brand_id=c.brand_id, process_id=c.process_id,
                employee_id=c.employee_id, conflict_type=c.conflict_type,
                severity=c.severity, message=c.message,
                suggested_resolution=c.suggested_resolution, is_resolved=False,
            )
            for c in plan.conflicts
        ]
    )
    db.flush()

    if preserved_manual:
        for work_date in {item.work_date for item in preserved_manual if item.work_date in month_dates}:
            reconcile_date_conflicts(db, ctx, month, work_date)

    db.commit()

    persisted_conflicts = (
        db.query(RosterConflict)
        .filter(RosterConflict.roster_month == month)
        .order_by(RosterConflict.work_date, RosterConflict.id)
        .all()
    )
    persisted_entries = db.query(RosterEntry).filter(RosterEntry.roster_month == month).all()
    coverage = build_coverage_matrix(ctx, month, persisted_entries)
    summary = compute_roster_summary(month, persisted_entries, persisted_conflicts, coverage)
    return RosterGenerateResponse(
        summary=summary,
        conflicts=[RosterConflictRead.model_validate(c) for c in persisted_conflicts],
    )
