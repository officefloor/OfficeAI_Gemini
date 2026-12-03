"""Tests the events OfficeAssistant reads."""

from __future__ import annotations

from officeai_gemini.events import EventBus, format_event


def test_keeps_events_for_a_client_that_connects_late():
    events = EventBus()
    events.emit("message", {"text": "one"})
    events.emit("done", {"text": "two"})

    listener, history = events.subscribe()
    assert [event.name for event in history] == ["message", "done"]
    _, later = events.subscribe(after_id=1)
    assert [event.name for event in later] == ["done"]
    events.unsubscribe(listener)


def test_close_ends_every_listener():
    events = EventBus()
    listener, _ = events.subscribe()

    events.close()

    assert listener.get_nowait() is None


def test_subscribing_after_close_ends_at_once():
    events = EventBus()
    events.close()

    listener, history = events.subscribe()

    assert history == []
    assert listener.get_nowait() is None


def test_formats_as_server_sent_events():
    events = EventBus()
    events.emit("message", {"text": "hello"})
    _, history = events.subscribe()

    formatted = format_event(history[0])

    assert formatted.startswith("id: 1\nevent: message\ndata: {")
    assert formatted.endswith("\n\n")
    assert '"text":"hello"' in formatted
