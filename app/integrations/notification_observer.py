"""Observer Pattern for multi-channel notifications (UC-14, FR-07)."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Protocol

from app.domain.enums import NotificationChannel
from app.repositories.interfaces import NotificationSink

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class NotificationEvent:
    recipient_user_id: int
    subject: str
    body: str
    request_id: int | None = None


class NotificationObserver(Protocol):
    def handle(self, event: NotificationEvent) -> None: ...


class EmailNotificationObserver:
    """Persists UEH email delivery log (stubbed outbound SMTP with retry-ready status)."""

    def __init__(self, sink: NotificationSink) -> None:
        self.sink = sink

    def handle(self, event: NotificationEvent) -> None:
        self.sink.save_notification(
            user_id=event.recipient_user_id,
            channel=NotificationChannel.UEH_EMAIL.value,
            subject=event.subject,
            body=event.body,
            request_id=event.request_id,
        )
        logger.info(
            "email_notification_dispatched",
            extra={"action": "UEH_EMAIL", "request_id": event.request_id},
        )


class PortalNotificationObserver:
    """Persists in-portal alert notification visible inside user inbox."""

    def __init__(self, sink: NotificationSink) -> None:
        self.sink = sink

    def handle(self, event: NotificationEvent) -> None:
        self.sink.save_notification(
            user_id=event.recipient_user_id,
            channel=NotificationChannel.PORTAL.value,
            subject=event.subject,
            body=event.body,
            request_id=event.request_id,
        )


class NotificationDispatcher:
    """Subject in Observer Pattern dispatching lifecycle events to all registered channels."""

    def __init__(self, observers: list[NotificationObserver]) -> None:
        self._observers = observers

    def notify(self, event: NotificationEvent) -> None:
        for observer in self._observers:
            observer.handle(event)

    @classmethod
    def with_sql_sink(cls, sink: NotificationSink) -> NotificationDispatcher:
        return cls(
            observers=[
                EmailNotificationObserver(sink),
                PortalNotificationObserver(sink),
            ]
        )
