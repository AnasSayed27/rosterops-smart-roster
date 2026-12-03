from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.exceptions import (
    DuplicateAssignmentError,
    ResourceNotFoundError,
    ValidationRuleError,
)
from app.models import Employee, Pod
from app.schemas import (
    EmployeeCreate,
    EmployeeRead,
    EmployeeUpdate,
    PodCreate,
    PodRead,
    PodUpdate,
)

router = APIRouter(prefix="/api", tags=["Organization"])


@router.get("/pods", response_model=list[PodRead])
def list_pods(db: Session = Depends(get_db)) -> list[Pod]:
    return db.query(Pod).order_by(Pod.id).all()


@router.post("/pods", response_model=PodRead, status_code=status.HTTP_201_CREATED)
def create_pod(payload: PodCreate, db: Session = Depends(get_db)) -> Pod:
    if db.query(Pod).filter(Pod.name == payload.name).first() is not None:
        raise DuplicateAssignmentError(f"Pod '{payload.name}' already exists.")
    data = payload.model_dump()
    if payload.lead_employee_id is not None:
        lead = db.get(Employee, payload.lead_employee_id)
        if lead is None:
            raise ResourceNotFoundError("Employee", payload.lead_employee_id)
        data["lead_name"] = data["lead_name"] or lead.name
    pod = Pod(**data)
    db.add(pod)
    db.commit()
    db.refresh(pod)
    return pod


@router.patch("/pods/{pod_id}", response_model=PodRead)
def update_pod(pod_id: int, payload: PodUpdate, db: Session = Depends(get_db)) -> Pod:
    pod = db.get(Pod, pod_id)
    if pod is None:
        raise ResourceNotFoundError("Pod", pod_id)
    updates = payload.model_dump(exclude_unset=True)
    if "name" in updates:
        existing = db.query(Pod).filter(Pod.name == updates["name"], Pod.id != pod_id).first()
        if existing is not None:
            raise DuplicateAssignmentError(f"Pod '{updates['name']}' already exists.")
    if "lead_employee_id" in updates and updates["lead_employee_id"] is not None:
        lead = db.get(Employee, updates["lead_employee_id"])
        if lead is None:
            raise ResourceNotFoundError("Employee", updates["lead_employee_id"])
        updates.setdefault("lead_name", lead.name)
    for field, value in updates.items():
        setattr(pod, field, value)
    db.commit()
    db.refresh(pod)
    return pod


@router.delete("/pods/{pod_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_pod(pod_id: int, db: Session = Depends(get_db)) -> Response:
    pod = db.get(Pod, pod_id)
    if pod is None:
        raise ResourceNotFoundError("Pod", pod_id)
    if pod.employees or pod.brands:
        raise ValidationRuleError(
            f"Cannot delete Pod '{pod.name}' while employees or brands are still assigned to it."
        )
    db.delete(pod)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/employees", response_model=list[EmployeeRead])
def list_employees(
    pod_id: int | None = None,
    is_active: bool | None = None,
    db: Session = Depends(get_db),
) -> list[Employee]:
    query = db.query(Employee)
    if pod_id is not None:
        query = query.filter(Employee.pod_id == pod_id)
    if is_active is not None:
        query = query.filter(Employee.is_active == is_active)
    return query.order_by(Employee.id).all()


@router.post("/employees", response_model=EmployeeRead, status_code=status.HTTP_201_CREATED)
def create_employee(payload: EmployeeCreate, db: Session = Depends(get_db)) -> Employee:
    pod = db.get(Pod, payload.pod_id)
    if pod is None:
        raise ResourceNotFoundError("Pod", payload.pod_id)
    if db.query(Employee).filter(Employee.email == payload.email).first() is not None:
        raise DuplicateAssignmentError(f"Employee with email '{payload.email}' already exists.")
    emp = Employee(**payload.model_dump())
    db.add(emp)
    db.flush()
    if emp.is_pod_lead:
        pod.lead_employee_id = emp.id
        pod.lead_name = emp.name
    db.commit()
    db.refresh(emp)
    return emp


@router.patch("/employees/{employee_id}", response_model=EmployeeRead)
def update_employee(
    employee_id: int, payload: EmployeeUpdate, db: Session = Depends(get_db)
) -> Employee:
    emp = db.get(Employee, employee_id)
    if emp is None:
        raise ResourceNotFoundError("Employee", employee_id)
    updates = payload.model_dump(exclude_unset=True)
    if "pod_id" in updates and db.get(Pod, updates["pod_id"]) is None:
        raise ResourceNotFoundError("Pod", updates["pod_id"])
    if "email" in updates:
        existing = (
            db.query(Employee)
            .filter(Employee.email == updates["email"], Employee.id != employee_id)
            .first()
        )
        if existing is not None:
            raise DuplicateAssignmentError(
                f"Employee with email '{updates['email']}' already exists."
            )
    for field, value in updates.items():
        setattr(emp, field, value)
    if emp.is_pod_lead:
        pod = db.get(Pod, emp.pod_id)
        if pod is not None:
            pod.lead_employee_id = emp.id
            pod.lead_name = emp.name
    db.commit()
    db.refresh(emp)
    return emp


@router.delete("/employees/{employee_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_employee(employee_id: int, db: Session = Depends(get_db)) -> Response:
    emp = db.get(Employee, employee_id)
    if emp is None:
        raise ResourceNotFoundError("Employee", employee_id)
    for pod in db.query(Pod).filter(Pod.lead_employee_id == employee_id).all():
        pod.lead_employee_id = None
        pod.lead_name = None
    db.delete(emp)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
