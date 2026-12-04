"""Stand ins for the agent and the event stream, so tests need no model."""

from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncIterator
from typing import Any

from httpx import AsyncClient

from officeai_gemini.session import Session
from officeai_gemini.settings import configured_models


async def fake_models(api_key: str) -> list[dict[str, str]]:
    """Lists the configured models, without asking Gemini."""

    return configured_models()


class FakeAgent:
    """Answers with the same text, without a model."""

    def __init__(self, session: Session) -> None:
        self.session = session

    async def start(self) -> None:
        self.model = self.session.settings.model

    async def send(self, text: str) -> None:
        self.session.events.emit("message", {"text": f"Echo: {text}"})
        self.session.events.emit("done", {"text": f"Echo: {text}"})
        self.session._result()

    async def set_model(self, model: str) -> None:
        self.model = model

    async def stop(self) -> None:
        return None


class QuestionAgent:
    """Asks one question, then finishes with the answer."""

    def __init__(self, session: Session) -> None:
        self.session = session

    async def start(self) -> None:
        return None

    async def send(self, text: str) -> None:
        answer = await self.session.questions.ask("Which colour?", ["Blue", "Green"])
        self.session.events.emit("message", {"text": f"You chose {answer}."})
        self.session.events.emit("done", {"text": "Finished"})
        self.session._result()

    async def set_model(self, model: str) -> None:
        return None

    async def stop(self) -> None:
        return None


class BrokenAgent:
    """Cannot start, as when Gemini cannot be reached."""

    def __init__(self, session: Session) -> None:
        self.session = session

    async def start(self) -> None:
        raise RuntimeError("cannot start")

    async def send(self, text: str) -> None:
        return None

    async def set_model(self, model: str) -> None:
        return None

    async def stop(self) -> None:
        return None


async def event_stream(client: AsyncClient, url: str) -> AsyncIterator[tuple[str, dict[str, Any]]]:
    """Reads server sent events as (name, data)."""

    async with client.stream("GET", url) as response:
        assert response.status_code == 200, response.status_code
        name: str | None = None
        data: str | None = None
        async for line in response.aiter_lines():
            if line.startswith(":"):
                continue
            if line == "":
                if name is not None and data is not None:
                    yield name, json.loads(data)
                name, data = None, None
                continue
            field, _, value = line.partition(":")
            value = value.lstrip(" ")
            if field == "event":
                name = value
            elif field == "data":
                data = value


async def next_event(
    stream: AsyncIterator[tuple[str, dict[str, Any]]],
    name: str,
    timeout: float = 3.0,
) -> dict[str, Any]:
    """Waits for the next named event."""

    async def find() -> dict[str, Any]:
        async for event, data in stream:
            if event == name:
                return data
        raise AssertionError(f"No {name} event")

    return await asyncio.wait_for(find(), timeout)
