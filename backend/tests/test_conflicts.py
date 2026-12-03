from datetime import date
import pytest
from sqlalchemy.orm import Session

from app.engine import (
    create_entry_with_impact,
    generate_monthly_roster,
    simulate_roster_change,
    update_entry_with_impact,
)
from app.enums import ConflictSeverity, LeaveStatus, LeaveType, RosterStatus
from app.exceptions import InvalidScheduleEditError
from app.models import Brand, Employee, LeaveRequest, Process, RosterEntry
from app.schemas import RosterEntryCreate, RosterEntryUpdate, SimulateChangeRequest


def test_detects_single_resource_multi_brand_and_preference_conflicts(seeded_db: Session) -> None:
    result = generate_monthly_roster(seeded_db, "2026-12", force_regenerate=True)
    conflicts = result.conflicts

    mandatory = [c for c in conflicts if c.severity == ConflictSeverity.MANDATORY]
    preference = [c for c in conflicts if c.severity == ConflictSeverity.PREFERENCE]
    assert len(mandatory) > 0
    assert len(preference) > 0

    types = {c.conflict_type for c in conflicts}
    assert "SINGLE_RESOURCE_UNAVAILABLE" in types
    assert "MULTI_BRAND_CASCADE" in types
    assert "PREFERENCE_OVERRIDDEN" in types

    # Arjun Kapoor (emp_11) leave on Dec 21 triggers multi-brand cascade for NAVA & PURA.
    nava = seeded_db.query(Brand).filter(Brand.code == "NAVA").first()
    pura = seeded_db.query(Brand).filter(Brand.code == "PURA").first()
    assert nava is not None and pura is not None
    dec21_brands = {
        c.brand_id
        for c in mandatory
        if c.work_date == date(2026, 12, 21) and c.conflict_type == "MULTI_BRAND_CASCADE"
    }
    assert nava.id in dec21_brands and pura.id in dec21_brands

    # Every mandatory gap includes a non-empty backup recommendation.
    for item in mandatory:
        assert item.suggested_resolution is not None and len(item.suggested_resolution) > 0


def test_shared_process_insufficient_staffing_conflict(seeded_db: Session) -> None:
    # Add an overlapping leave on 2026-12-18 (Fri) for Tarun Khanna so URBN CS drops to 1/2.
    tarun = seeded_db.query(Employee).filter(Employee.email == "tarun.khanna@opsroster.io").first()
    assert tarun is not None
    seeded_db.add(
        LeaveRequest(
            employee_id=tarun.id,
            start_date=date(2026, 12, 18),
            end_date=date(2026, 12, 18),
            leave_type=LeaveType.SICK_LEAVE,
            status=LeaveStatus.APPROVED,
            reason="Overlapping test leave",
        )
    )
    seeded_db.commit()

    result = generate_monthly_roster(seeded_db, "2026-12", force_regenerate=True)
    urbn = seeded_db.query(Brand).filter(Brand.code == "URBN").first()
    assert urbn is not None
    urbn_gaps = [
        c
        for c in result.conflicts
        if c.brand_id == urbn.id and c.work_date == date(2026, 12, 18)
    ]
    assert len(urbn_gaps) == 1
    assert urbn_gaps[0].conflict_type == "INSUFFICIENT_STAFFING"


