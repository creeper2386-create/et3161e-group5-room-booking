from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.api.deps import get_client_ip, get_current_user
from app.api.schemas import LoginRequest, LoginResponse, UserOut
from app.db.database import get_db
from app.db.models import Unit, User
from app.services.auth_service import AuthService

router = APIRouter(prefix="/api/auth", tags=["Authentication (UC-01)"])


@router.post("/login", response_model=LoginResponse)
def login(payload: LoginRequest, request: Request, db: Session = Depends(get_db)) -> LoginResponse:
    token, user, unit = AuthService(db).authenticate(
        payload.username, payload.password, ip_address=get_client_ip(request)
    )
    return LoginResponse(
        access_token=token,
        user=UserOut(
            user_id=user.user_id,
            username=user.username,
            full_name=user.full_name,
            ueh_email=user.ueh_email,
            phone=user.phone,
            role=user.role,
            unit_id=user.unit_id,
            unit_name=unit.unit_name,
            is_active=user.is_active,
        ),
    )


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> UserOut:
    unit = db.get(Unit, user.unit_id)
    return UserOut(
        user_id=user.user_id,
        username=user.username,
        full_name=user.full_name,
        ueh_email=user.ueh_email,
        phone=user.phone,
        role=user.role,
        unit_id=user.unit_id,
        unit_name=unit.unit_name if unit else None,
        is_active=user.is_active,
    )
