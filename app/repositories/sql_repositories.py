from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import utc_now
from app.db.models import AuditLog, Notification, SystemConfig
from app.domain.rules import RuleConfig
from app.repositories.interfaces import AuditRepository, ConfigRepository, NotificationSink


class SqlConfigRepository(ConfigRepository):
    def __init__(self, db: Session) -> None:
        self.db = db

    def get_all_kv(self) -> dict[str, str]:
        rows = self.db.scalars(select(SystemConfig)).all()
        return {row.config_key: row.config_value for row in rows}

    def get_rule_config(self) -> RuleConfig:
        return RuleConfig.from_kv(self.get_all_kv())

    def set_kv(self, key: str, value: str, updated_by: int | None = None) -> None:
        row = self.db.get(SystemConfig, key)
        if row is None:
            row = SystemConfig(
                config_key=key,
                config_value=value,
                description="Configured via UC-03",
                updated_by=updated_by,
                updated_at=utc_now(),
            )
            self.db.add(row)
        else:
            row.config_value = value
            row.updated_by = updated_by
            row.updated_at = utc_now()
        self.db.flush()


class SqlAuditRepository(AuditRepository):
    """Append-only audit trail repository (NFR-04, FR-11)."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def append(
        self,
        action: str,
        details: str,
        actor_id: int | None = None,
        request_id: int | None = None,
        old_status: str | None = None,
        new_status: str | None = None,
        ip_address: str | None = None,
    ) -> None:
        entry = AuditLog(
            request_id=request_id,
            actor_id=actor_id,
            action=action,
            old_status=old_status,
            new_status=new_status,
            details=details,
            ip_address=ip_address,
            timestamp=utc_now(),
        )
        self.db.add(entry)
        self.db.flush()


class SqlNotificationSink(NotificationSink):
    def __init__(self, db: Session) -> None:
        self.db = db

    def save_notification(
        self,
        user_id: int,
        channel: str,
        subject: str,
        body: str,
        request_id: int | None = None,
    ) -> None:
        notif = Notification(
            user_id=user_id,
            request_id=request_id,
            channel=channel,
            subject=subject,
            body=body,
            delivery_status="SENT",
            retry_count=0,
            is_read=False,
            sent_at=utc_now(),
        )
        self.db.add(notif)
        self.db.flush()
