from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Protocol


@dataclass(frozen=True)
class CalendarSlot:
    start: datetime
    end: datetime
    timezone: str


class GmailProvider(Protocol):
    def send(self, recipient: str, subject: str, body: str, thread_id: str | None = None) -> str: ...


class CalendarProvider(Protocol):
    def availability(self, interviewer_ids: list[str], start: datetime, end: datetime) -> bool: ...
    def create_event(self, title: str, slot: CalendarSlot, attendees: list[str], idempotency_key: str) -> str: ...


class DemoGmail:
    def __init__(self) -> None:
        self.sent: list[dict] = []

    def send(self, recipient: str, subject: str, body: str, thread_id: str | None = None) -> str:
        thread_id = thread_id or f"demo-thread-{len(self.sent) + 1}"
        self.sent.append({"recipient": recipient, "subject": subject, "body": body, "thread_id": thread_id})
        return thread_id


class DemoCalendar:
    def __init__(self) -> None:
        self.busy: set[tuple[datetime, datetime]] = set()
        self.events: dict[str, dict] = {}
        self.conflict_once_for: tuple[datetime, datetime] | None = None

    def availability(self, interviewer_ids: list[str], start: datetime, end: datetime) -> bool:
        key = (start, end)
        if self.conflict_once_for == key:
            self.busy.add(key)
            self.conflict_once_for = None
        return key not in self.busy

    def create_event(self, title: str, slot: CalendarSlot, attendees: list[str], idempotency_key: str) -> str:
        for event_id, event in self.events.items():
            if event["idempotency_key"] == idempotency_key:
                return event_id
        event_id = f"demo-event-{len(self.events) + 1}"
        self.events[event_id] = {"title": title, "slot": slot, "attendees": attendees, "idempotency_key": idempotency_key}
        self.busy.add((slot.start, slot.end))
        return event_id
