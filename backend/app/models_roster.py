from datetime import date
from sqlalchemy import Boolean, Date, Enum as SAEnum, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.enums import ConflictSeverity, LeaveStatus, LeaveType, RosterStatus
from app.models_org import _enum_values


class PublicHoliday(Base):
    """Calendar dates observed as public holidays by holiday-aware brand rules."""

    __tablename__ = "public_holidays"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    holiday_date: Mapped[date] = mapped_column(Date, unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    is_national: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class LeaveRequest(Base):
    """Employee planned leaves, comp-offs, sick leaves, and unavailability windows."""

    __tablename__ = "leave_requests"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    employee_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("employees.id", ondelete="CASCADE"), nullable=False
    )
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False)
    leave_type: Mapped[LeaveType] = mapped_column(
        SAEnum(LeaveType, values_callable=_enum_values, native_enum=False),
        nullable=False,
    )
    status: Mapped[LeaveStatus] = mapped_column(
        SAEnum(LeaveStatus, values_callable=_enum_values, native_enum=False),
        default=LeaveStatus.APPROVED,
        nullable=False,
    )
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)

    employee: Mapped["Employee"] = relationship(
        "Employee", back_populates="leave_requests"
    )


class RosterEntry(Base):
    """Generated or manually edited daily schedule cell for an employee."""

    __tablename__ = "roster_entries"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    roster_month: Mapped[str] = mapped_column(String(7), index=True, nullable=False)
    work_date: Mapped[date] = mapped_column(Date, index=True, nullable=False)
    employee_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("employees.id", ondelete="CASCADE"), nullable=False
    )
    brand_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("brands.id", ondelete="CASCADE"), nullable=True
    )
    process_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("processes.id", ondelete="CASCADE"), nullable=True
    )
    status: Mapped[RosterStatus] = mapped_column(
        SAEnum(RosterStatus, values_callable=_enum_values, native_enum=False),
        nullable=False,
    )
    is_manual_override: Mapped[bool] = mapped_column(
        Boolean, default=False, nullable=False
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    employee: Mapped["Employee"] = relationship(
        "Employee", back_populates="roster_entries"
    )
    brand: Mapped["Brand | None"] = relationship("Brand")
    process: Mapped["Process | None"] = relationship("Process")


class RosterConflict(Base):
    """Detected mandatory coverage gap or preference override with backup suggestions."""

    __tablename__ = "roster_conflicts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    roster_month: Mapped[str] = mapped_column(String(7), index=True, nullable=False)
    work_date: Mapped[date] = mapped_column(Date, index=True, nullable=False)
    brand_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("brands.id", ondelete="CASCADE"), nullable=True
    )
    process_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("processes.id", ondelete="CASCADE"), nullable=True
    )
    employee_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("employees.id", ondelete="CASCADE"), nullable=True
    )
    conflict_type: Mapped[str] = mapped_column(String(64), nullable=False)
    severity: Mapped[ConflictSeverity] = mapped_column(
        SAEnum(ConflictSeverity, values_callable=_enum_values, native_enum=False),
        nullable=False,
    )
    message: Mapped[str] = mapped_column(Text, nullable=False)
    suggested_resolution: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_resolved: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    brand: Mapped["Brand | None"] = relationship("Brand")
    process: Mapped["Process | None"] = relationship("Process")
    employee: Mapped["Employee | None"] = relationship("Employee")
