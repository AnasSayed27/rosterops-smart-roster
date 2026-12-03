from collections import defaultdict
from datetime import date
from sqlalchemy.orm import Session

from app.engine.backup import find_backup_candidates
from app.engine.calendar_rules import (
    is_rule_operating_day,
    load_engine_context,
    parse_month_dates,
)
from app.engine.scheduler import run_schedule_in_memory
from app.enums import LeaveStatus, RosterStatus
from app.exceptions import ResourceNotFoundError, ValidationRuleError
from app.models import BrandProcessRule, Employee, LeaveRequest, RosterEntry
from app.schemas import (
    SimulateChangeRequest,
    SimulateChangeResponse,
    SimulationImpactItem,
)


def _baseline_maps(
    db: Session, ctx, month: str
) -> dict[tuple[date, int, int], list[int]]:
    persisted = db.query(RosterEntry).filter(RosterEntry.roster_month == month).all()
    staff_map: dict[tuple[date, int, int], list[int]] = defaultdict(list)
    if persisted:
        for entry in persisted:
            if (
                entry.status == RosterStatus.WORKING
                and entry.brand_id is not None
                and entry.process_id is not None
            ):
                key = (entry.work_date, entry.brand_id, entry.process_id)
                if entry.employee_id not in staff_map[key]:
                    staff_map[key].append(entry.employee_id)
        return staff_map

    baseline_plan = run_schedule_in_memory(ctx, month)
    for item in baseline_plan.entries:
        if (
            item.status == RosterStatus.WORKING
            and item.brand_id is not None
            and item.process_id is not None
        ):
            key = (item.work_date, item.brand_id, item.process_id)
            if item.employee_id not in staff_map[key]:
                staff_map[key].append(item.employee_id)
    return staff_map


