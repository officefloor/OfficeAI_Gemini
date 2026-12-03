"""The Gemini models the person may choose."""

from __future__ import annotations

from google import genai

from .settings import configured_models, model_name

# Models for images, sound and embeddings cannot hold a conversation.
NOT_FOR_CHAT = (
    "embedding",
    "imagen",
    "veo",
    "lyria",
    "tts",
    "audio",
    "live",
    "image",
    "video",
)


async def list_models(api_key: str) -> list[dict[str, str]]:
    """Asks Gemini which models the key can use.

    Only models that can hold a conversation are offered. The configured free
    tier models come first, so a free key is not offered a paid model by
    mistake. When Google renames them, the remaining models are offered.
    """

    found: list[dict[str, str]] = []
    seen: set[str] = set()
    async with genai.Client(api_key=api_key).aio as client:
        pager = await client.models.list()
        async for model in pager:
            actions = model.supported_actions or []
            if "generateContent" not in actions:
                continue
            identifier = (model.name or "").removeprefix("models/")
            if not identifier or identifier in seen:
                continue
            if any(part in identifier.lower() for part in NOT_FOR_CHAT):
                continue
            seen.add(identifier)
            found.append({"id": identifier, "name": model.display_name or model_name(identifier)})

    configured = {model["id"] for model in configured_models()}
    preferred = [model for model in found if model["id"] in configured]
    return preferred or found
