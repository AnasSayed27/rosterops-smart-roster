from collections import defaultdict
from sqlalchemy.orm import Session

from app.engine.calendar_rules import EngineContext, load_engine_context, parse_month_dates
from app.engine.validator import build_coverage_matrix, compute_roster_summary
from app.exceptions import ValidationRuleError
from app.models import RosterConflict, RosterEntry
from app.routes.roster_view_details import (
    build_employee_view,
    build_process_view,
    serialize_conflicts,
    serialize_coverage,
    serialize_entries,
)
from app.schemas import CoverageCell


def _company_view(
    ctx: EngineContext,
    month: str,
    dates: list,
    entries: list[RosterEntry],
    conflicts: list[RosterConflict],
    coverage: list[CoverageCell],
) -> dict:
    by_emp: dict[int, list[RosterEntry]] = defaultdict(list)
    for e in entries:
        by_emp[e.employee_id].append(e)

    pods_payload = []
    for pod in sorted(ctx.pods.values(), key=lambda p: p.id):
        pod_emps = [e for e in ctx.employees.values() if e.pod_id == pod.id and e.is_active]
        pod_emps.sort(key=lambda e: (0 if e.is_pod_lead else 1, e.id))
        pods_payload.append(
            {
                "pod_id": pod.id,
                "pod_name": pod.name,
                "lead_employee_id": pod.lead_employee_id,
                "lead_name": pod.lead_name,
                "employees": [
                    {
                        "employee_id": emp.id,
                        "name": emp.name,
                        "role": emp.role,
                        "is_pod_lead": emp.is_pod_lead,
                        "weekly_off_days": emp.weekly_off_days,
                        "entries": serialize_entries(by_emp.get(emp.id, [])),
                    }
                    for emp in pod_emps
                ],
            }
        )
    summary = compute_roster_summary(month, entries, conflicts, coverage)
    return {
        "view_type": "company",
        "month": month,
        "dates": [d.isoformat() for d in dates],
        "summary": summary.model_dump(mode="json"),
        "pods": pods_payload,
        "conflicts": serialize_conflicts(conflicts),
    }


def _pod_view(
    ctx: EngineContext,
    month: str,
    dates: list,
    entries: list[RosterEntry],
    conflicts: list[RosterConflict],
    pod_id: int | None,
) -> dict:
    pods = (
        [ctx.pods[pod_id]]
        if pod_id and pod_id in ctx.pods
        else sorted(ctx.pods.values(), key=lambda p: p.id)
    )
    by_emp: dict[int, list[RosterEntry]] = defaultdict(list)
    for e in entries:
        by_emp[e.employee_id].append(e)

    items = []
    for pod in pods:
        pod_cov = build_coverage_matrix(ctx, month, entries, pod_id=pod.id)
        op_cells = [c for c in pod_cov if c.is_operating_day]
        gap_cells = [c for c in op_cells if c.status == "GAP"]
        pod_brand_ids = {b.id for b in ctx.brands.values() if b.pod_id == pod.id}
        pod_conflicts = [
            c for c in conflicts if c.brand_id in pod_brand_ids and not c.is_resolved
        ]
        pod_emps = sorted(
            [e for e in ctx.employees.values() if e.pod_id == pod.id and e.is_active],
            key=lambda e: (0 if e.is_pod_lead else 1, e.id),
        )
        items.append(
            {
                "pod_id": pod.id,
                "pod_name": pod.name,
                "lead_employee_id": pod.lead_employee_id,
                "lead_name": pod.lead_name,
                "description": pod.description,
                "operating_slots": len(op_cells),
                "gap_slots": len(gap_cells),
                "coverage_rate": round(
                    ((len(op_cells) - len(gap_cells)) / len(op_cells)) * 100.0, 2
                )
                if op_cells
                else 100.0,
                "employees": [
                    {
                        "employee_id": emp.id,
                        "name": emp.name,
                        "role": emp.role,
                        "is_pod_lead": emp.is_pod_lead,
                        "entries": serialize_entries(by_emp.get(emp.id, [])),
                    }
                    for emp in pod_emps
                ],
                "coverage": serialize_coverage(pod_cov),
                "conflicts": serialize_conflicts(pod_conflicts),
            }
        )
    return {
        "view_type": "pod",
        "month": month,
        "dates": [d.isoformat() for d in dates],
        "pods": items,
    }


