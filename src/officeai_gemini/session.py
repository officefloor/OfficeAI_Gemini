"""One conversation with the person."""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Callable
from dataclasses import replace
from typing import Protocol

from .agent import GeminiAgent
from .auth import Auth, sign_in_message
from .events import EventBus
from .questions import QuestionRegistry
from .settings import Settings

LOGGER = logging.getLogger(__name__)


class Agent(Protocol):
    """What a session needs from an agent."""

    async def start(self) -> None: ...

    async def send(self, text: str) -> None: ...

    async def set_model(self, model: str) -> None: ...

    async def stop(self) -> None: ...


AgentFactory = Callable[["Session"], Agent]


class SessionClosed(Exception):
    """Raised when a message arrives after the session ended."""


class Session:
    """A conversation, with its events and its agent."""

    def __init__(
        self,
        session_id: str,
        application: str,
        settings: Settings,
        auth: Auth,
        agent_factory: AgentFactory | None = None,
    ) -> None:
        self.id = session_id
        self.application = application
        self.settings = settings
        self.auth = auth
        self.folder = settings.work / application
        self.events = EventBus()
        self.questions = QuestionRegistry(self.events)
        self._agent_factory = agent_factory or self._new_agent
        self._agent: Agent | None = None
        self._inbox: asyncio.Queue[str | None] = asyncio.Queue()
        self._runner: asyncio.Task[None] | None = None
        self._turn_done = asyncio.Event()
        self._closed = False

    async def start(self) -> None:
        """Creates the application's folder and starts listening."""

        self.folder.mkdir(parents=True, exist_ok=True)
        self._runner = asyncio.create_task(self._run())

    async def send(self, text: str) -> None:
        """Queues what the person said or a fixed instruction."""

        if self._closed:
            raise SessionClosed()
        await self._inbox.put(text)

    async def set_model(self, model: str) -> None:
        """Changes the model, for this session and its agent."""

        self.settings = replace(self.settings, model=model)
        if self._agent is not None:
            await self._agent.set_model(model)

    async def delete(self) -> None:
        """Ends the session and stops the agent's work."""

        if self._closed:
            return
        self._closed = True
        await self._inbox.put(None)
        runner = self._runner
        self._runner = None
        if runner is not None and not runner.done():
            runner.cancel()
            try:
                await runner
            except (asyncio.CancelledError, Exception):
                pass
        self.questions.cancel_all()
        await self._stop_agent()
        self.events.close()

    def _new_agent(self, session: "Session") -> Agent:
        return GeminiAgent(
            self.settings,
            self.auth,
            self.application,
            self.folder,
            self.events,
            self.questions,
            self._result,
        )

    def _result(self) -> None:
        """Called by the agent when a turn has finished."""

        self._turn_done.set()

    async def _run(self) -> None:
        """Handles one message at a time, so the person sees each answer."""

        try:
            while True:
                text = await self._inbox.get()
                if text is None:
                    return
                if not self.auth.is_ready():
                    self.events.emit("error", {"message": sign_in_message(self.auth)})
                    continue
                try:
                    await self._ensure_agent()
                    if self._agent is None:
                        raise RuntimeError("Gemini is not connected")
                    self._turn_done.clear()
                    await self._agent.send(text)
                    await self._turn_done.wait()
                except asyncio.CancelledError:
                    raise
                except Exception as error:
                    LOGGER.warning("Gemini could not run: %s", type(error).__name__)
                    self.events.emit(
                        "error",
                        {"message": f"{self.settings.name} could not start. Check the sign in and try again."},
                    )
                    await self._stop_agent()
        finally:
            await self._stop_agent()

    async def _ensure_agent(self) -> None:
        if self._agent is not None:
            return
        agent = self._agent_factory(self)
        try:
            await agent.start()
        except Exception:
            try:
                await agent.stop()
            except Exception:
                pass
            raise
        self._agent = agent

    async def _stop_agent(self) -> None:
        agent = self._agent
        self._agent = None
        if agent is not None:
            try:
                await agent.stop()
            except (asyncio.CancelledError, Exception):
                pass
