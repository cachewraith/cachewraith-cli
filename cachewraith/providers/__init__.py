"""Provider integrations for CacheWraith CLI mode."""

from .base import BaseProvider, ProviderStatus, RateLimitInfo, ExecutionResult
from .gemini_provider import GeminiProvider
from .claude_provider import ClaudeProvider
from .aider_provider import AiderProvider

__all__ = [
    "BaseProvider",
    "ProviderStatus",
    "RateLimitInfo",
    "ExecutionResult",
    "GeminiProvider",
    "ClaudeProvider",
    "AiderProvider",
    "get_provider",
    "list_providers",
]

_PROVIDER_REGISTRY = {
    "gemini": GeminiProvider,
    "claude": ClaudeProvider,
    "aider": AiderProvider,
}


def get_provider(name: str):
    """Get a provider class by name."""
    if name not in _PROVIDER_REGISTRY:
        raise ValueError(f"Unknown provider: {name}. Available: {list(_PROVIDER_REGISTRY.keys())}")
    return _PROVIDER_REGISTRY[name]


def list_providers() -> list:
    """List all available provider names."""
    return list(_PROVIDER_REGISTRY.keys())
