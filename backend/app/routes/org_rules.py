from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.enums import CalendarType
from app.exceptions import (
    DuplicateAssignmentError,
    ResourceNotFoundError,
    ValidationRuleError,
)
from app.models import Assignment, Brand, BrandProcessRule, Employee, Process
from app.schemas import (
    AssignmentCreate,
    AssignmentRead,
    AssignmentUpdate,
    BrandProcessRuleCreate,
    BrandProcessRuleRead,
    BrandProcessRuleUpdate,
)

router = APIRouter(prefix="/api", tags=["Organization Rules & Assignments"])


@router.get("/rules", response_model=list[BrandProcessRuleRead])
def list_rules(
    brand_id: int | None = None,
    process_id: int | None = None,
    db: Session = Depends(get_db),
) -> list[BrandProcessRule]:
    query = db.query(BrandProcessRule)
    if brand_id is not None:
        query = query.filter(BrandProcessRule.brand_id == brand_id)
    if process_id is not None:
        query = query.filter(BrandProcessRule.process_id == process_id)
    return query.order_by(BrandProcessRule.id).all()


@router.post("/rules", response_model=BrandProcessRuleRead, status_code=status.HTTP_201_CREATED)
def create_rule(
    payload: BrandProcessRuleCreate, db: Session = Depends(get_db)
) -> BrandProcessRule:
    if db.get(Brand, payload.brand_id) is None:
        raise ResourceNotFoundError("Brand", payload.brand_id)
    if db.get(Process, payload.process_id) is None:
        raise ResourceNotFoundError("Process", payload.process_id)
    if (
        db.query(BrandProcessRule)
        .filter(
            BrandProcessRule.brand_id == payload.brand_id,
            BrandProcessRule.process_id == payload.process_id,
        )
        .first()
        is not None
    ):
        raise DuplicateAssignmentError(
            "A rule already exists for this brand and process combination."
        )
    if payload.calendar_type == CalendarType.CUSTOM_DAYS and not payload.custom_working_days:
        raise ValidationRuleError(
            "custom_working_days must be non-empty when calendar_type is CUSTOM_DAYS."
        )
    rule = BrandProcessRule(**payload.model_dump())
    db.add(rule)
    db.commit()
    db.refresh(rule)
    return rule


@router.patch("/rules/{rule_id}", response_model=BrandProcessRuleRead)
def update_rule(
    rule_id: int, payload: BrandProcessRuleUpdate, db: Session = Depends(get_db)
) -> BrandProcessRule:
    rule = db.get(BrandProcessRule, rule_id)
    if rule is None:
        raise ResourceNotFoundError("BrandProcessRule", rule_id)
    updates = payload.model_dump(exclude_unset=True)
    cal = updates.get("calendar_type", rule.calendar_type)
    custom_days = updates.get("custom_working_days", rule.custom_working_days)
    if cal == CalendarType.CUSTOM_DAYS and not custom_days:
        raise ValidationRuleError(
            "custom_working_days must be non-empty when calendar_type is CUSTOM_DAYS."
        )
    for field, value in updates.items():
        setattr(rule, field, value)
    db.commit()
    db.refresh(rule)
    return rule


@router.delete("/rules/{rule_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_rule(rule_id: int, db: Session = Depends(get_db)) -> Response:
    rule = db.get(BrandProcessRule, rule_id)
    if rule is None:
        raise ResourceNotFoundError("BrandProcessRule", rule_id)
    db.delete(rule)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/assignments", response_model=list[AssignmentRead])
def list_assignments(
    employee_id: int | None = None,
    brand_id: int | None = None,
    process_id: int | None = None,
    db: Session = Depends(get_db),
) -> list[Assignment]:
    query = db.query(Assignment)
    if employee_id is not None:
        query = query.filter(Assignment.employee_id == employee_id)
    if brand_id is not None:
        query = query.filter(Assignment.brand_id == brand_id)
    if process_id is not None:
        query = query.filter(Assignment.process_id == process_id)
    return query.order_by(Assignment.id).all()


@router.post("/assignments", response_model=AssignmentRead, status_code=status.HTTP_201_CREATED)
def create_assignment(
    payload: AssignmentCreate, db: Session = Depends(get_db)
) -> Assignment:
    if db.get(Employee, payload.employee_id) is None:
        raise ResourceNotFoundError("Employee", payload.employee_id)
    if db.get(Brand, payload.brand_id) is None:
        raise ResourceNotFoundError("Brand", payload.brand_id)
    if db.get(Process, payload.process_id) is None:
        raise ResourceNotFoundError("Process", payload.process_id)
    existing = (
        db.query(Assignment)
        .filter(
            Assignment.employee_id == payload.employee_id,
            Assignment.brand_id == payload.brand_id,
            Assignment.process_id == payload.process_id,
        )
        .first()
    )
    if existing is not None:
        raise DuplicateAssignmentError(
            "Employee is already assigned to this brand and process."
        )
    assignment = Assignment(**payload.model_dump())
    db.add(assignment)
    db.commit()
    db.refresh(assignment)
    return assignment


@router.patch("/assignments/{assignment_id}", response_model=AssignmentRead)
def update_assignment(
    assignment_id: int, payload: AssignmentUpdate, db: Session = Depends(get_db)
) -> Assignment:
    assignment = db.get(Assignment, assignment_id)
    if assignment is None:
        raise ResourceNotFoundError("Assignment", assignment_id)
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(assignment, field, value)
    db.commit()
    db.refresh(assignment)
    return assignment


@router.delete("/assignments/{assignment_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_assignment(assignment_id: int, db: Session = Depends(get_db)) -> Response:
    assignment = db.get(Assignment, assignment_id)
    if assignment is None:
        raise ResourceNotFoundError("Assignment", assignment_id)
    db.delete(assignment)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
