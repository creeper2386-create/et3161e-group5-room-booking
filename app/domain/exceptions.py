from typing import Any


class DomainError(Exception):
    """Base domain exception mapped cleanly to HTTP responses."""

    def __init__(
        self,
        message: str,
        status_code: int = 400,
        code: str = "DOMAIN_ERROR",
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.code = code
        self.details = details or {}


class ValidationError(DomainError):
    def __init__(self, message: str, details: dict[str, Any] | None = None) -> None:
        super().__init__(message, status_code=422, code="VALIDATION_ERROR", details=details)


class NotFoundError(DomainError):
    def __init__(self, message: str) -> None:
        super().__init__(message, status_code=404, code="NOT_FOUND")


class ConflictError(DomainError):
    def __init__(self, message: str, details: dict[str, Any] | None = None) -> None:
        super().__init__(message, status_code=409, code="CONFLICT", details=details)


class ForbiddenError(DomainError):
    def __init__(self, message: str = "Forbidden: insufficient role permissions.") -> None:
        super().__init__(message, status_code=403, code="FORBIDDEN")


class UnauthorizedError(DomainError):
    def __init__(self, message: str = "Invalid credentials or session expired.") -> None:
        super().__init__(message, status_code=401, code="UNAUTHORIZED")


class RetentionViolationError(ConflictError):
    def __init__(self, message: str, details: dict[str, Any] | None = None) -> None:
        super().__init__(message, details=details)
        self.code = "RETENTION_LOCK_ACTIVE"
