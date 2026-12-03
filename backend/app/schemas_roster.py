from datetime import date
from pydantic import BaseModel, Field, model_validator

from app.enums import (
    CalendarType,
    ConflictSeverity,
    LeaveStatus,
    LeaveType,
    RosterStatus,
)
from app.schemas_org import ORMBase, _validate_weekday_list


class PublicHolidayBase(BaseModel):
    holiday_date: date
    name: str = Field(min_length=1, max_length=120)
    is_national: bool = True


class PublicHolidayCreate(PublicHolidayBase):
    pass


class PublicHolidayUpdate(BaseModel):
    holiday_date: date | None = None
    name: str | None = Field(default=None, min_length=1, max_length=120)
    is_national: bool | None = None


class PublicHolidayRead(ORMBase, PublicHolidayBase):
    id: int


class LeaveRequestBase(BaseModel):
    employee_id: int
    start_date: date
    end_date: date
    leave_type: LeaveType
    status: LeaveStatus = LeaveStatus.APPROVED
    reason: str | None = None

    @model_validator(mode="after")
    def validate_date_range(self) -> "LeaveRequestBase":
        if self.end_date < self.start_date:
            raise ValueError("end_date must be on or after start_date.")
        return self


class LeaveRequestCreate(LeaveRequestBase):
    pass


class LeaveRequestUpdate(BaseModel):
    start_date: date | None = None
    end_date: date | None = None
    leave_type: LeaveType | None = None
    status: LeaveStatus | None = None
    reason: str | None = None


class LeaveRequestRead(ORMBase, LeaveRequestBase):
    id: int


class RosterEntryCreate(BaseModel):
    roster_month: str = Field(pattern=r"^\d{4}-\d{2}$")
    work_date: date
    employee_id: int
    brand_id: int | None = None
    process_id: int | None = None
    status: RosterStatus
    is_manual_override: bool = True
    notes: str | None = None


class RosterEntryUpdate(BaseModel):
    brand_id: int | None = None
    process_id: int | None = None
    status: RosterStatus | None = None
    is_manual_override: bool = True
    notes: str | None = None


class RosterEntryRead(ORMBase):
    id: int
    roster_month: str
    work_date: date
    employee_id: int
    brand_id: int | None
    process_id: int | None
    status: RosterStatus
    is_manual_override: bool
    notes: str | None


class RosterConflictRead(ORMBase):
    id: int
    roster_month: str
    work_date: date
    brand_id: int | None
    process_id: int | None
    employee_id: int | None
    conflict_type: str
    severity: ConflictSeverity
    message: str
    suggested_resolution: str | None
    is_resolved: bool


class RosterGenerateRequest(BaseModel):
    month: str = Field(pattern=r"^\d{4}-\d{2}$")
    force_regenerate: bool = True
    preserve_manual_overrides: bool = False


class RosterGenerateSummary(BaseModel):
    month: str
    total_entries: int
    working_entries: int
    conflict_count: int
    mandatory_conflicts: int
    preference_conflicts: int
    coverage_rate: float


class RosterGenerateResponse(BaseModel):
    summary: RosterGenerateSummary
    conflicts: list[RosterConflictRead]


class CoverageCell(BaseModel):
    work_date: date
    brand_id: int
    brand_code: str
    brand_name: str
    process_id: int
    process_code: str
    required_staff: int
    assigned_staff: int
    is_operating_day: bool
    status: str
    assigned_employee_ids: list[int]


class RosterQueryResponse(BaseModel):
    month: str
    entries: list[RosterEntryRead]
    conflicts: list[RosterConflictRead]
    coverage: list[CoverageCell]
    summary: RosterGenerateSummary


class RosterEditImpactResponse(BaseModel):
    entry: RosterEntryRead
    conflicts: list[RosterConflictRead]
    newly_introduced_conflicts: list[RosterConflictRead]
    resolved_conflicts: int


class SimulateChangeRequest(BaseModel):
    month: str = Field(pattern=r"^\d{4}-\d{2}$")
    employee_id: int | None = None
    start_date: date | None = None
    end_date: date | None = None
    leave_type: LeaveType = LeaveType.UNAVAILABLE
    rule_id: int | None = None
    new_calendar_type: CalendarType | None = None
    new_custom_working_days: list[int] | None = None
    new_min_staff: int | None = Field(default=None, ge=1)

    @model_validator(mode="after")
    def validate_sim_custom_days(self) -> "SimulateChangeRequest":
        if self.new_custom_working_days is not None:
            self.new_custom_working_days = _validate_weekday_list(self.new_custom_working_days)
        return self


class BackupCandidate(BaseModel):
    employee_id: int
    employee_name: str
    pod_name: str
    reason: str
    is_same_pod: bool
    has_process_skill: bool


class SimulationImpactItem(BaseModel):
    work_date: date
    brand_id: int
    brand_code: str
    brand_name: str
    process_id: int
    process_code: str
    previous_staff: int
    simulated_staff: int
    required_staff: int
    absorbed_by_team: bool
    backup_candidates: list[BackupCandidate]
    message: str


class SimulateChangeResponse(BaseModel):
    month: str
    affected_days: int
    new_gap_count: int
    absorbed_count: int
    impacts: list[SimulationImpactItem]
