from collections import defaultdict
from sqlalchemy.orm import Session

from app.engine.calendar_rules import EngineContext
from app.engine.validator import build_coverage_matrix
from app.enums import RosterStatus
from app.models import RosterConflict, RosterEntry
from app.schemas import CoverageCell, RosterConflictRead, RosterEntryRead


def serialize_entries(entries: list[RosterEntry]) -> list[dict]:
    return [RosterEntryRead.model_validate(e).model_dump(mode="json") for e in entries]


def serialize_conflicts(conflicts: list[RosterConflict]) -> list[dict]:
    return [RosterConflictRead.model_validate(c).model_dump(mode="json") for c in conflicts]


def serialize_coverage(cells: list[CoverageCell]) -> list[dict]:
    return [c.model_dump(mode="json") for c in cells]


def build_process_view(
    ctx: EngineContext,
    month: str,
    dates: list,
    entries: list[RosterEntry],
    process_id: int | None,
) -> dict:
    procs = [
        p
        for p in sorted(ctx.processes.values(), key=lambda x: x.id)
        if process_id is None or p.id == process_id
    ]
    items = []
    for proc in procs:
        cov = build_coverage_matrix(ctx, month, entries, process_id=proc.id)
        op_cells = [c for c in cov if c.is_operating_day]
        gap_cells = [c for c in op_cells if c.status == "GAP"]
        items.append(
            {
                "process_id": proc.id,
                "process_name": proc.name,
                "process_code": proc.code,
                "operating_slots": len(op_cells),
                "gap_slots": len(gap_cells),
                "coverage": serialize_coverage(cov),
            }
        )
    return {
        "view_type": "process",
        "month": month,
        "dates": [d.isoformat() for d in dates],
        "processes": items,
    }


def build_employee_view(
    ctx: EngineContext,
    month: str,
    dates: list,
    entries: list[RosterEntry],
    pod_id: int | None,
    employee_id: int | None,
) -> dict:
    emps = [
        e
        for e in sorted(ctx.employees.values(), key=lambda x: x.id)
        if e.is_active
        and (pod_id is None or e.pod_id == pod_id)
        and (employee_id is None or e.id == employee_id)
    ]
    by_emp: dict[int, list[RosterEntry]] = defaultdict(list)
    for e in entries:
        by_emp[e.employee_id].append(e)

    items = []
    for emp in emps:
        emp_entries = by_emp.get(emp.id, [])
        brand_work_dates = {
            e.work_date
            for e in emp_entries
            if e.status == RosterStatus.WORKING and e.brand_id is not None
        }
        all_work_dates = {
            e.work_date for e in emp_entries if e.status == RosterStatus.WORKING
        }
        off_dates = {
            e.work_date for e in emp_entries if e.status == RosterStatus.WEEKLY_OFF
        }
        leave_dates = {
            e.work_date
            for e in emp_entries
            if e.status in (RosterStatus.PLANNED_LEAVE, RosterStatus.COMP_OFF)
        }
        holiday_dates = {
            e.work_date for e in emp_entries if e.status == RosterStatus.PUBLIC_HOLIDAY
        }
        emp_assigns = [a for a in ctx.assignments if a.employee_id == emp.id]
        items.append(
            {
                "employee_id": emp.id,
                "name": emp.name,
                "role": emp.role,
                "pod_id": emp.pod_id,
                "pod_name": ctx.pods[emp.pod_id].name,
                "is_pod_lead": emp.is_pod_lead,
                "weekly_off_days": emp.weekly_off_days,
                "preferred_off_days": emp.preferred_off_days,
                "assignments": [
                    {
                        "brand_id": a.brand_id,
                        "brand_code": ctx.brands[a.brand_id].code,
                        "brand_name": ctx.brands[a.brand_id].name,
                        "process_id": a.process_id,
                        "process_code": ctx.processes[a.process_id].code,
                        "is_primary": a.is_primary,
                    }
                    for a in emp_assigns
                ],
                "metrics": {
                    "working_days": len(all_work_dates),
                    "brand_assigned_days": len(brand_work_dates),
                    "weekly_off_days_count": len(off_dates),
                    "leave_days_count": len(leave_dates),
                    "holiday_days_count": len(holiday_dates),
                    "utilization_pct": round(
                        (len(brand_work_dates) / len(dates)) * 100.0, 1
                    )
                    if dates
                    else 0.0,
                },
                "entries": serialize_entries(emp_entries),
            }
        )
    return {
        "view_type": "employee",
        "month": month,
        "dates": [d.isoformat() for d in dates],
        "employees": items,
    }
