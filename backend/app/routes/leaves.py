from fastapi import APIRouter, Depends, Query, Response, status as http_status
from sqlalchemy.orm import Session

from app.database import get_db
from app.engine import reconcile_leave_window
from app.engine.calendar_rules import parse_month_dates
from app.enums import LeaveStatus
from app.exceptions import (
    DuplicateAssignmentError,
    ResourceNotFoundError,
    ValidationRuleError,
)
from app.models import Employee, LeaveRequest, PublicHoliday
from app.schemas import (
    LeaveRequestCreate,
    LeaveRequestRead,
    LeaveRequestUpdate,
    PublicHolidayCreate,
    PublicHolidayRead,
    PublicHolidayUpdate,
)

router = APIRouter(prefix="/api", tags=["Leaves & Holidays"])


@router.get("/leaves", response_model=list[LeaveRequestRead])
def list_leaves(
    employee_id: int | None = None,
    status_filter: LeaveStatus | None = Query(default=None, alias="status"),
    db: Session = Depends(get_db),
) -> list[LeaveRequest]:
    query = db.query(LeaveRequest)
    if employee_id is not None:
        query = query.filter(LeaveRequest.employee_id == employee_id)
    if status_filter is not None:
        query = query.filter(LeaveRequest.status == status_filter)
    return query.order_by(LeaveRequest.start_date, LeaveRequest.id).all()


@router.post("/leaves", response_model=LeaveRequestRead, status_code=http_status.HTTP_201_CREATED)
def create_leave(
    payload: LeaveRequestCreate, db: Session = Depends(get_db)
) -> LeaveRequest:
    if db.get(Employee, payload.employee_id) is None:
        raise ResourceNotFoundError("Employee", payload.employee_id)
    leave = LeaveRequest(**payload.model_dump())
    db.add(leave)
    db.commit()
    db.refresh(leave)
    reconcile_leave_window(db, leave.employee_id, leave.start_date, leave.end_date)
    db.commit()
    return leave


@router.patch("/leaves/{leave_id}", response_model=LeaveRequestRead)
def update_leave(
    leave_id: int, payload: LeaveRequestUpdate, db: Session = Depends(get_db)
) -> LeaveRequest:
    leave = db.get(LeaveRequest, leave_id)
    if leave is None:
        raise ResourceNotFoundError("LeaveRequest", leave_id)
    prev_start, prev_end = leave.start_date, leave.end_date
    updates = payload.model_dump(exclude_unset=True)
    new_start = updates.get("start_date", leave.start_date)
    new_end = updates.get("end_date", leave.end_date)
    if new_end < new_start:
        raise ValidationRuleError("end_date must be on or after start_date.")
    for field, value in updates.items():
        setattr(leave, field, value)
    db.commit()
    db.refresh(leave)
    reconcile_leave_window(
        db,
        leave.employee_id,
        min(prev_start, leave.start_date),
        max(prev_end, leave.end_date),
    )
    db.commit()
    return leave


@router.delete("/leaves/{leave_id}", status_code=http_status.HTTP_204_NO_CONTENT)
def delete_leave(leave_id: int, db: Session = Depends(get_db)) -> Response:
    leave = db.get(LeaveRequest, leave_id)
    if leave is None:
        raise ResourceNotFoundError("LeaveRequest", leave_id)
    emp_id, start_d, end_d = leave.employee_id, leave.start_date, leave.end_date
    db.delete(leave)
    db.commit()
    reconcile_leave_window(db, emp_id, start_d, end_d)
    db.commit()
    return Response(status_code=http_status.HTTP_204_NO_CONTENT)


@router.get("/holidays", response_model=list[PublicHolidayRead])
def list_holidays(
    month: str | None = None, db: Session = Depends(get_db)
) -> list[PublicHoliday]:
    query = db.query(PublicHoliday)
    if month is not None:
        dates = parse_month_dates(month)
        query = query.filter(
            PublicHoliday.holiday_date >= dates[0],
            PublicHoliday.holiday_date <= dates[-1],
        )
    return query.order_by(PublicHoliday.holiday_date).all()


@router.post("/holidays", response_model=PublicHolidayRead, status_code=http_status.HTTP_201_CREATED)
def create_holiday(
    payload: PublicHolidayCreate, db: Session = Depends(get_db)
) -> PublicHoliday:
    if (
        db.query(PublicHoliday)
        .filter(PublicHoliday.holiday_date == payload.holiday_date)
        .first()
        is not None
    ):
        raise DuplicateAssignmentError(
            f"Public holiday on {payload.holiday_date} already exists."
        )
    holiday = PublicHoliday(**payload.model_dump())
    db.add(holiday)
    db.commit()
    db.refresh(holiday)
    return holiday


@router.patch("/holidays/{holiday_id}", response_model=PublicHolidayRead)
def update_holiday(
    holiday_id: int, payload: PublicHolidayUpdate, db: Session = Depends(get_db)
) -> PublicHoliday:
    holiday = db.get(PublicHoliday, holiday_id)
    if holiday is None:
        raise ResourceNotFoundError("PublicHoliday", holiday_id)
    updates = payload.model_dump(exclude_unset=True)
    if "holiday_date" in updates:
        clash = (
            db.query(PublicHoliday)
            .filter(
                PublicHoliday.holiday_date == updates["holiday_date"],
                PublicHoliday.id != holiday_id,
            )
            .first()
        )
        if clash is not None:
            raise DuplicateAssignmentError(
                f"Public holiday on {updates['holiday_date']} already exists."
            )
    for field, value in updates.items():
        setattr(holiday, field, value)
    db.commit()
    db.refresh(holiday)
    return holiday


@router.delete("/holidays/{holiday_id}", status_code=http_status.HTTP_204_NO_CONTENT)
def delete_holiday(holiday_id: int, db: Session = Depends(get_db)) -> Response:
    holiday = db.get(PublicHoliday, holiday_id)
    if holiday is None:
        raise ResourceNotFoundError("PublicHoliday", holiday_id)
    db.delete(holiday)
    db.commit()
    return Response(status_code=http_status.HTTP_204_NO_CONTENT)
