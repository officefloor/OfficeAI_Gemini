"""Shared fixtures of the tests."""

from __future__ import annotations

import contextlib
import socket
import threading
import time
from pathlib import Path

import pytest
import uvicorn

from officeai_gemini.settings import Settings


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.fixture
def make_settings(tmp_path: Path):
    """Creates settings pointing at a folder of the test."""

    def make() -> Settings:
        return Settings(
            home=tmp_path,
            work=tmp_path / "work",
            mcp_url="http://officeassistant:7879/mcp",
            name="Gemini",
            model="gemini-3.8-flash",
        )

    return make


def free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as socket_:
        socket_.bind(("127.0.0.1", 0))
        return socket_.getsockname()[1]


@contextlib.contextmanager
def serve(app):
    """Runs the app on a real port, so server sent events stream."""

    port = free_port()
    config = uvicorn.Config(
        app,
        host="127.0.0.1",
        port=port,
        log_level="warning",
        log_config=None,
        access_log=False,
    )
    server = uvicorn.Server(config)
    server.install_signal_handlers = False
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    deadline = time.monotonic() + 10
    while not server.started and time.monotonic() < deadline:
        time.sleep(0.02)
    if not server.started:
        raise RuntimeError("The test server did not start")
    try:
        yield f"http://127.0.0.1:{port}"
    finally:
        server.should_exit = True
        thread.join(timeout=10)


@pytest.fixture
def live_server():
    """Gives a context manager running an app on a real port."""

    return serve
