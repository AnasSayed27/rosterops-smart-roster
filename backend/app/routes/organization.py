from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.exceptions import DuplicateAssignmentError, ResourceNotFoundError
from app.models import Brand, Pod, Process
from app.schemas import (
    BrandCreate,
    BrandRead,
    BrandUpdate,
    ProcessCreate,
    ProcessRead,
    ProcessUpdate,
)

router = APIRouter(prefix="/api", tags=["Organization"])


@router.get("/brands", response_model=list[BrandRead])
def list_brands(pod_id: int | None = None, db: Session = Depends(get_db)) -> list[Brand]:
    query = db.query(Brand)
    if pod_id is not None:
        query = query.filter(Brand.pod_id == pod_id)
    return query.order_by(Brand.id).all()


@router.post("/brands", response_model=BrandRead, status_code=status.HTTP_201_CREATED)
def create_brand(payload: BrandCreate, db: Session = Depends(get_db)) -> Brand:
    if db.get(Pod, payload.pod_id) is None:
        raise ResourceNotFoundError("Pod", payload.pod_id)
    if (
        db.query(Brand)
        .filter((Brand.name == payload.name) | (Brand.code == payload.code))
        .first()
        is not None
    ):
        raise DuplicateAssignmentError(
            f"Brand with name '{payload.name}' or code '{payload.code}' already exists."
        )
    brand = Brand(**payload.model_dump())
    db.add(brand)
    db.commit()
    db.refresh(brand)
    return brand


@router.patch("/brands/{brand_id}", response_model=BrandRead)
def update_brand(
    brand_id: int, payload: BrandUpdate, db: Session = Depends(get_db)
) -> Brand:
    brand = db.get(Brand, brand_id)
    if brand is None:
        raise ResourceNotFoundError("Brand", brand_id)
    updates = payload.model_dump(exclude_unset=True)
    if "pod_id" in updates and db.get(Pod, updates["pod_id"]) is None:
        raise ResourceNotFoundError("Pod", updates["pod_id"])
    if "name" in updates or "code" in updates:
        new_name = updates.get("name", brand.name)
        new_code = updates.get("code", brand.code)
        clash = (
            db.query(Brand)
            .filter(((Brand.name == new_name) | (Brand.code == new_code)), Brand.id != brand_id)
            .first()
        )
        if clash is not None:
            raise DuplicateAssignmentError("Brand name or code already exists.")
    for field, value in updates.items():
        setattr(brand, field, value)
    db.commit()
    db.refresh(brand)
    return brand


@router.delete("/brands/{brand_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_brand(brand_id: int, db: Session = Depends(get_db)) -> Response:
    brand = db.get(Brand, brand_id)
    if brand is None:
        raise ResourceNotFoundError("Brand", brand_id)
    db.delete(brand)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/processes", response_model=list[ProcessRead])
def list_processes(db: Session = Depends(get_db)) -> list[Process]:
    return db.query(Process).order_by(Process.id).all()


@router.post("/processes", response_model=ProcessRead, status_code=status.HTTP_201_CREATED)
def create_process(payload: ProcessCreate, db: Session = Depends(get_db)) -> Process:
    if (
        db.query(Process)
        .filter((Process.name == payload.name) | (Process.code == payload.code))
        .first()
        is not None
    ):
        raise DuplicateAssignmentError(
            f"Process '{payload.name}' ({payload.code}) already exists."
        )
    proc = Process(**payload.model_dump())
    db.add(proc)
    db.commit()
    db.refresh(proc)
    return proc


@router.patch("/processes/{process_id}", response_model=ProcessRead)
def update_process(
    process_id: int, payload: ProcessUpdate, db: Session = Depends(get_db)
) -> Process:
    proc = db.get(Process, process_id)
    if proc is None:
        raise ResourceNotFoundError("Process", process_id)
    updates = payload.model_dump(exclude_unset=True)
    if "name" in updates or "code" in updates:
        new_name = updates.get("name", proc.name)
        new_code = updates.get("code", proc.code)
        clash = (
            db.query(Process)
            .filter(
                ((Process.name == new_name) | (Process.code == new_code)),
                Process.id != process_id,
            )
            .first()
        )
        if clash is not None:
            raise DuplicateAssignmentError("Process name or code already exists.")
    for field, value in updates.items():
        setattr(proc, field, value)
    db.commit()
    db.refresh(proc)
    return proc


@router.delete("/processes/{process_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_process(process_id: int, db: Session = Depends(get_db)) -> Response:
    proc = db.get(Process, process_id)
    if proc is None:
        raise ResourceNotFoundError("Process", process_id)
    db.delete(proc)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
