from abc import ABC, abstractmethod
from datetime import date

from app.domain.rules import RuleConfig


class ConfigRepository(ABC):
    @abstractmethod
    def get_rule_config(self) -> RuleConfig: ...

    @abstractmethod
    def get_all_kv(self) -> dict[str, str]: ...

    @abstractmethod
    def set_kv(self, key: str, value: str, updated_by: int | None = None) -> None: ...


class AuditRepository(ABC):
    @abstractmethod
    def append(
        self,
        action: str,
        details: str,
        actor_id: int | None = None,
        request_id: int | None = None,
        old_status: str | None = None,
        new_status: str | None = None,
        ip_address: str | None = None,
    ) -> None: ...


class NotificationSink(ABC):
    @abstractmethod
    def save_notification(
        self,
        user_id: int,
        channel: str,
        subject: str,
        body: str,
        request_id: int | None = None,
    ) -> None: ...


class AvailabilityQueryPort(ABC):
    @abstractmethod
    def get_uis_occupied_room_ids(self, target_date: date, shift: str) -> set[int]: ...
