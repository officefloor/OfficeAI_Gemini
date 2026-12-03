"""Keeps secrets out of the log."""

from __future__ import annotations

import logging
import re
import threading

# Google AI Studio keys, in case one is logged before it is registered.
API_KEY = re.compile(r"AIza[0-9A-Za-z_-]{20,}")

_lock = threading.Lock()
_secrets: set[str] = set()


def register_secret(value: str | None) -> None:
    """Remembers a value to remove from anything logged."""

    if value and len(value) >= 8:
        with _lock:
            _secrets.add(value)


def redact(text: str) -> str:
    """Replaces every known secret in the text."""

    text = API_KEY.sub("[redacted]", text)
    with _lock:
        secrets = tuple(_secrets)
    for secret in secrets:
        text = text.replace(secret, "[redacted]")
    return text


class RedactingFilter(logging.Filter):
    """Applies :func:`redact` to every log record."""

    def filter(self, record: logging.LogRecord) -> bool:
        try:
            message = record.getMessage()
        except Exception:
            return True
        safe = redact(message)
        if safe != message:
            record.msg = safe
            record.args = ()
        return True
