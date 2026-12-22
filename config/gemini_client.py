"""Centralized Google Gemini API client with retry, timeout, rate-limit, and error handling."""

import logging
import time
from typing import Any, Callable

from config.settings import Settings, get_settings

logger = logging.getLogger(__name__)


class GeminiAPIError(Exception):
    """Base user-safe exception for Google Gemini API failures."""


class GeminiMissingAPIKeyError(GeminiAPIError):
    """Raised when GEMINI_API_KEY is not configured."""


class GeminiAuthenticationError(GeminiAPIError):
    """Raised when Gemini rejects the provided API credentials."""


class GeminiRateLimitError(GeminiAPIError):
    """Raised when Gemini rate limits or quota limits are exhausted."""


class GeminiTimeoutError(GeminiAPIError):
    """Raised when Gemini API requests exceed the configured timeout."""


class GeminiEmptyResponseError(GeminiAPIError):
    """Raised when Gemini returns an empty or unusable response."""


def classify_gemini_error(exc: Exception) -> str:
    """Classify an underlying SDK or network exception into a safe category."""
    status_code = getattr(exc, "code", None) or getattr(exc, "status_code", None)
    message = str(exc).lower()

    if status_code in {401, 403} or any(
        token in message
        for token in ("api_key_invalid", "api key not valid", "permission_denied", "unauthorized", "invalid api key")
    ):
        return "auth"

    if status_code == 429 or any(
        token in message for token in ("429", "resource_exhausted", "rate limit", "quota")
    ):
        return "rate_limit"

    if isinstance(exc, TimeoutError) or status_code == 408 or any(
        token in message for token in ("timeout", "timed out", "deadline_exceeded")
    ):
        return "timeout"

    if isinstance(exc, ConnectionError) or (
        isinstance(status_code, int) and status_code in {500, 502, 503, 504}
    ) or any(
        token in message
        for token in ("temporarily unavailable", "503", "502", "500", "504", "connection reset")
    ):
        return "transient"

    return "other"


class GeminiClient:
    """Centralized wrapper around google-genai for text generation and retries."""

    def __init__(
        self,
        settings: Settings | None = None,
        client: Any | None = None,
        sleep_fn: Callable[[float], None] = time.sleep,
    ) -> None:
        self.settings = settings or get_settings()
        self._client = client
        self._sleep = sleep_fn

    @property
    def llm_model(self) -> str:
        """Configured Gemini LLM model identifier."""
        return self.settings.gemini_llm_model

    @property
    def embedding_model(self) -> str:
        """Configured Gemini embedding model identifier."""
        return self.settings.gemini_embedding_model

    def get_raw_client(self) -> Any:
        """Lazily create and return the underlying google-genai Client."""
        if self._client is not None:
            return self._client

        if not self.settings.has_gemini_api_key:
            raise GeminiMissingAPIKeyError(
                "GEMINI_API_KEY is not configured. Please add it to your .env file."
            )

        from google import genai
        from google.genai import types

        timeout_ms = self.settings.gemini_timeout_seconds * 1000
        self._client = genai.Client(
            api_key=self.settings.gemini_api_key,
            http_options=types.HttpOptions(timeout=timeout_ms),
        )
        return self._client

    def execute_with_retry(self, operation: Callable[[Any], Any], operation_name: str) -> Any:
        """Execute a Gemini API operation with consistent retry and safe error mapping."""
        client = self.get_raw_client()
        max_retries = max(0, self.settings.gemini_max_retries)

        for attempt in range(max_retries + 1):
            try:
                return operation(client)
            except GeminiAPIError:
                raise
            except Exception as exc:
                category = classify_gemini_error(exc)

                if category == "auth":
                    logger.error("Gemini authentication failure during %s.", operation_name)
                    raise GeminiAuthenticationError(
                        "Invalid or unauthorized Gemini API credentials. Please verify GEMINI_API_KEY."
                    ) from exc

                is_retryable = category in {"rate_limit", "timeout", "transient"}
                if is_retryable and attempt < max_retries:
                    delay = min(8.0, 0.5 * (2 ** attempt))
                    logger.warning(
                        "Gemini %s failed (%s, attempt %d/%d); retrying in %.1fs.",
                        operation_name,
                        category,
                        attempt + 1,
                        max_retries + 1,
                        delay,
                    )
                    self._sleep(delay)
                    continue

                if category == "rate_limit":
                    raise GeminiRateLimitError(
                        "Gemini API rate limit exceeded. Please wait a moment and try again."
                    ) from exc
                if category == "timeout":
                    raise GeminiTimeoutError(
                        "Gemini API request timed out. Please try again."
                    ) from exc

                logger.error("Gemini %s failed with error type %s.", operation_name, type(exc).__name__)
                raise GeminiAPIError(
                    f"Unable to complete {operation_name} using Gemini API. Please try again."
                ) from exc

    def generate_text(
        self,
        prompt: str,
        system_instruction: str | None = None,
        temperature: float = 0.2,
        max_output_tokens: int | None = None,
        model: str | None = None,
    ) -> str:
        """Generate text from Gemini with centralized configuration and error handling."""
        cleaned_prompt = (prompt or "").strip()
        if not cleaned_prompt:
            raise ValueError("Prompt text cannot be empty.")

        target_model = model or self.llm_model

        def _invoke(client: Any) -> str:
            from google.genai import types

            config_kwargs: dict[str, Any] = {"temperature": temperature}
            if system_instruction:
                config_kwargs["system_instruction"] = system_instruction
            if max_output_tokens is not None:
                config_kwargs["max_output_tokens"] = max_output_tokens

            response = client.models.generate_content(
                model=target_model,
                contents=cleaned_prompt,
                config=types.GenerateContentConfig(**config_kwargs),
            )
            text = getattr(response, "text", None)
            if not text or not str(text).strip():
                raise GeminiEmptyResponseError(
                    "Gemini returned an empty response. Please rephrase your question or try again."
                )
            return str(text).strip()

        return self.execute_with_retry(_invoke, operation_name="text generation")
