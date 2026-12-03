"""Tests checking the Google AI Studio key."""

from __future__ import annotations

import pytest

from officeai_gemini import auth as auth_module
from officeai_gemini.auth import Auth, verify_api_key
from officeai_gemini.settings import save_api_key


class Pager:
    def __aiter__(self):
        async def items():
            yield object()

        return items()


class Models:
    def __init__(self, error=None):
        self.error = error

    async def list(self):
        if self.error is not None:
            raise self.error
        return Pager()


class Aio:
    def __init__(self, error=None):
        self.models = Models(error)

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return None


class Client:
    error = None

    def __init__(self, api_key):
        self.api_key = api_key
        self.aio = Aio(self.error)


def client_factory(error=None):
    class FakeClient(Client):
        pass

    FakeClient.error = error
    return FakeClient


@pytest.mark.anyio
async def test_accepts_a_valid_key(monkeypatch):
    monkeypatch.setattr(auth_module.genai, "Client", client_factory())

    assert await verify_api_key("AIza-test-key") == "valid"


@pytest.mark.anyio
async def test_rejects_an_invalid_key(monkeypatch):
    class Error(Exception):
        code = 400

    monkeypatch.setattr(auth_module.genai, "Client", client_factory(Error()))

    assert await verify_api_key("AIza-test-key") == "invalid"


@pytest.mark.anyio
async def test_rate_limited_key_is_accepted(monkeypatch):
    class Error(Exception):
        code = 429

    monkeypatch.setattr(auth_module.genai, "Client", client_factory(Error()))

    assert await verify_api_key("AIza-test-key") == "valid"


@pytest.mark.anyio
async def test_unreachable_gemini(monkeypatch):
    class Error(Exception):
        code = 503

    monkeypatch.setattr(auth_module.genai, "Client", client_factory(Error()))

    assert await verify_api_key("AIza-test-key") == "unreachable"


def test_reads_the_saved_key(make_settings):
    settings = make_settings()
    save_api_key(settings, "AIza-test-key")
    auth = Auth(settings)

    assert auth.is_ready()
    assert auth.api_key() == "AIza-test-key"
