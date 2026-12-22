"""Configuration package for application settings, paths, and Gemini API client."""

from config.gemini_client import (
    GeminiAPIError,
    GeminiAuthenticationError,
    GeminiClient,
    GeminiEmptyResponseError,
    GeminiMissingAPIKeyError,
    GeminiRateLimitError,
    GeminiTimeoutError,
)
from config.settings import BASE_DIR, Settings, get_settings

__all__ = [
    "BASE_DIR",
    "GeminiAPIError",
    "GeminiAuthenticationError",
    "GeminiClient",
    "GeminiEmptyResponseError",
    "GeminiMissingAPIKeyError",
    "GeminiRateLimitError",
    "GeminiTimeoutError",
    "Settings",
    "get_settings",
]
