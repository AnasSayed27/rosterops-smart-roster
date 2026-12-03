from sqlalchemy.orm import Session

from app.engine.assigner import build_idle_or_off_entry
from app.engine.calendar_rules import load_engine_context, parse_month_dates
from app.engine.reconcile import reconcile_date_conflicts, validate_edit_fields
from app.enums import RosterStatus
from app.exceptions import DuplicateAssignmentError, ResourceNotFoundError
from app.models import Employee, RosterEntry
from app.schemas import (
    RosterConflictRead,
    RosterEditImpactResponse,
    RosterEntryCreate,
    RosterEntryRead,
    RosterEntryUpdate,
)


def update_entry_with_impact(
    db: Session, entry_id: int, payload: RosterEntryUpdate
) -> RosterEditImpactResponse:
    """Apply a manual roster cell edit and immediately recalculate date conflicts."""
    entry = db.get(RosterEntry, entry_id)
    if entry is None:
        raise ResourceNotFoundError("RosterEntry", entry_id)

    ctx = load_engine_context(db)
    new_status = payload.status if payload.status is not None else entry.status
    if new_status != RosterStatus.WORKING:
        new_brand_id = None
        new_process_id = None
    else:
        new_brand_id = (
            payload.brand_id if "brand_id" in payload.model_fields_set else entry.brand_id
        )
        new_process_id = (
            payload.process_id
            if "process_id" in payload.model_fields_set
            else entry.process_id
        )

    validate_edit_fields(
        db=db,
        ctx=ctx,
        employee_id=entry.employee_id,
        work_date=entry.work_date,
        roster_month=entry.roster_month,
        status=new_status,
        brand_id=new_brand_id,
        process_id=new_process_id,
    )

    if new_status == RosterStatus.WORKING and new_brand_id is not None:
        dup = (
            db.query(RosterEntry)
            .filter(
                RosterEntry.id != entry.id,
                RosterEntry.work_date == entry.work_date,
                RosterEntry.employee_id == entry.employee_id,
                RosterEntry.brand_id == new_brand_id,
                RosterEntry.process_id == new_process_id,
                RosterEntry.status == RosterStatus.WORKING,
            )
            .first()
        )
        if dup is not None:
            raise DuplicateAssignmentError(
                "An identical roster entry already exists for this employee on this date."
            )
        standby_rows = (
            db.query(RosterEntry)
            .filter(
                RosterEntry.id != entry.id,
                RosterEntry.work_date == entry.work_date,
                RosterEntry.employee_id == entry.employee_id,
                RosterEntry.brand_id.is_(None),
                RosterEntry.status == RosterStatus.WORKING,
            )
            .all()
        )
        for row in standby_rows:
            db.delete(row)
    elif new_status != RosterStatus.WORKING:
        # Keep non-working day status consistent by removing any other entries on that date.
        other_rows = (
            db.query(RosterEntry)
            .filter(
                RosterEntry.id != entry.id,
                RosterEntry.work_date == entry.work_date,
                RosterEntry.employee_id == entry.employee_id,
            )
            .all()
        )
        for row in other_rows:
            db.delete(row)

    entry.status = new_status
    entry.brand_id = new_brand_id
    entry.process_id = new_process_id
    entry.is_manual_override = payload.is_manual_override
    if "notes" in payload.model_fields_set:
        entry.notes = payload.notes
    db.flush()

    active_conflicts, newly_introduced, resolved_count = reconcile_date_conflicts(
        db, ctx, entry.roster_month, entry.work_date
    )
    db.commit()
    db.refresh(entry)
    return RosterEditImpactResponse(
        entry=RosterEntryRead.model_validate(entry),
        conflicts=[RosterConflictRead.model_validate(c) for c in active_conflicts],
        newly_introduced_conflicts=[
            RosterConflictRead.model_validate(c) for c in newly_introduced
        ],
        resolved_conflicts=resolved_count,
    )


