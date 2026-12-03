import enum


class CalendarType(str, enum.Enum):
    """Operating calendar rules for a brand-process combination."""

    DAYS_365 = "365_DAYS"
    EXCEPT_PUBLIC_HOLIDAYS = "EXCEPT_PUBLIC_HOLIDAYS"
    NO_SUNDAYS_OR_HOLIDAYS = "NO_SUNDAYS_OR_HOLIDAYS"
    CUSTOM_DAYS = "CUSTOM_DAYS"


class LeaveType(str, enum.Enum):
    """Employee absence and unavailability classifications."""

    PLANNED_LEAVE = "PLANNED_LEAVE"
    COMP_OFF = "COMP_OFF"
    SICK_LEAVE = "SICK_LEAVE"
    UNAVAILABLE = "UNAVAILABLE"


class LeaveStatus(str, enum.Enum):
    """Approval workflow states for employee leave requests."""

    APPROVED = "APPROVED"
    PENDING = "PENDING"
    REJECTED = "REJECTED"


class RosterStatus(str, enum.Enum):
    """Daily roster entry statuses visible across stakeholder views."""

    WORKING = "WORKING"
    WEEKLY_OFF = "WEEKLY_OFF"
    PUBLIC_HOLIDAY = "PUBLIC_HOLIDAY"
    PLANNED_LEAVE = "PLANNED_LEAVE"
    COMP_OFF = "COMP_OFF"


class ConflictSeverity(str, enum.Enum):
    """Distinguishes hard coverage blockers from soft preference overrides."""

    MANDATORY = "MANDATORY"
    PREFERENCE = "PREFERENCE"
