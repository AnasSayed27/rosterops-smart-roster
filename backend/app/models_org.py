from sqlalchemy import (
    JSON,
    Boolean,
    Enum as SAEnum,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.enums import CalendarType


def _enum_values(enum_cls):
    return [member.value for member in enum_cls]


class Pod(Base):
    """Operational pod grouping employees, a pod lead, and client brands."""

    __tablename__ = "pods"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    lead_employee_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey(
            "employees.id",
            ondelete="SET NULL",
            use_alter=True,
            name="fk_pod_lead_employee",
        ),
        nullable=True,
    )
    lead_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)

    employees: Mapped[list["Employee"]] = relationship(
        "Employee",
        back_populates="pod",
        foreign_keys="Employee.pod_id",
    )
    lead_employee: Mapped["Employee | None"] = relationship(
        "Employee",
        foreign_keys=[lead_employee_id],
        post_update=True,
    )
    brands: Mapped[list["Brand"]] = relationship("Brand", back_populates="pod")


class Employee(Base):
    """Operations specialist with fixed weekly offs, preferences, and pod membership."""

    __tablename__ = "employees"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    email: Mapped[str] = mapped_column(String(180), unique=True, nullable=False)
    role: Mapped[str] = mapped_column(String(100), nullable=False)
    pod_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("pods.id", ondelete="RESTRICT"), nullable=False
    )
    is_pod_lead: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    weekly_off_days: Mapped[list[int]] = mapped_column(
        JSON, default=list, nullable=False
    )
    preferred_off_days: Mapped[list[int]] = mapped_column(
        JSON, default=list, nullable=False
    )
    max_working_days_per_week: Mapped[int] = mapped_column(
        Integer, default=6, nullable=False
    )
    shift_type: Mapped[str] = mapped_column(String(32), default="DAY", nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    pod: Mapped["Pod"] = relationship(
        "Pod", back_populates="employees", foreign_keys=[pod_id]
    )
    assignments: Mapped[list["Assignment"]] = relationship(
        "Assignment", back_populates="employee", cascade="all, delete-orphan"
    )
    leave_requests: Mapped[list["LeaveRequest"]] = relationship(
        "LeaveRequest", back_populates="employee", cascade="all, delete-orphan"
    )
    roster_entries: Mapped[list["RosterEntry"]] = relationship(
        "RosterEntry", back_populates="employee", cascade="all, delete-orphan"
    )


class Brand(Base):
    """Client brand assigned to a pod and governed by per-process operating rules."""

    __tablename__ = "brands"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    code: Mapped[str] = mapped_column(String(24), unique=True, nullable=False)
    pod_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("pods.id", ondelete="RESTRICT"), nullable=False
    )
    tier: Mapped[str] = mapped_column(String(40), default="STANDARD", nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    pod: Mapped["Pod"] = relationship("Pod", back_populates="brands")
    rules: Mapped[list["BrandProcessRule"]] = relationship(
        "BrandProcessRule", back_populates="brand", cascade="all, delete-orphan"
    )
    assignments: Mapped[list["Assignment"]] = relationship(
        "Assignment", back_populates="brand", cascade="all, delete-orphan"
    )


class Process(Base):
    """Operational service line (e.g., CS, ACC, Retention, NDR, OV)."""

    __tablename__ = "processes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    code: Mapped[str] = mapped_column(String(24), unique=True, nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)

    rules: Mapped[list["BrandProcessRule"]] = relationship(
        "BrandProcessRule", back_populates="process", cascade="all, delete-orphan"
    )
    assignments: Mapped[list["Assignment"]] = relationship(
        "Assignment", back_populates="process", cascade="all, delete-orphan"
    )


class BrandProcessRule(Base):
    """Defines operating calendar and staffing headcount required for a brand process."""

    __tablename__ = "brand_process_rules"
    __table_args__ = (
        UniqueConstraint("brand_id", "process_id", name="uq_brand_process_rule"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    brand_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("brands.id", ondelete="CASCADE"), nullable=False
    )
    process_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("processes.id", ondelete="CASCADE"), nullable=False
    )
    calendar_type: Mapped[CalendarType] = mapped_column(
        SAEnum(CalendarType, values_callable=_enum_values, native_enum=False),
        nullable=False,
    )
    custom_working_days: Mapped[list[int]] = mapped_column(
        JSON, default=list, nullable=False
    )
    min_staff: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    priority: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    shift_type: Mapped[str] = mapped_column(String(32), default="DAY", nullable=False)

    brand: Mapped["Brand"] = relationship("Brand", back_populates="rules")
    process: Mapped["Process"] = relationship("Process", back_populates="rules")


class Assignment(Base):
    """Maps an employee's skill/ownership to a specific brand and process."""

    __tablename__ = "assignments"
    __table_args__ = (
        UniqueConstraint(
            "employee_id", "brand_id", "process_id", name="uq_emp_brand_process"
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    employee_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("employees.id", ondelete="CASCADE"), nullable=False
    )
    brand_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("brands.id", ondelete="CASCADE"), nullable=False
    )
    process_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("processes.id", ondelete="CASCADE"), nullable=False
    )
    is_primary: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    employee: Mapped["Employee"] = relationship("Employee", back_populates="assignments")
    brand: Mapped["Brand"] = relationship("Brand", back_populates="assignments")
    process: Mapped["Process"] = relationship("Process", back_populates="assignments")
