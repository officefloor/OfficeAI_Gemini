"""Signing in to Gemini with a Google AI Studio API key."""

from __future__ import annotations

from google import genai

from .redact import register_secret
from .settings import Settings, read_api_key


class Auth:
    """Sign in state of the AI provider."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def api_key(self) -> str | None:
        """Obtains the API key, or None when not signed in."""

        key = read_api_key(self.settings)
        if key:
            register_secret(key)
        return key

    def is_ready(self) -> bool:
        """Whether the AI can be used."""

        return self.api_key() is not None


def sign_in_message(auth: Auth) -> str:
    """Plain words telling the person how to sign in."""

    return "Gemini is not signed in. Open the sign in page and add a Google AI Studio API key."


async def verify_api_key(key: str) -> str:
    """Checks a Google AI Studio API key with Gemini.

    Returns:
        <code>valid</code>, <code>invalid</code>, or <code>unreachable</code>.
    """

    try:
        async with genai.Client(api_key=key).aio as client:
            pager = await client.models.list()
            async for _ in pager:
                break
        return "valid"
    except Exception as error:
        code = getattr(error, "code", None)
        if code == 429:
            # Rate limited, so the key itself was accepted.
            return "valid"
        if code in (400, 401, 403):
            return "invalid"
        return "unreachable"