def test_manual_edit_resolves_gap_and_blocks_approved_leave_override(seeded_db: Session) -> None:
    generate_monthly_roster(seeded_db, "2026-12", force_regenerate=True)
    velo = seeded_db.query(Brand).filter(Brand.code == "VELO").first()
    cs_proc = seeded_db.query(Process).filter(Process.code == "CS").first()
    dev = seeded_db.query(Employee).filter(Employee.email == "dev.sharma@opsroster.io").first()
    priya = seeded_db.query(Employee).filter(Employee.email == "priya.nair@opsroster.io").first()
    assert velo and cs_proc and dev and priya

    # Priya has approved leave on 2026-12-14 -> marking WORKING must raise InvalidScheduleEditError.
    priya_entry = (
        seeded_db.query(RosterEntry)
        .filter(
            RosterEntry.employee_id == priya.id,
            RosterEntry.work_date == date(2026, 12, 14),
        )
        .first()
    )
    assert priya_entry is not None
    with pytest.raises(InvalidScheduleEditError):
        update_entry_with_impact(
            seeded_db,
            priya_entry.id,
            RosterEntryUpdate(
                status=RosterStatus.WORKING,
                brand_id=velo.id,
                process_id=cs_proc.id,
            ),
        )

    # Assigning backup floater Dev Sharma to VELO CS on 2026-12-14 resolves that conflict.
    impact = create_entry_with_impact(
        seeded_db,
        RosterEntryCreate(
            roster_month="2026-12",
            work_date=date(2026, 12, 14),
            employee_id=dev.id,
            brand_id=velo.id,
            process_id=cs_proc.id,
            status=RosterStatus.WORKING,
            notes="Backup cover for Priya",
        ),
    )
    assert impact.resolved_conflicts >= 1


def test_simulate_change_single_vs_shared_team(seeded_db: Session) -> None:
    generate_monthly_roster(seeded_db, "2026-12", force_regenerate=True)
    sneha = seeded_db.query(Employee).filter(Employee.email == "sneha.iyer@opsroster.io").first()
    tarun = seeded_db.query(Employee).filter(Employee.email == "tarun.khanna@opsroster.io").first()
    assert sneha and tarun

    single_sim = simulate_roster_change(
        seeded_db,
        SimulateChangeRequest(
            month="2026-12",
            employee_id=sneha.id,
            start_date=date(2026, 12, 7),
            end_date=date(2026, 12, 7),
            leave_type=LeaveType.UNAVAILABLE,
        ),
    )
    assert single_sim.new_gap_count >= 2
    assert any(len(item.backup_candidates) > 0 for item in single_sim.impacts)

    # Tarun Khanna unavailable on Monday 2026-12-07 is absorbed by Neha + Akash floater.
    shared_sim = simulate_roster_change(
        seeded_db,
        SimulateChangeRequest(
            month="2026-12",
            employee_id=tarun.id,
            start_date=date(2026, 12, 7),
            end_date=date(2026, 12, 7),
            leave_type=LeaveType.UNAVAILABLE,
        ),
    )
    assert shared_sim.absorbed_count >= 1
    assert shared_sim.new_gap_count == 0


def test_multiprocess_leave_edit_and_delete_entry_reconciliation(seeded_db: Session) -> None:
    generate_monthly_roster(seeded_db, "2026-12", force_regenerate=True)
    priya = seeded_db.query(Employee).filter(Employee.email == "priya.nair@opsroster.io").first()
    velo = seeded_db.query(Brand).filter(Brand.code == "VELO").first()
    cs_proc = seeded_db.query(Process).filter(Process.code == "CS").first()
    dev = seeded_db.query(Employee).filter(Employee.email == "dev.sharma@opsroster.io").first()
    assert priya and velo and cs_proc and dev

    # Dec 7 (Mon): Priya works 3 processes (CS, ACC, NDR) on VELO.
    dec7_entries = (
        seeded_db.query(RosterEntry)
        .filter(RosterEntry.employee_id == priya.id, RosterEntry.work_date == date(2026, 12, 7))
        .all()
    )
    assert len(dec7_entries) == 3

    # Marking her PLANNED_LEAVE must convert the day consistently without leaving ghost WORKING rows.
    impact = update_entry_with_impact(
        seeded_db,
        dec7_entries[0].id,
        RosterEntryUpdate(
            status=RosterStatus.PLANNED_LEAVE,
            brand_id=None,
            process_id=None,
            is_manual_override=True,
            notes="Emergency day off",
        ),
    )
    remaining_dec7 = (
        seeded_db.query(RosterEntry)
        .filter(RosterEntry.employee_id == priya.id, RosterEntry.work_date == date(2026, 12, 7))
        .all()
    )
    assert len(remaining_dec7) == 1
    assert remaining_dec7[0].status == RosterStatus.PLANNED_LEAVE
    dec7_gaps = [c for c in impact.newly_introduced_conflicts if c.brand_id == velo.id]
    assert len(dec7_gaps) == 3

    # Add backup Dev Sharma on VELO CS, then delete it and verify conflict returns & idle restores.
    from app.engine import delete_entry_with_impact

    added = create_entry_with_impact(
        seeded_db,
        RosterEntryCreate(
            roster_month="2026-12",
            work_date=date(2026, 12, 7),
            employee_id=dev.id,
            brand_id=velo.id,
            process_id=cs_proc.id,
            status=RosterStatus.WORKING,
        ),
    )
    assert added.resolved_conflicts == 1

    deleted = delete_entry_with_impact(seeded_db, added.entry.id)
    assert any(
        c.brand_id == velo.id and c.process_id == cs_proc.id and c.work_date == date(2026, 12, 7)
        for c in deleted.newly_introduced_conflicts
    )


