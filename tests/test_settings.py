"""Tests the settings and the models offered."""

from __future__ import annotations

import os
import stat

from officeai_gemini.settings import (
    configured_models,
    read_api_key,
    read_model,
    save_api_key,
    save_model,
)


def test_keeps_the_api_key_private(make_settings):
    settings = make_settings()
    save_api_key(settings, "AIza-test-key")

    assert read_api_key(settings) == "AIza-test-key"
    mode = stat.S_IMODE(os.stat(settings.settings_file).st_mode)
    assert mode == 0o600, oct(mode)


def test_keeps_the_chosen_model(make_settings):
    settings = make_settings()
    save_model(settings, "gemini-3.6-flash")

    assert read_model(settings) == "gemini-3.6-flash"
    save_model(settings, "not a model")
    assert read_model(settings) is None


def test_offers_the_free_models(monkeypatch):
    monkeypatch.delenv("OFFICEAI_MODELS", raising=False)
    models = configured_models()

    assert models[0] == {"id": "gemini-3.8-flash", "name": "Gemini 3.8 Flash"}
    assert any(model["id"] == "gemini-3.5-flash-lite" for model in models)


def test_can_configure_the_models(monkeypatch):
    monkeypatch.setenv("OFFICEAI_MODELS", "gemini-test-flash, gemini-test-lite")

    assert [model["name"] for model in configured_models()] == [
        "Gemini Test Flash",
        "Gemini Test Lite",
    ]


def test_sanitizes_the_environment(make_settings, monkeypatch):
    from officeai_gemini.settings import sanitize_environment

    monkeypatch.setenv("GEMINI_API_KEY", "from the machine")
    monkeypatch.setenv("GOOGLE_API_KEY", "from the machine")
    monkeypatch.setenv("GOOGLE_GENAI_USE_VERTEXAI", "true")
    sanitize_environment(make_settings())

    assert "GEMINI_API_KEY" not in os.environ
    assert "GOOGLE_API_KEY" not in os.environ
    assert "GOOGLE_GENAI_USE_VERTEXAI" not in os.environ