def simulate_roster_change(
    db: Session, payload: SimulateChangeRequest
) -> SimulateChangeResponse:
    """
    Simulate an employee unavailability window or brand rule change in-memory
    without mutating persisted roster rows, surfacing gaps and team absorption.
    """
    month_dates = parse_month_dates(payload.month)
    ctx = load_engine_context(db)

    has_leave_sim = payload.employee_id is not None
    has_rule_sim = payload.rule_id is not None
    if not has_leave_sim and not has_rule_sim:
        raise ValidationRuleError(
            "Provide either employee_id (+ start_date, end_date) or rule_id to simulate."
        )

    extra_leaves: list[LeaveRequest] = []
    target_emp: Employee | None = None
    if has_leave_sim:
        target_emp = ctx.employees.get(payload.employee_id)
        if target_emp is None:
            raise ResourceNotFoundError("Employee", payload.employee_id)
        if payload.start_date is None or payload.end_date is None:
            raise ValidationRuleError(
                "start_date and end_date are required when simulating employee unavailability."
            )
        if payload.end_date < payload.start_date:
            raise ValidationRuleError("end_date must be on or after start_date.")
        extra_leaves.append(
            LeaveRequest(
                employee_id=payload.employee_id,
                start_date=payload.start_date,
                end_date=payload.end_date,
                leave_type=payload.leave_type,
                status=LeaveStatus.APPROVED,
                reason="What-If Simulation",
            )
        )

    rule_overrides = {}
    target_rule: BrandProcessRule | None = None
    if has_rule_sim:
        target_rule = next((r for r in ctx.rules if r.id == payload.rule_id), None)
        if target_rule is None:
            raise ResourceNotFoundError("BrandProcessRule", payload.rule_id)
        rule_overrides[target_rule.id] = (
            payload.new_calendar_type,
            payload.new_min_staff,
            payload.new_custom_working_days,
        )

    baseline_staff = _baseline_maps(db, ctx, payload.month)
    sim_plan = run_schedule_in_memory(
        ctx, payload.month, extra_leaves=extra_leaves, rule_overrides=rule_overrides
    )

    sim_staff: dict[tuple[date, int, int], list[int]] = defaultdict(list)
    sim_working_dates_by_emp: dict[int, set[date]] = defaultdict(set)
    for item in sim_plan.entries:
        if (
            item.status == RosterStatus.WORKING
            and item.brand_id is not None
            and item.process_id is not None
        ):
            key = (item.work_date, item.brand_id, item.process_id)
            if item.employee_id not in sim_staff[key]:
                sim_staff[key].append(item.employee_id)
            sim_working_dates_by_emp[item.employee_id].add(item.work_date)

    emp_pairs = {
        (a.brand_id, a.process_id)
        for a in ctx.assignments
        if target_emp is not None and a.employee_id == target_emp.id
    }
    all_leaves = list(ctx.approved_leaves) + extra_leaves

    impacts: list[SimulationImpactItem] = []
    affected_dates: set[date] = set()
    new_gap_count = 0
    absorbed_count = 0

    for work_date in month_dates:
        if has_leave_sim and not (payload.start_date <= work_date <= payload.end_date):
            continue

        for rule in ctx.rules:
            brand = ctx.brands.get(rule.brand_id)
            if brand is None or not brand.is_active:
                continue
            is_emp_pair = has_leave_sim and (rule.brand_id, rule.process_id) in emp_pairs
            is_target_rule = has_rule_sim and rule.id == payload.rule_id
            if not is_emp_pair and not is_target_rule:
                continue

            ov_cal, ov_staff, ov_custom = rule_overrides.get(rule.id, (None, None, None))
            cal_type = ov_cal or rule.calendar_type
            custom_days = ov_custom if ov_custom is not None else rule.custom_working_days
            req_staff = ov_staff or rule.min_staff
            is_op = is_rule_operating_day(
                cal_type, custom_days, work_date, ctx.holiday_dates
            )
            if not is_op:
                continue

            key = (work_date, rule.brand_id, rule.process_id)
            prev_ids = baseline_staff.get(key, [])
            sim_ids = sim_staff.get(key, [])
            was_op = is_rule_operating_day(
                rule.calendar_type, rule.custom_working_days, work_date, ctx.holiday_dates
            )
            if is_emp_pair and target_emp.id not in prev_ids and len(sim_ids) == len(prev_ids):
                continue
            if (
                is_target_rule
                and was_op == is_op
                and len(prev_ids) == len(sim_ids)
                and req_staff == rule.min_staff
            ):
                continue

            affected_dates.add(work_date)
            absorbed = len(sim_ids) >= req_staff
            if absorbed:
                absorbed_count += 1
                backups = []
                msg = (
                    f"{brand.name} ({brand.code}) {ctx.processes[rule.process_id].code} on {work_date}: "
                    f"covered ({len(sim_ids)}/{req_staff}) — absorbed by remaining team."
                )
            else:
                new_gap_count += 1
                backups = find_backup_candidates(
                    ctx=ctx,
                    brand=brand,
                    process_id=rule.process_id,
                    rule_shift_type=rule.shift_type,
                    work_date=work_date,
                    working_dates_by_emp=sim_working_dates_by_emp,
                    already_assigned_ids=set(sim_ids),
                    all_leaves=all_leaves,
                )
                msg = (
                    f"{brand.name} ({brand.code}) {ctx.processes[rule.process_id].code} on {work_date}: "
                    f"gap ({len(sim_ids)}/{req_staff} staff). Requires backup."
                )

            impacts.append(
                SimulationImpactItem(
                    work_date=work_date,
                    brand_id=brand.id,
                    brand_code=brand.code,
                    brand_name=brand.name,
                    process_id=rule.process_id,
                    process_code=ctx.processes[rule.process_id].code,
                    previous_staff=len(prev_ids),
                    simulated_staff=len(sim_ids),
                    required_staff=req_staff,
                    absorbed_by_team=absorbed,
                    backup_candidates=backups,
                    message=msg,
                )
            )

    return SimulateChangeResponse(
        month=payload.month,
        affected_days=len(affected_dates),
        new_gap_count=new_gap_count,
        absorbed_count=absorbed_count,
        impacts=impacts,
    )