def test_detects_weekly_off_shift_mismatch_and_max_days_violations(seeded_db: Session) -> None:
    from app.models import BrandProcessRule
    from app.enums import CalendarType

    generate_monthly_roster(seeded_db, "2026-12", force_regenerate=True)
    rohan = seeded_db.query(Employee).filter(Employee.email == "rohan.kulkarni@opsroster.io").first()
    luma = seeded_db.query(Brand).filter(Brand.code == "LUMA").first()
    cs_proc = seeded_db.query(Process).filter(Process.code == "CS").first()
    assert rohan and luma and cs_proc

    # Force Rohan to work on his Wednesday weekly off (2026-12-09, full Mon-Sun week) -> WEEKLY_OFF_VIOLATION + MAX_WORKING_DAYS_EXCEEDED.
    wed_impact = create_entry_with_impact(
        seeded_db,
        RosterEntryCreate(
            roster_month="2026-12",
            work_date=date(2026, 12, 9),
            employee_id=rohan.id,
            brand_id=luma.id,
            process_id=cs_proc.id,
            status=RosterStatus.WORKING,
        ),
    )
    wed_types = {c.conflict_type for c in wed_impact.newly_introduced_conflicts}
    assert "WEEKLY_OFF_VIOLATION" in wed_types
    assert "MAX_WORKING_DAYS_EXCEEDED" in wed_types

    # Change LUMA RET to NIGHT and assign DAY-shift Rohan on 2026-12-09 (where he already holds DAY CS) -> SHIFT_MISMATCH + INCOMPATIBLE_SHIFT_OVERLAP.
    ret_proc = seeded_db.query(Process).filter(Process.code == "RET").first()
    assert ret_proc is not None
    existing_rule = (
        seeded_db.query(BrandProcessRule)
        .filter(BrandProcessRule.brand_id == luma.id, BrandProcessRule.process_id == ret_proc.id)
        .first()
    )
    assert existing_rule is not None
    existing_rule.shift_type = "NIGHT"
    seeded_db.commit()

    shift_impact = create_entry_with_impact(
        seeded_db,
        RosterEntryCreate(
            roster_month="2026-12",
            work_date=date(2026, 12, 9),
            employee_id=rohan.id,
            brand_id=luma.id,
            process_id=ret_proc.id,
            status=RosterStatus.WORKING,
        ),
    )
    dec9_types = {c.conflict_type for c in shift_impact.conflicts if c.work_date == date(2026, 12, 9)}
    assert "SHIFT_MISMATCH" in dec9_types
    assert "INCOMPATIBLE_SHIFT_OVERLAP" in dec9_types
