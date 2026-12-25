from collections.abc import Callable

import jwt
from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import decode_access_token
from app.db.database import get_db
from app.db.models import User
from app.domain.enums import UserRole
from app.domain.exceptions import ForbiddenError, UnauthorizedError
from app.repositories.sql_repositories import SqlAuditRepository

bearer_scheme = HTTPBearer(auto_error=False)


def get_client_ip(request: Request) -> str | None:
    return request.client.host if request.client else None


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    if credentials is None or not credentials.credentials:
        raise UnauthorizedError("Authentication bearer token required.")
    try:
        payload = decode_access_token(credentials.credentials)
    except jwt.PyJWTError as exc:
        raise UnauthorizedError("Invalid or expired authentication token.") from exc

    username = payload.get("sub")
    if not username:
        raise UnauthorizedError("Invalid token subject.")
    user = db.scalar(select(User).where(User.username == username, User.is_active))
    if user is None:
        raise UnauthorizedError("User account is missing or deactivated.")
    return user


def require_roles(*allowed_roles: UserRole) -> Callable[..., User]:
    """Server-side RBAC guard logging HTTP 403 attempts to AuditLog (NFR-03, TC-12)."""
    allowed = {r.value for r in allowed_roles}

    def dependency(
        request: Request,
        user: User = Depends(get_current_user),
        db: Session = Depends(get_db),
    ) -> User:
        if user.role not in allowed:
            audit = SqlAuditRepository(db)
            audit.append(
                action="UNAUTHORIZED_ACCESS_ATTEMPT",
                actor_id=user.user_id,
                details=(
                    f"Role '{user.role}' denied on {request.method} {request.url.path}. "
                    f"Allowed={sorted(allowed)}."
                ),
                ip_address=get_client_ip(request),
            )
            db.commit()
            raise ForbiddenError(
                f"Access denied for role '{user.role}' on {request.url.path} (NFR-03)."
            )
        return user

    return dependency
