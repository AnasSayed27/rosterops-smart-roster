from collections import defaultdict
from datetime import date

from app.engine.calendar_rules import (
    EngineContext,
    is_rule_operating_day,
    parse_month_dates,
)
from app.engine.date_validator import validate_date_conflicts
from app.enums import ConflictSeverity, RosterStatus
from app.models import RosterConflict, RosterEntry
from app.schemas import CoverageCell, RosterGenerateSummary


def build_coverage_matrix(
    ctx: EngineContext,
    month: str,
    entries: list[RosterEntry],
    pod_id: int | None = None,
    brand_id: int | None = None,
    process_id: int | None = None,
) -> list[CoverageCell]:
    """Compute per-day brand-process staffing coverage against operating rules."""
    dates = parse_month_dates(month)
    assigned_map: dict[tuple[date, int, int], list[int]] = defaultdict(list)
    for entry in entries:
        if (
            entry.status == RosterStatus.WORKING
            and entry.brand_id is not None
            and entry.process_id is not None
        ):
            key = (entry.work_date, entry.brand_id, entry.process_id)
            if entry.employee_id not in assigned_map[key]:
                assigned_map[key].append(entry.employee_id)

    cells: list[CoverageCell] = []
    filtered_rules = []
    for rule in ctx.rules:
        brand = ctx.brands.get(rule.brand_id)
        if brand is None or not brand.is_active:
            continue
        if pod_id is not None and brand.pod_id != pod_id:
            continue
        if brand_id is not None and brand.id != brand_id:
            continue
        if process_id is not None and rule.process_id != process_id:
            continue
        filtered_rules.append(rule)

    filtered_rules.sort(key=lambda r: (r.brand_id, r.process_id))
    for work_date in dates:
        for rule in filtered_rules:
            brand = ctx.brands[rule.brand_id]
            process = ctx.processes[rule.process_id]
            is_op = is_rule_operating_day(
                rule.calendar_type,
                rule.custom_working_days,
                work_date,
                ctx.holiday_dates,
            )
            emp_ids = assigned_map.get((work_date, rule.brand_id, rule.process_id), [])
            req_staff = rule.min_staff if is_op else 0
            if not is_op:
                status = "OFF_DAY"
            elif len(emp_ids) >= req_staff:
                status = "ADEQUATE"
            else:
                status = "GAP"

            cells.append(
                CoverageCell(
                    work_date=work_date,
                    brand_id=brand.id,
                    brand_code=brand.code,
                    brand_name=brand.name,
                    process_id=process.id,
                    process_code=process.code,
                    required_staff=req_staff,
                    assigned_staff=len(emp_ids),
                    is_operating_day=is_op,
                    status=status,
                    assigned_employee_ids=emp_ids,
                )
            )
    return cells


def compute_roster_summary(
    month: str,
    entries: list[RosterEntry],
    conflicts: list[RosterConflict],
    coverage: list[CoverageCell],
) -> RosterGenerateSummary:
    """Summarize total entries, active conflicts, and operating-slot coverage rate."""
    active_conflicts = [c for c in conflicts if not c.is_resolved]
    mandatory = sum(1 for c in active_conflicts if c.severity == ConflictSeverity.MANDATORY)
    preference = sum(1 for c in active_conflicts if c.severity == ConflictSeverity.PREFERENCE)
    operating_cells = [cell for cell in coverage if cell.is_operating_day]
    met_cells = sum(
        1 for cell in operating_cells if cell.assigned_staff >= cell.required_staff
    )
    coverage_rate = (
        round((met_cells / len(operating_cells)) * 100.0, 2)
        if operating_cells
        else 100.0
    )
    working_entries = sum(
        1 for e in entries if e.status == RosterStatus.WORKING and e.brand_id is not None
    )
    return RosterGenerateSummary(
        month=month,
        total_entries=len(entries),
        working_entries=working_entries,
        conflict_count=len(active_conflicts),
        mandatory_conflicts=mandatory,
        preference_conflicts=preference,
        coverage_rate=coverage_rate,
    )


__all__ = [
    "build_coverage_matrix",
    "compute_roster_summary",
    "validate_date_conflicts",
]
