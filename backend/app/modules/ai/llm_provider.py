"""LLM provider abstraction and Google Gemini structured-output implementation."""

import asyncio
import logging
from functools import lru_cache
from typing import Protocol, TypeVar

from pydantic import BaseModel, ValidationError

from app.core.config import get_settings

logger = logging.getLogger("app.ai.llm")

SchemaT = TypeVar("SchemaT", bound=BaseModel)


class LLMProviderError(Exception):
    """Raised when an LLM provider fails, times out, or returns invalid structured output."""


class LLMResponseUsage(BaseModel):
    prompt_tokens: int = 0
    completion_tokens: int = 0


class LLMProvider(Protocol):
    """Provider-agnostic interface for structured LLM calls."""

    async def generate_structured(
        self,
        *,
        system_instruction: str,
        prompt: str,
        response_schema: type[SchemaT],
    ) -> tuple[SchemaT, LLMResponseUsage]: ...


class GeminiProvider:
    """Google Gemini API provider using google-genai with retries and Pydantic validation."""

    def __init__(
        self,
        *,
        api_key: str,
        model: str,
        timeout_seconds: int = 30,
        max_retries: int = 2,
    ) -> None:
        self.api_key = api_key
        self.model = model
        self.timeout_seconds = timeout_seconds
        self.max_retries = max_retries
        self._client = None

    def _get_client(self):
        if not self.api_key:
            raise LLMProviderError("GEMINI_API_KEY is not configured.")
        if self._client is None:
            from google import genai

            self._client = genai.Client(api_key=self.api_key)
        return self._client

    def _call_sync(
        self,
        *,
        system_instruction: str,
        prompt: str,
        response_schema: type[SchemaT],
    ) -> tuple[str, LLMResponseUsage]:
        from google.genai import types

        client = self._get_client()
        response = client.models.generate_content(
            model=self.model,
            contents=prompt,
            config=types.GenerateContentConfig(
                system_instruction=system_instruction,
                temperature=0.1,
                response_mime_type="application/json",
                response_schema=response_schema,
            ),
        )
        raw_text = response.text or ""
        usage = LLMResponseUsage()
        meta = getattr(response, "usage_metadata", None)
        if meta is not None:
            usage = LLMResponseUsage(
                prompt_tokens=int(getattr(meta, "prompt_token_count", 0) or 0),
                completion_tokens=int(getattr(meta, "candidates_token_count", 0) or 0),
            )
        return raw_text, usage

    async def generate_structured(
        self,
        *,
        system_instruction: str,
        prompt: str,
        response_schema: type[SchemaT],
    ) -> tuple[SchemaT, LLMResponseUsage]:
        last_error: Exception | None = None
        for attempt in range(self.max_retries + 1):
            try:
                raw_text, usage = await asyncio.wait_for(
                    asyncio.to_thread(
                        self._call_sync,
                        system_instruction=system_instruction,
                        prompt=prompt,
                        response_schema=response_schema,
                    ),
                    timeout=self.timeout_seconds,
                )
                parsed = response_schema.model_validate_json(raw_text)
                return parsed, usage
            except ValidationError as exc:
                last_error = exc
                logger.warning("Gemini returned invalid schema JSON on attempt %d", attempt + 1)
            except TimeoutError as exc:
                last_error = exc
                logger.warning("Gemini request timed out on attempt %d", attempt + 1)
            except LLMProviderError:
                raise
            except Exception as exc:  # noqa: BLE001 - wrap transient SDK/HTTP errors into retry loop
                last_error = exc
                logger.warning("Gemini provider error on attempt %d: %s", attempt + 1, exc)

            if attempt < self.max_retries:
                await asyncio.sleep(0.5 * (2**attempt))

        raise LLMProviderError(f"LLM generation failed after retries: {last_error}")


@lru_cache(maxsize=1)
def get_llm_provider() -> LLMProvider:
    """Return configured LLM provider singleton."""
    settings = get_settings()
    return GeminiProvider(
        api_key=settings.gemini_api_key,
        model=settings.gemini_model,
        timeout_seconds=settings.llm_timeout_seconds,
        max_retries=settings.llm_max_retries,
    )
