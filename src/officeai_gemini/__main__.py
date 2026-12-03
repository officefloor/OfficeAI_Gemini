"""Starts the Gemini provider's HTTP interface."""

from __future__ import annotations

import logging
import os

import uvicorn

from .redact import RedactingFilter
from .settings import Settings, sanitize_environment


def main() -> None:
    settings = Settings.from_environment()
    sanitize_environment(settings)

    level = os.environ.get("OFFICEAI_LOG_LEVEL", "INFO").upper()
    logging.basicConfig(
        level=level,
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )
    redacting = RedactingFilter()
    for handler in logging.getLogger().handlers:
        handler.addFilter(redacting)

    # Never log the request URLs, which carry the API key as a query parameter.
    for name in ("google", "google_genai", "httpx", "httpx2", "mcp"):
        logging.getLogger(name).setLevel(logging.WARNING)

    # Imported after the environment is made safe, so Gemini sees only this
    # image's own sign in.
    from .app import create_app

    app = create_app(settings)
    uvicorn.run(
        app,
        host="0.0.0.0",
        port=8080,
        log_config=None,
        access_log=True,
        log_level=level.lower(),
    )


if __name__ == "__main__":
    main()
