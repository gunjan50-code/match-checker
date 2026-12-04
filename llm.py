"""The only file that talks to Gemini."""

import os
from typing import TypeVar

from google import genai
from google.genai import types
from pydantic import BaseModel

MODEL = os.environ.get("GEMINI_MODEL", "gemini-3.8-flash")
EMBEDDING_MODEL = os.environ.get("GEMINI_EMBEDDING_MODEL", "gemini-embedding-2")
EMBEDDING_BATCH = 100

Schema = TypeVar("Schema", bound=BaseModel)


class LLMError(Exception):
    """The model could not be reached or gave an unusable answer."""


def describe(exc: Exception) -> str:
    """Name and HTTP code only, so no request details end up in a message."""
    return f"{type(exc).__name__} {getattr(exc, 'code', '')}".strip()


class MissingKeyError(LLMError):
    """GEMINI_API_KEY is not set."""


class GeminiClient:
    def __init__(self):
        key = os.environ.get("GEMINI_API_KEY")
        if not key:
            raise MissingKeyError("GEMINI_API_KEY is not set")
        self.client = genai.Client(
            api_key=key,
            http_options=types.HttpOptions(
                timeout=90_000,
                retry_options=types.HttpRetryOptions(
                    attempts=4, initial_delay=5, max_delay=40, http_status_codes=[429, 500, 503, 504]
                ),
            ),
        )

    def generate(self, system: str, prompt: str, schema: type[Schema]) -> Schema:
        try:
            response = self.client.models.generate_content(
                model=MODEL,
                contents=prompt,
                config=types.GenerateContentConfig(
                    system_instruction=system,
                    response_mime_type="application/json",
                    response_schema=schema,
                    thinking_config=types.ThinkingConfig(thinking_level=types.ThinkingLevel.LOW),
                ),
            )
            return schema.model_validate_json(response.text or "")
        except Exception as exc:
            raise LLMError(f"Gemini call failed ({describe(exc)})") from exc

    def embed(self, texts: list[str]) -> list[list[float]]:
        vectors = []
        try:
            for start in range(0, len(texts), EMBEDDING_BATCH):
                batch = texts[start : start + EMBEDDING_BATCH]
                # One Content per text. Plain strings can be merged into a single vector by this model.
                contents = [types.Content(parts=[types.Part(text=text)]) for text in batch]
                response = self.client.models.embed_content(model=EMBEDDING_MODEL, contents=contents)
                vectors += [item.values for item in response.embeddings or []]
        except Exception as exc:
            raise LLMError(f"Gemini embedding call failed ({describe(exc)})") from exc
        if len(vectors) != len(texts):
            raise LLMError("Gemini returned the wrong number of embeddings")
        return vectors