def _brand_view(
    ctx: EngineContext,
    month: str,
    dates: list,
    entries: list[RosterEntry],
    conflicts: list[RosterConflict],
    pod_id: int | None,
    brand_id: int | None,
) -> dict:
    brands = [
        b
        for b in sorted(ctx.brands.values(), key=lambda x: x.id)
        if b.is_active
        and (pod_id is None or b.pod_id == pod_id)
        and (brand_id is None or b.id == brand_id)
    ]
    items = []
    for brand in brands:
        brand_rules = [r for r in ctx.rules if r.brand_id == brand.id]
        brand_assigns = [a for a in ctx.assignments if a.brand_id == brand.id]
        cov = build_coverage_matrix(ctx, month, entries, brand_id=brand.id)
        brand_conflicts = [
            c for c in conflicts if c.brand_id == brand.id and not c.is_resolved
        ]
        items.append(
            {
                "brand_id": brand.id,
                "brand_name": brand.name,
                "brand_code": brand.code,
                "pod_id": brand.pod_id,
                "pod_name": ctx.pods[brand.pod_id].name,
                "tier": brand.tier,
                "rules": [
                    {
                        "rule_id": r.id,
                        "process_id": r.process_id,
                        "process_code": ctx.processes[r.process_id].code,
                        "calendar_type": r.calendar_type.value,
                        "custom_working_days": r.custom_working_days,
                        "min_staff": r.min_staff,
                        "priority": r.priority,
                    }
                    for r in brand_rules
                ],
                "assigned_staff": [
                    {
                        "employee_id": a.employee_id,
                        "employee_name": ctx.employees[a.employee_id].name,
                        "process_id": a.process_id,
                        "process_code": ctx.processes[a.process_id].code,
                        "is_primary": a.is_primary,
                    }
                    for a in brand_assigns
                ],
                "coverage": serialize_coverage(cov),
                "conflicts": serialize_conflicts(brand_conflicts),
            }
        )
    return {
        "view_type": "brand",
        "month": month,
        "dates": [d.isoformat() for d in dates],
        "brands": items,
    }


def build_roster_view(
    db: Session,
    view_type: str,
    month: str,
    pod_id: int | None = None,
    brand_id: int | None = None,
    process_id: int | None = None,
    employee_id: int | None = None,
) -> dict:
    """Build stakeholder-specific monthly roster projections across 5 operational views."""
    dates = parse_month_dates(month)
    ctx = load_engine_context(db)
    entries = (
        db.query(RosterEntry)
        .filter(RosterEntry.roster_month == month)
        .order_by(RosterEntry.work_date, RosterEntry.employee_id, RosterEntry.id)
        .all()
    )
    conflicts = (
        db.query(RosterConflict)
        .filter(RosterConflict.roster_month == month)
        .order_by(RosterConflict.work_date, RosterConflict.id)
        .all()
    )

    if view_type == "company":
        coverage = build_coverage_matrix(ctx, month, entries)
        return _company_view(ctx, month, dates, entries, conflicts, coverage)
    if view_type == "pod":
        return _pod_view(ctx, month, dates, entries, conflicts, pod_id)
    if view_type == "brand":
        return _brand_view(ctx, month, dates, entries, conflicts, pod_id, brand_id)
    if view_type == "process":
        return build_process_view(ctx, month, dates, entries, process_id)
    if view_type == "employee":
        return build_employee_view(ctx, month, dates, entries, pod_id, employee_id)
    raise ValidationRuleError(
        f"Invalid view_type '{view_type}'. Expected one of: company, pod, brand, process, employee."
    )
