from collections import defaultdict
from datetime import date
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.engine import (
    build_coverage_matrix,
    compute_roster_summary,
    create_entry_with_impact,
    delete_entry_with_impact,
    find_backup_candidates,
    generate_monthly_roster,
    load_engine_context,
    parse_month_dates,
    simulate_roster_change,
    update_entry_with_impact,
)
from app.enums import RosterStatus
from app.exceptions import ResourceNotFoundError
from app.models import RosterConflict, RosterEntry
from app.routes.roster_views import build_roster_view
from app.schemas import (
    BackupCandidate,
    RosterConflictRead,
    RosterEditImpactResponse,
    RosterEntryCreate,
    RosterEntryRead,
    RosterEntryUpdate,
    RosterGenerateRequest,
    RosterGenerateResponse,
    RosterQueryResponse,
    SimulateChangeRequest,
    SimulateChangeResponse,
)

router = APIRouter(prefix="/api/roster", tags=["Roster & Scheduling"])


@router.post("/generate", response_model=RosterGenerateResponse)
def generate_roster(
    payload: RosterGenerateRequest, db: Session = Depends(get_db)
) -> RosterGenerateResponse:
    return generate_monthly_roster(
        db=db,
        month=payload.month,
        force_regenerate=payload.force_regenerate,
        preserve_manual_overrides=payload.preserve_manual_overrides,
    )


@router.get("", response_model=RosterQueryResponse)
def get_roster(
    month: str,
    pod_id: int | None = None,
    brand_id: int | None = None,
    process_id: int | None = None,
    employee_id: int | None = None,
    db: Session = Depends(get_db),
) -> RosterQueryResponse:
    parse_month_dates(month)
    ctx = load_engine_context(db)

    all_entries = (
        db.query(RosterEntry)
        .filter(RosterEntry.roster_month == month)
        .order_by(RosterEntry.work_date, RosterEntry.employee_id, RosterEntry.id)
        .all()
    )
    filtered_entries = []
    for entry in all_entries:
        emp = ctx.employees.get(entry.employee_id)
        if pod_id is not None and (emp is None or emp.pod_id != pod_id):
            continue
        if brand_id is not None and entry.brand_id != brand_id:
            continue
        if process_id is not None and entry.process_id != process_id:
            continue
        if employee_id is not None and entry.employee_id != employee_id:
            continue
        filtered_entries.append(entry)

    conflicts_query = db.query(RosterConflict).filter(RosterConflict.roster_month == month)
    if brand_id is not None:
        conflicts_query = conflicts_query.filter(RosterConflict.brand_id == brand_id)
    if process_id is not None:
        conflicts_query = conflicts_query.filter(RosterConflict.process_id == process_id)
    if employee_id is not None:
        conflicts_query = conflicts_query.filter(RosterConflict.employee_id == employee_id)
    if pod_id is not None:
        pod_brand_ids = [b.id for b in ctx.brands.values() if b.pod_id == pod_id]
        conflicts_query = conflicts_query.filter(RosterConflict.brand_id.in_(pod_brand_ids))
    conflicts = (
        conflicts_query.order_by(
            RosterConflict.is_resolved, RosterConflict.work_date, RosterConflict.id
        ).all()
    )

    coverage = build_coverage_matrix(
        ctx, month, all_entries, pod_id=pod_id, brand_id=brand_id, process_id=process_id
    )
    summary = compute_roster_summary(month, filtered_entries, conflicts, coverage)
    return RosterQueryResponse(
        month=month,
        entries=[RosterEntryRead.model_validate(e) for e in filtered_entries],
        conflicts=[RosterConflictRead.model_validate(c) for c in conflicts],
        coverage=coverage,
        summary=summary,
    )


@router.get("/views/{view_type}")
def get_roster_view(
    view_type: str,
    month: str,
    pod_id: int | None = None,
    brand_id: int | None = None,
    process_id: int | None = None,
    employee_id: int | None = None,
    db: Session = Depends(get_db),
) -> dict:
    return build_roster_view(
        db=db,
        view_type=view_type,
        month=month,
        pod_id=pod_id,
        brand_id=brand_id,
        process_id=process_id,
        employee_id=employee_id,
    )


@router.patch("/entries/{entry_id}", response_model=RosterEditImpactResponse)
def patch_roster_entry(
    entry_id: int, payload: RosterEntryUpdate, db: Session = Depends(get_db)
) -> RosterEditImpactResponse:
    return update_entry_with_impact(db=db, entry_id=entry_id, payload=payload)


@router.post("/entries", response_model=RosterEditImpactResponse, status_code=201)
def create_roster_entry(
    payload: RosterEntryCreate, db: Session = Depends(get_db)
) -> RosterEditImpactResponse:
    return create_entry_with_impact(db=db, payload=payload)


@router.delete("/entries/{entry_id}", response_model=RosterEditImpactResponse)
def delete_roster_entry(
    entry_id: int, db: Session = Depends(get_db)
) -> RosterEditImpactResponse:
    return delete_entry_with_impact(db=db, entry_id=entry_id)


@router.post("/simulate-change", response_model=SimulateChangeResponse)
def simulate_change(
    payload: SimulateChangeRequest, db: Session = Depends(get_db)
) -> SimulateChangeResponse:
    return simulate_roster_change(db=db, payload=payload)


@router.get("/backups", response_model=list[BackupCandidate])
def get_backup_recommendations(
    work_date: date,
    brand_id: int,
    process_id: int,
    db: Session = Depends(get_db),
) -> list[BackupCandidate]:
    ctx = load_engine_context(db)
    brand = ctx.brands.get(brand_id)
    if brand is None:
        raise ResourceNotFoundError("Brand", brand_id)
    if process_id not in ctx.processes:
        raise ResourceNotFoundError("Process", process_id)

    month = work_date.strftime("%Y-%m")
    month_entries = db.query(RosterEntry).filter(RosterEntry.roster_month == month).all()
    working_dates_by_emp: dict[int, set[date]] = defaultdict(set)
    already_assigned: set[int] = set()
    for item in month_entries:
        if item.status == RosterStatus.WORKING and item.brand_id is not None:
            working_dates_by_emp[item.employee_id].add(item.work_date)
        if (
            item.work_date == work_date
            and item.status == RosterStatus.WORKING
            and item.brand_id == brand_id
            and item.process_id == process_id
        ):
            already_assigned.add(item.employee_id)

    rule = next(
        (r for r in ctx.rules if r.brand_id == brand_id and r.process_id == process_id),
        None,
    )
    shift_type = rule.shift_type if rule is not None else "DAY"
    return find_backup_candidates(
        ctx=ctx,
        brand=brand,
        process_id=process_id,
        rule_shift_type=shift_type,
        work_date=work_date,
        working_dates_by_emp=working_dates_by_emp,
        already_assigned_ids=already_assigned,
        all_leaves=ctx.approved_leaves,
        limit=5,
    )
