import csv
import io
from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.database import get_db
from app.engine import load_engine_context, parse_month_dates
from app.models import RosterEntry

router = APIRouter(prefix="/api/roster", tags=["Roster Export"])


@router.get("/export")
def export_roster_csv(
    month: str,
    pod_id: int | None = None,
    brand_id: int | None = None,
    db: Session = Depends(get_db),
) -> StreamingResponse:
    parse_month_dates(month)
    ctx = load_engine_context(db)
    entries = (
        db.query(RosterEntry)
        .filter(RosterEntry.roster_month == month)
        .order_by(RosterEntry.work_date, RosterEntry.employee_id, RosterEntry.id)
        .all()
    )

    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(
        [
            "work_date",
            "pod_name",
            "employee_id",
            "employee_name",
            "role",
            "brand_code",
            "brand_name",
            "process_code",
            "process_name",
            "status",
            "is_manual_override",
            "notes",
        ]
    )
    for entry in entries:
        emp = ctx.employees.get(entry.employee_id)
        if emp is None:
            continue
        if pod_id is not None and emp.pod_id != pod_id:
            continue
        if brand_id is not None and entry.brand_id != brand_id:
            continue
        pod_name = ctx.pods[emp.pod_id].name if emp.pod_id in ctx.pods else ""
        brand = ctx.brands.get(entry.brand_id) if entry.brand_id else None
        proc = ctx.processes.get(entry.process_id) if entry.process_id else None
        writer.writerow(
            [
                entry.work_date.isoformat(),
                pod_name,
                emp.id,
                emp.name,
                emp.role,
                brand.code if brand else "",
                brand.name if brand else "",
                proc.code if proc else "",
                proc.name if proc else "",
                entry.status.value,
                entry.is_manual_override,
                entry.notes or "",
            ]
        )

    buffer.seek(0)
    return StreamingResponse(
        iter([buffer.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="roster_{month}.csv"'},
    )
