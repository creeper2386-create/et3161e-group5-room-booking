"""Authentication service (UC-01, FR-01, NFR-03)."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import create_access_token, verify_password
from app.db.models import Unit, User
from app.domain.exceptions import UnauthorizedError
from app.repositories.sql_repositories import SqlAuditRepository


class AuthService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.audit = SqlAuditRepository(db)

    def authenticate(
        self, username: str, password: str, ip_address: str | None = None
    ) -> tuple[str, User, Unit]:
        user = self.db.scalar(select(User).where(User.username == username.strip()))
        if user is None or not user.is_active or not verify_password(password, user.password_hash):
            self.audit.append(
                action="LOGIN_FAILED",
                details=f"Failed login attempt for username '{username}'.",
                ip_address=ip_address,
            )
            self.db.commit()
            raise UnauthorizedError("Invalid username or password.")

        unit = self.db.get(Unit, user.unit_id)
        if unit is None:
            raise UnauthorizedError("User is not assigned to a valid organizational unit.")

        token = create_access_token(
            subject=user.username,
            role=user.role,
            extra_claims={"uid": user.user_id, "unit_id": user.unit_id},
        )
        self.audit.append(
            action="LOGIN_SUCCESS",
            actor_id=user.user_id,
            details=f"Authenticated role={user.role} via SSO/credentials.",
            ip_address=ip_address,
        )
        self.db.commit()
        return token, user, unit
