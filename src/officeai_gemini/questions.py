"""Questions the AI asks the person, and their answers."""

from __future__ import annotations

import asyncio
import uuid
from dataclasses import dataclass

from .events import EventBus


class QuestionCancelled(Exception):
    """Raised when the session ends while the person is answering."""


@dataclass
class PendingQuestion:
    """A question waiting for the person."""

    id: str
    text: str
    options: list[str]
    answer: asyncio.Future[str]


class QuestionRegistry:
    """Questions of one session, answered through the agent interface."""

    def __init__(self, events: EventBus) -> None:
        self._events = events
        self._pending: dict[str, PendingQuestion] = {}

    async def ask(self, text: str, options: list[str]) -> str:
        """Asks the person, and waits for their answer.

        Raises:
            QuestionCancelled: When the session ends before an answer.
        """

        loop = asyncio.get_running_loop()
        question = PendingQuestion(uuid.uuid4().hex, text, options, loop.create_future())
        self._pending[question.id] = question
        self._events.emit("question", {"id": question.id, "text": text, "options": options})
        try:
            return await question.answer
        finally:
            self._pending.pop(question.id, None)

    def answer(self, question_id: str, answer: str) -> bool:
        """Answers a waiting question.

        Returns:
            True when the question was waiting, false when it was not.
        """

        question = self._pending.get(question_id)
        if question is None or question.answer.done():
            return False
        question.answer.set_result(answer)
        return True

    def cancel_all(self) -> None:
        """Ends every waiting question, as the session has ended."""

        for question in list(self._pending.values()):
            if not question.answer.done():
                question.answer.set_exception(QuestionCancelled())
        self._pending.clear()
