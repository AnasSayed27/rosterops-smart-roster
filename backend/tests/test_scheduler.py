from datetime import date
from sqlalchemy.orm import Session

from app.engine import (
    generate_monthly_roster,
    is_rule_operating_day,
    load_engine_context,
    parse_month_dates,
)
from app.enums import CalendarType, RosterStatus
from app.models import Brand, Employee, RosterEntry


def test_calendar_operating_rules() -> None:
    holidays = {date(2026, 12, 25)}
    christmas_fri = date(2026, 12, 25)
    sunday = date(2026, 12, 20)
    saturday = date(2026, 12, 19)

    assert is_rule_operating_day(CalendarType.DAYS_365, [], christmas_fri, holidays) is True
    assert is_rule_operating_day(CalendarType.DAYS_365, [], sunday, holidays) is True
    assert is_rule_operating_day(CalendarType.EXCEPT_PUBLIC_HOLIDAYS, [], christmas_fri, holidays) is False
    assert is_rule_operating_day(CalendarType.EXCEPT_PUBLIC_HOLIDAYS, [], sunday, holidays) is True
    assert is_rule_operating_day(CalendarType.NO_SUNDAYS_OR_HOLIDAYS, [], sunday, holidays) is False
    assert is_rule_operating_day(CalendarType.NO_SUNDAYS_OR_HOLIDAYS, [], christmas_fri, holidays) is False
    assert is_rule_operating_day(CalendarType.NO_SUNDAYS_OR_HOLIDAYS, [], saturday, holidays) is True
    assert is_rule_operating_day(CalendarType.CUSTOM_DAYS, [0, 1, 2, 3, 4], saturday, holidays) is False
    assert is_rule_operating_day(CalendarType.CUSTOM_DAYS, [0, 1, 2, 3, 4], date(2026, 12, 21), holidays) is True


def test_generate_roster_covers_all_employees_daily(seeded_db: Session) -> None:
    result = generate_monthly_roster(seeded_db, "2026-12", force_regenerate=True)
    assert result.summary.month == "2026-12"
    assert result.summary.total_entries > 0
    assert result.summary.coverage_rate > 80.0

    dates = parse_month_dates("2026-12")
    active_emps = seeded_db.query(Employee).filter(Employee.is_active == True).all()  # noqa: E712
    assert len(active_emps) == 36

    entries = seeded_db.query(RosterEntry).filter(RosterEntry.roster_month == "2026-12").all()
    emp_dates = {(e.employee_id, e.work_date) for e in entries}
    for emp in active_emps:
        for d in dates:
            assert (emp.id, d) in emp_dates


def test_staggered_365_day_and_shared_cs_absorption(seeded_db: Session) -> None:
    generate_monthly_roster(seeded_db, "2026-12", force_regenerate=True)
    ctx = load_engine_context(seeded_db)

    apex = seeded_db.query(Brand).filter(Brand.code == "APEX").first()
    urbn = seeded_db.query(Brand).filter(Brand.code == "URBN").first()
    assert apex is not None and urbn is not None

    cs_proc = next(p for p in ctx.processes.values() if p.code == "CS")
    entries = seeded_db.query(RosterEntry).filter(RosterEntry.roster_month == "2026-12").all()

    apex_cs_by_date: dict[date, list[int]] = {}
    urbn_cs_by_date: dict[date, list[int]] = {}
    for e in entries:
        if e.status == RosterStatus.WORKING and e.process_id == cs_proc.id:
            if e.brand_id == apex.id:
                apex_cs_by_date.setdefault(e.work_date, []).append(e.employee_id)
            elif e.brand_id == urbn.id:
                urbn_cs_by_date.setdefault(e.work_date, []).append(e.employee_id)

    for d in parse_month_dates("2026-12"):
        assert len(apex_cs_by_date.get(d, [])) == 1
        assert len(urbn_cs_by_date.get(d, [])) == 2

    # Pending leave for emp_29 (Dec 28-29) must not block CrestPeak coverage.
    cres = seeded_db.query(Brand).filter(Brand.code == "CRES").first()
    assert cres is not None
    cres_dec28 = [
        e
        for e in entries
        if e.work_date == date(2026, 12, 28)
        and e.brand_id == cres.id
        and e.status == RosterStatus.WORKING
    ]
    assert len(cres_dec28) >= 1


def test_idempotent_regeneration(seeded_db: Session) -> None:
    first = generate_monthly_roster(seeded_db, "2026-12", force_regenerate=True)
    second = generate_monthly_roster(seeded_db, "2026-12", force_regenerate=False)
    third = generate_monthly_roster(seeded_db, "2026-12", force_regenerate=True)

    assert first.summary == second.summary
    assert first.summary == third.summary
    assert len(first.conflicts) == len(third.conflicts)


def test_pod_reserve_relief_covers_recurring_weekly_offs(seeded_db: Session) -> None:
    result = generate_monthly_roster(seeded_db, "2026-12", force_regenerate=True)
    # Weekly-off collisions on LUMA/ORBI/SOLA/AURA/PULS/URBN are absorbed by pod reserves.
    assert result.summary.coverage_rate > 98.0
    luma = seeded_db.query(Brand).filter(Brand.code == "LUMA").first()
    assert luma is not None

    wed_relief = (
        seeded_db.query(RosterEntry)
        .filter(
            RosterEntry.work_date == date(2026, 12, 2),
            RosterEntry.brand_id == luma.id,
            RosterEntry.status == RosterStatus.WORKING,
        )
        .all()
    )
    assert len(wed_relief) == 2


def test_preserve_manual_overrides_on_regeneration(seeded_db: Session) -> None:
    from app.engine import create_entry_with_impact
    from app.models import Process
    from app.schemas import RosterEntryCreate

    generate_monthly_roster(seeded_db, "2026-12", force_regenerate=True)
    velo = seeded_db.query(Brand).filter(Brand.code == "VELO").first()
    cs_proc = seeded_db.query(Process).filter(Process.code == "CS").first()
    dev = seeded_db.query(Employee).filter(Employee.email == "dev.sharma@opsroster.io").first()
    assert velo and cs_proc and dev

    create_entry_with_impact(
        seeded_db,
        RosterEntryCreate(
            roster_month="2026-12",
            work_date=date(2026, 12, 14),
            employee_id=dev.id,
            brand_id=velo.id,
            process_id=cs_proc.id,
            status=RosterStatus.WORKING,
            is_manual_override=True,
            notes="Manual backup preserved",
        ),
    )

    regen = generate_monthly_roster(
        seeded_db, "2026-12", force_regenerate=True, preserve_manual_overrides=True
    )
    preserved = (
        seeded_db.query(RosterEntry)
        .filter(
            RosterEntry.work_date == date(2026, 12, 14),
            RosterEntry.employee_id == dev.id,
            RosterEntry.brand_id == velo.id,
            RosterEntry.process_id == cs_proc.id,
            RosterEntry.is_manual_override == True,  # noqa: E712
        )
        .first()
    )
    assert preserved is not None
    assert preserved.notes == "Manual backup preserved"
    assert not any(
        c.work_date == date(2026, 12, 14)
        and c.brand_id == velo.id
        and c.process_id == cs_proc.id
        and not c.is_resolved
        for c in regen.conflicts
    )
