"""Server sent events for one session."""

from __future__ import annotations

import asyncio
import json
from collections import deque
from dataclasses import dataclass
from typing import Any

SIGNED_OUT = "signed_out"
BILLING = "billing"
BUSY = "busy"
TOO_MANY_STEPS = "too_many_steps"
NOT_UNDERSTOOD = "not_understood"
UNANSWERED = "unanswered"
TOOLS_UNAVAILABLE = "tools_unavailable"
FAILED = "failed"

REASONS = frozenset(
    {SIGNED_OUT, BILLING, BUSY, TOO_MANY_STEPS, NOT_UNDERSTOOD, UNANSWERED, TOOLS_UNAVAILABLE, FAILED}
)


@dataclass(frozen=True)
class Event:
    """One event of the agent interface."""

    id: int
    name: str
    data: dict[str, Any]


def format_event(event: Event) -> str:
    """Formats an event as server sent events."""

    data = json.dumps(event.data, ensure_ascii=False, separators=(",", ":"))
    return f"id: {event.id}\nevent: {event.name}\ndata: {data}\n\n"


class EventBus:
    """Events of a session, kept for a client that connects or reconnects."""

    def __init__(self, most_events: int = 1000) -> None:
        self._events: deque[Event] = deque(maxlen=most_events)
        self._subscribers: set[asyncio.Queue[Event | None]] = set()
        self._next_id = 1
        self._closed = False

    def emit(self, name: str, data: dict[str, Any]) -> None:
        """Adds an event and gives it to every listener."""

        if self._closed:
            return
        event = Event(self._next_id, name, data)
        self._next_id += 1
        self._events.append(event)
        for listener in list(self._subscribers):
            try:
                listener.put_nowait(event)
            except asyncio.QueueFull:
                self._subscribers.discard(listener)

    def fail(self, reason: str) -> None:
        """Ends the turn with an error event, for one of the fixed reasons."""

        self.emit("error", {"reason": reason if reason in REASONS else FAILED})

    def subscribe(self, after_id: int | None = None) -> tuple[asyncio.Queue[Event | None], list[Event]]:
        """Starts a listener, with the events it has not seen yet."""

        listener: asyncio.Queue[Event | None] = asyncio.Queue(maxsize=1000)
        if self._closed:
            listener.put_nowait(None)
            return listener, []
        self._subscribers.add(listener)
        history = [event for event in self._events if after_id is None or event.id > after_id]
        return listener, history

    def unsubscribe(self, listener: asyncio.Queue[Event | None]) -> None:
        """Stops a listener."""

        self._subscribers.discard(listener)

    def close(self) -> None:
        """Ends every listener, as the session has ended."""

        if self._closed:
            return
        self._closed = True
        for listener in list(self._subscribers):
            try:
                listener.put_nowait(None)
            except asyncio.QueueFull:
                pass
        self._subscribers.clear()