def create_entry_with_impact(
    db: Session, payload: RosterEntryCreate
) -> RosterEditImpactResponse:
    """Add a manual roster assignment (e.g. backup coverage) and re-validate conflicts."""
    parse_month_dates(payload.roster_month)
    if db.get(Employee, payload.employee_id) is None:
        raise ResourceNotFoundError("Employee", payload.employee_id)

    ctx = load_engine_context(db)
    validate_edit_fields(
        db=db,
        ctx=ctx,
        employee_id=payload.employee_id,
        work_date=payload.work_date,
        roster_month=payload.roster_month,
        status=payload.status,
        brand_id=payload.brand_id,
        process_id=payload.process_id,
    )

    duplicate = (
        db.query(RosterEntry)
        .filter(
            RosterEntry.work_date == payload.work_date,
            RosterEntry.employee_id == payload.employee_id,
            RosterEntry.brand_id == payload.brand_id,
            RosterEntry.process_id == payload.process_id,
            RosterEntry.status == payload.status,
        )
        .first()
    )
    if duplicate is not None:
        raise DuplicateAssignmentError(
            "An identical roster entry already exists for this employee on this date."
        )

    if payload.status == RosterStatus.WORKING and payload.brand_id is not None:
        standby_rows = (
            db.query(RosterEntry)
            .filter(
                RosterEntry.work_date == payload.work_date,
                RosterEntry.employee_id == payload.employee_id,
                RosterEntry.brand_id.is_(None),
                RosterEntry.status == RosterStatus.WORKING,
            )
            .all()
        )
        for row in standby_rows:
            db.delete(row)

    entry = RosterEntry(
        roster_month=payload.roster_month,
        work_date=payload.work_date,
        employee_id=payload.employee_id,
        brand_id=payload.brand_id,
        process_id=payload.process_id,
        status=payload.status,
        is_manual_override=payload.is_manual_override,
        notes=payload.notes,
    )
    db.add(entry)
    db.flush()

    active_conflicts, newly_introduced, resolved_count = reconcile_date_conflicts(
        db, ctx, entry.roster_month, entry.work_date
    )
    db.commit()
    db.refresh(entry)
    return RosterEditImpactResponse(
        entry=RosterEntryRead.model_validate(entry),
        conflicts=[RosterConflictRead.model_validate(c) for c in active_conflicts],
        newly_introduced_conflicts=[
            RosterConflictRead.model_validate(c) for c in newly_introduced
        ],
        resolved_conflicts=resolved_count,
    )


def delete_entry_with_impact(
    db: Session, entry_id: int
) -> RosterEditImpactResponse:
    """Remove a roster entry, restore idle/off placeholder if needed, and reconcile conflicts."""
    entry = db.get(RosterEntry, entry_id)
    if entry is None:
        raise ResourceNotFoundError("RosterEntry", entry_id)

    snapshot = RosterEntryRead.model_validate(entry)
    emp_id = entry.employee_id
    work_date = entry.work_date
    month = entry.roster_month

    db.delete(entry)
    db.flush()

    ctx = load_engine_context(db)
    remaining = (
        db.query(RosterEntry)
        .filter(
            RosterEntry.roster_month == month,
            RosterEntry.work_date == work_date,
            RosterEntry.employee_id == emp_id,
        )
        .count()
    )
    if remaining == 0 and emp_id in ctx.employees:
        idle = build_idle_or_off_entry(
            ctx, ctx.employees[emp_id], month, work_date, ctx.approved_leaves
        )
        replacement = RosterEntry(
            roster_month=idle.roster_month,
            work_date=idle.work_date,
            employee_id=idle.employee_id,
            brand_id=None,
            process_id=None,
            status=idle.status,
            is_manual_override=False,
            notes=idle.notes,
        )
        db.add(replacement)
        db.flush()
        snapshot = RosterEntryRead.model_validate(replacement)

    active_conflicts, newly_introduced, resolved_count = reconcile_date_conflicts(
        db, ctx, month, work_date
    )
    db.commit()
    return RosterEditImpactResponse(
        entry=snapshot,
        conflicts=[RosterConflictRead.model_validate(c) for c in active_conflicts],
        newly_introduced_conflicts=[
            RosterConflictRead.model_validate(c) for c in newly_introduced
        ],
        resolved_conflicts=resolved_count,
    )
