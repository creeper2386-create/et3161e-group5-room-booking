from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.api.deps import get_client_ip, require_roles
from app.api.schemas import AnnualPlanOut, ApprovalDecisionIn, RoomRequestOut
from app.db.database import get_db
from app.db.models import User
from app.domain.enums import UserRole
from app.services.approval_service import ApprovalService

router = APIRouter(prefix="/api/approvals", tags=["Unit & Youth Union Approval (UC-09)"])

APPROVER_ROLES = (UserRole.UNIT_LEADER, UserRole.YOUTH_UNION, UserRole.SYSTEM_ADMIN)


@router.get("/pending")
def list_pending_approvals(
    user: User = Depends(require_roles(*APPROVER_ROLES)),
    db: Session = Depends(get_db),
) -> dict:
    data = ApprovalService(db).list_pending(user)
    return {
        "requests": [
            RoomRequestOut.model_validate(r).model_dump(mode="json") for r in data["requests"]
        ],
        "annual_plans": [
            AnnualPlanOut.model_validate(p).model_dump(mode="json") for p in data["annual_plans"]
        ],
    }


@router.post("/requests/{request_id}/decision", response_model=RoomRequestOut)
def decide_request(
    request_id: int,
    payload: ApprovalDecisionIn,
    request: Request,
    user: User = Depends(
        require_roles(UserRole.YOUTH_UNION, UserRole.UNIT_LEADER, UserRole.SYSTEM_ADMIN)
    ),
    db: Session = Depends(get_db),
) -> RoomRequestOut:
    req = ApprovalService(db).decide_request(
        request_id, user, payload.decision, payload.reason, ip_address=get_client_ip(request)
    )
    return RoomRequestOut.model_validate(req)


@router.post("/annual-plans/{plan_id}/decision")
def decide_annual_plan(
    plan_id: int,
    payload: ApprovalDecisionIn,
    request: Request,
    user: User = Depends(require_roles(UserRole.UNIT_LEADER, UserRole.SYSTEM_ADMIN)),
    db: Session = Depends(get_db),
) -> dict:
    plan, spawned = ApprovalService(db).decide_annual_plan(
        plan_id,
        user,
        payload.decision,
        payload.reason,
        payload.overdue_justification,
        ip_address=get_client_ip(request),
    )
    return {
        "plan": AnnualPlanOut.model_validate(plan).model_dump(mode="json"),
        "spawned_requests": [
            RoomRequestOut.model_validate(r).model_dump(mode="json") for r in spawned
        ],
    }
