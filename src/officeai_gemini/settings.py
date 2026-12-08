"""Settings of the Gemini provider image, read from the environment."""

from __future__ import annotations

import base64
import json
import os
import re
import tempfile
from dataclasses import dataclass
from pathlib import Path

DEFAULT_WORK = "/work"
DEFAULT_MCP_URL = "http://officeassistant:7879/mcp"
DEFAULT_NAME = "Gemini"
DEFAULT_MODEL = "gemini-3.5-flash-lite"

# The free tier models offered first. Google retires models, so the image asks
# the API which are available and falls back to these.
DEFAULT_MODELS = (
    "gemini-3.8-flash",
    "gemini-3.6-flash",
    "gemini-3.5-flash-lite",
    "gemini-3.1-flash-lite",
)

MODEL_NAMES = {
    "gemini-3.8-flash": "Gemini 3.8 Flash",
    "gemini-3.6-flash": "Gemini 3.6 Flash",
    "gemini-3.5-flash-lite": "Gemini 3.5 Flash-Lite",
    "gemini-3.1-flash-lite": "Gemini 3.1 Flash-Lite",
    "gemini-3-flash-preview": "Gemini 3 Flash Preview",
}

MODEL_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,99}")

# Variables a development machine may have set, which would otherwise point the
# agent at another account or another service. The image uses its own sign in.
UNSET_ALWAYS = (
    "GEMINI_API_KEY",
    "GOOGLE_API_KEY",
    "GOOGLE_APPLICATION_CREDENTIALS",
    "GOOGLE_CLOUD_PROJECT",
    "GOOGLE_CLOUD_QUOTA_PROJECT",
    "GOOGLE_GENAI_USE_VERTEXAI",
    "GOOGLE_GENAI_USE_ENTERPRISE",
    "ANTHROPIC_API_KEY",
    "ANTHROPIC_AUTH_TOKEN",
    "ANTHROPIC_BASE_URL",
    "CLAUDE_CODE_OAUTH_TOKEN",
    "CLAUDE_CONFIG_DIR",
)

# The image shown for the agent. It is part of the agent interface, so
# OfficeAssistant shows the provider's own image and name.
AGENT_IMAGE = "data:image/svg+xml;base64," + base64.b64encode(
    (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">'
        '<rect width="64" height="64" rx="16" fill="#4285f4"/>'
        '<path d="M32 9l4.6 18.4L55 32l-18.4 4.6L32 55l-4.6-18.4L9 32l18.4-4.6z" fill="#fff"/>'
        "</svg>"
    ).encode("utf-8")
).decode("ascii")


@dataclass(frozen=True)
class Settings:
    """What the server needs to run."""

    home: Path
    work: Path
    mcp_url: str
    name: str
    model: str
    # OfficeAssistant's own MCP server, with the web window, or None when not given
    web_mcp_url: str | None = None

    @classmethod
    def from_environment(cls) -> "Settings":
        home = Path(os.environ.get("HOME") or Path.home())
        work = Path(os.environ.get("OFFICEASSISTANT_WORK") or DEFAULT_WORK)
        model = os.environ.get("OFFICEAI_MODEL", DEFAULT_MODEL).strip()
        if not MODEL_ID.fullmatch(model):
            model = DEFAULT_MODEL
        return cls(
            home=home,
            work=work,
            mcp_url=os.environ.get("OFFICEBUILD_MCP_URL", DEFAULT_MCP_URL),
            name=os.environ.get("OFFICEASSISTANT_AI_NAME", DEFAULT_NAME),
            model=model,
            web_mcp_url=os.environ.get("OFFICEASSISTANT_MCP_URL", "").strip() or None,
        )

    @property
    def settings_file(self) -> Path:
        """File holding the person's settings, never a token in the clear."""
        return self.home / ".officeai" / "settings.json"


def configured_models() -> list[dict[str, str]]:
    """Models offered when the API has not listed any yet."""

    configured = os.environ.get("OFFICEAI_MODELS", "")
    identifiers = [value.strip() for value in configured.split(",") if value.strip()]
    if not identifiers:
        identifiers = list(DEFAULT_MODELS)
    return [{"id": identifier, "name": model_name(identifier)} for identifier in identifiers]


def model_name(model: str) -> str:
    """Obtains the plain name of the model."""

    configured = os.environ.get("OFFICEAI_MODEL_NAME")
    if configured and model == os.environ.get("OFFICEAI_MODEL", DEFAULT_MODEL):
        return configured
    if model in MODEL_NAMES:
        return MODEL_NAMES[model]
    return " ".join(word.capitalize() for word in model.replace("_", " ").replace("-", " ").split())


def sanitize_environment(settings: Settings) -> None:
    """Removes sign in state a development machine may have exported.

    The image keeps its own sign in in its own home folder. Without this, the
    Google SDK could use a key or account from the machine running it.
    """

    for name in UNSET_ALWAYS:
        os.environ.pop(name, None)
    for name in list(os.environ):
        if name.startswith("GOOGLE_") or name.startswith("GEMINI_"):
            os.environ.pop(name, None)


def _read_settings(settings: Settings) -> dict:
    """Reads the person's settings file, or an empty mapping."""

    try:
        stored = json.loads(settings.settings_file.read_text(encoding="utf-8"))
    except (FileNotFoundError, OSError, ValueError):
        return {}
    return stored if isinstance(stored, dict) else {}


def _write_settings(settings: Settings, **updates) -> None:
    """Keeps the person's settings in their own folder, readable by them alone."""

    stored = _read_settings(settings)
    stored.update(updates)
    folder = settings.settings_file.parent
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    descriptor, temporary = tempfile.mkstemp(dir=folder, prefix=".settings-", suffix=".json")
    try:
        os.fchmod(descriptor, 0o600)
        with os.fdopen(descriptor, "w", encoding="utf-8") as output:
            json.dump(stored, output)
            output.write("\n")
        os.replace(temporary, settings.settings_file)
        os.chmod(settings.settings_file, 0o600)
    except BaseException:
        try:
            os.unlink(temporary)
        except OSError:
            pass
        raise


def read_api_key(settings: Settings) -> str | None:
    """Obtains the stored Google AI Studio API key, or None."""

    key = _read_settings(settings).get("apiKey")
    return key.strip() if isinstance(key, str) and key.strip() else None


def save_api_key(settings: Settings, key: str) -> None:
    """Keeps the API key in the person's own folder."""

    _write_settings(settings, apiKey=key)


def read_model(settings: Settings) -> str | None:
    """Obtains the model the person chose, or None."""

    model = _read_settings(settings).get("model")
    return model if isinstance(model, str) and MODEL_ID.fullmatch(model) else None


def save_model(settings: Settings, model: str) -> None:
    """Keeps the person's choice of model."""

    _write_settings(settings, model=model)
