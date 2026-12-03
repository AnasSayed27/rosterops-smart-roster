from typing import Any
from fastapi import HTTPException, status


class AppBaseError(HTTPException):
    """Base HTTP exception carrying a machine-readable error code and context."""

    def __init__(
        self,
        status_code: int,
        error_code: str,
        message: str,
        details: dict[str, Any] | list[Any] | None = None,
    ) -> None:
        self.error_code = error_code
        self.message = message
        self.details = details or {}
        super().__init__(
            status_code=status_code,
            detail={
                "error_code": error_code,
                "message": message,
                "details": self.details,
            },
        )


class ResourceNotFoundError(AppBaseError):
    """Raised when a requested entity does not exist."""

    def __init__(
        self,
        resource: str,
        identifier: Any,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(
            status_code=status.HTTP_404_NOT_FOUND,
            error_code="RESOURCE_NOT_FOUND",
            message=f"{resource} with identifier '{identifier}' was not found.",
            details=details,
        )


class DuplicateAssignmentError(AppBaseError):
    """Raised when an assignment, rule, or unique record already exists."""

    def __init__(
        self,
        message: str,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(
            status_code=status.HTTP_409_CONFLICT,
            error_code="DUPLICATE_ASSIGNMENT",
            message=message,
            details=details,
        )


class RosterConflictError(AppBaseError):
    """Raised when a roster operation introduces a hard scheduling conflict."""

    def __init__(
        self,
        message: str,
        details: dict[str, Any] | list[Any] | None = None,
    ) -> None:
        super().__init__(
            status_code=status.HTTP_409_CONFLICT,
            error_code="ROSTER_CONFLICT",
            message=message,
            details=details,
        )


class CoverageGapError(AppBaseError):
    """Raised when mandatory brand-process staffing requirements cannot be met."""

    def __init__(
        self,
        message: str,
        details: dict[str, Any] | list[Any] | None = None,
    ) -> None:
        super().__init__(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            error_code="COVERAGE_GAP",
            message=message,
            details=details,
        )


class InvalidScheduleEditError(AppBaseError):
    """Raised when a manual roster edit violates domain or calendar constraints."""

    def __init__(
        self,
        message: str,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(
            status_code=status.HTTP_400_BAD_REQUEST,
            error_code="INVALID_SCHEDULE_EDIT",
            message=message,
            details=details,
        )


class ValidationRuleError(AppBaseError):
    """Raised when entity configuration violates operational rules."""

    def __init__(
        self,
        message: str,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            error_code="VALIDATION_RULE_ERROR",
            message=message,
            details=details,
        )
