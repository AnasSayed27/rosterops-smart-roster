from sqlalchemy.orm import Session

from app.database import SessionLocal, init_db
from app.models import (
    Assignment,
    Brand,
    BrandProcessRule,
    Employee,
    LeaveRequest,
    Pod,
    Process,
    PublicHoliday,
)
from app.seed_data import (
    BRANDS_DATA,
    EMPLOYEES_DATA,
    HOLIDAYS_DATA,
    LEAVES_DATA,
    PODS_DATA,
    PROCESSES_DATA,
)


def seed_database(db: Session | None = None) -> bool:
    """Populate initial pods, employees, brands, rules, and conflicts idempotently."""
    owns_session = db is None
    if owns_session:
        init_db()
        db = SessionLocal()

    try:
        if db.query(Pod).count() > 0:
            return False

        pods_by_name: dict[str, Pod] = {}
        for name, desc in PODS_DATA:
            pod = Pod(name=name, description=desc)
            db.add(pod)
            pods_by_name[name] = pod
        db.flush()

        processes_by_code: dict[str, Process] = {}
        for name, code, desc in PROCESSES_DATA:
            proc = Process(name=name, code=code, description=desc)
            db.add(proc)
            processes_by_code[code] = proc
        db.flush()

        employees_by_key: dict[str, Employee] = {}
        for key, name, email, role, pod_name, is_lead, w_off, p_off, max_d, shift in EMPLOYEES_DATA:
            pod = pods_by_name[pod_name]
            emp = Employee(
                name=name,
                email=email,
                role=role,
                pod_id=pod.id,
                is_pod_lead=is_lead,
                weekly_off_days=w_off,
                preferred_off_days=p_off,
                max_working_days_per_week=max_d,
                shift_type=shift,
                is_active=True,
            )
            db.add(emp)
            employees_by_key[key] = emp
        db.flush()

        for key, _, _, _, pod_name, is_lead, *_ in EMPLOYEES_DATA:
            if is_lead:
                pod = pods_by_name[pod_name]
                lead_emp = employees_by_key[key]
                pod.lead_employee_id = lead_emp.id
                pod.lead_name = lead_emp.name

        for b_name, b_code, pod_name, tier, rules, assigns in BRANDS_DATA:
            brand = Brand(
                name=b_name,
                code=b_code,
                pod_id=pods_by_name[pod_name].id,
                tier=tier,
                is_active=True,
            )
            db.add(brand)
            db.flush()

            for proc_code, cal_type, custom_days, min_staff, prio in rules:
                db.add(
                    BrandProcessRule(
                        brand_id=brand.id,
                        process_id=processes_by_code[proc_code].id,
                        calendar_type=cal_type,
                        custom_working_days=custom_days,
                        min_staff=min_staff,
                        priority=prio,
                        shift_type="DAY",
                    )
                )

            for emp_key, proc_code, is_primary in assigns:
                db.add(
                    Assignment(
                        employee_id=employees_by_key[emp_key].id,
                        brand_id=brand.id,
                        process_id=processes_by_code[proc_code].id,
                        is_primary=is_primary,
                    )
                )

        for h_date, h_name, is_nat in HOLIDAYS_DATA:
            db.add(PublicHoliday(holiday_date=h_date, name=h_name, is_national=is_nat))

        for emp_key, start_d, end_d, l_type, l_status, reason in LEAVES_DATA:
            db.add(
                LeaveRequest(
                    employee_id=employees_by_key[emp_key].id,
                    start_date=start_d,
                    end_date=end_d,
                    leave_type=l_type,
                    status=l_status,
                    reason=reason,
                )
            )

        db.commit()
        return True
    except Exception:
        db.rollback()
        raise
    finally:
        if owns_session:
            db.close()


if __name__ == "__main__":
    created = seed_database()
    print("Seeded database successfully." if created else "Database already seeded.")
