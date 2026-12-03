from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.enums import CalendarType


class ORMBase(BaseModel):
    """Base schema configured for SQLAlchemy 2.0 ORM attribute loading."""

    model_config = ConfigDict(from_attributes=True)


def _validate_weekday_list(values: list[int]) -> list[int]:
    for day in values:
        if day < 0 or day > 6:
            raise ValueError("Weekday indices must be between 0 (Mon) and 6 (Sun).")
    return sorted(set(values))


class PodBase(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    lead_employee_id: int | None = None
    lead_name: str | None = Field(default=None, max_length=120)
    description: str | None = None


class PodCreate(PodBase):
    pass


class PodUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    lead_employee_id: int | None = None
    lead_name: str | None = Field(default=None, max_length=120)
    description: str | None = None


class PodRead(ORMBase, PodBase):
    id: int


class EmployeeBase(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    email: str = Field(min_length=3, max_length=180)
    role: str = Field(min_length=1, max_length=100)
    pod_id: int
    is_pod_lead: bool = False
    weekly_off_days: list[int] = Field(default_factory=lambda: [6])
    preferred_off_days: list[int] = Field(default_factory=list)
    max_working_days_per_week: int = Field(default=6, ge=1, le=7)
    shift_type: str = Field(default="DAY", max_length=32)
    is_active: bool = True

    @field_validator("weekly_off_days", "preferred_off_days")
    @classmethod
    def check_weekdays(cls, value: list[int]) -> list[int]:
        return _validate_weekday_list(value)


class EmployeeCreate(EmployeeBase):
    pass


class EmployeeUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    email: str | None = Field(default=None, min_length=3, max_length=180)
    role: str | None = Field(default=None, min_length=1, max_length=100)
    pod_id: int | None = None
    is_pod_lead: bool | None = None
    weekly_off_days: list[int] | None = None
    preferred_off_days: list[int] | None = None
    max_working_days_per_week: int | None = Field(default=None, ge=1, le=7)
    shift_type: str | None = Field(default=None, max_length=32)
    is_active: bool | None = None

    @field_validator("weekly_off_days", "preferred_off_days")
    @classmethod
    def check_optional_weekdays(cls, value: list[int] | None) -> list[int] | None:
        if value is None:
            return None
        return _validate_weekday_list(value)


class EmployeeRead(ORMBase, EmployeeBase):
    id: int


class BrandBase(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    code: str = Field(min_length=1, max_length=24)
    pod_id: int
    tier: str = Field(default="STANDARD", max_length=40)
    is_active: bool = True


class BrandCreate(BrandBase):
    pass


class BrandUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    code: str | None = Field(default=None, min_length=1, max_length=24)
    pod_id: int | None = None
    tier: str | None = Field(default=None, max_length=40)
    is_active: bool | None = None


class BrandRead(ORMBase, BrandBase):
    id: int


class ProcessBase(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    code: str = Field(min_length=1, max_length=24)
    description: str | None = None


class ProcessCreate(ProcessBase):
    pass


class ProcessUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    code: str | None = Field(default=None, min_length=1, max_length=24)
    description: str | None = None


class ProcessRead(ORMBase, ProcessBase):
    id: int


class BrandProcessRuleBase(BaseModel):
    brand_id: int
    process_id: int
    calendar_type: CalendarType
    custom_working_days: list[int] = Field(default_factory=list)
    min_staff: int = Field(default=1, ge=1)
    priority: int = Field(default=1, ge=1)
    shift_type: str = Field(default="DAY", max_length=32)

    @field_validator("custom_working_days")
    @classmethod
    def check_custom_days(cls, value: list[int]) -> list[int]:
        return _validate_weekday_list(value)


class BrandProcessRuleCreate(BrandProcessRuleBase):
    pass


class BrandProcessRuleUpdate(BaseModel):
    calendar_type: CalendarType | None = None
    custom_working_days: list[int] | None = None
    min_staff: int | None = Field(default=None, ge=1)
    priority: int | None = Field(default=None, ge=1)
    shift_type: str | None = Field(default=None, max_length=32)

    @field_validator("custom_working_days")
    @classmethod
    def check_optional_custom_days(cls, value: list[int] | None) -> list[int] | None:
        if value is None:
            return None
        return _validate_weekday_list(value)


class BrandProcessRuleRead(ORMBase, BrandProcessRuleBase):
    id: int


class AssignmentBase(BaseModel):
    employee_id: int
    brand_id: int
    process_id: int
    is_primary: bool = True


class AssignmentCreate(AssignmentBase):
    pass


class AssignmentUpdate(BaseModel):
    is_primary: bool | None = None


class AssignmentRead(ORMBase, AssignmentBase):
    id: int
