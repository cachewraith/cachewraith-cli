"""Provider detection for CacheWraith."""

from typing import Dict, List, Optional
from dataclasses import dataclass

from cachewraith.core.config import Config, get_config
from cachewraith.providers import get_provider, list_providers, BaseProvider, ProviderStatus


@dataclass
class ProviderInfo:
    """Information about a detected provider."""
    name: str
    display_name: str
    installed: bool
    status: ProviderStatus
    available: bool
    version: Optional[str] = None
    error_message: Optional[str] = None


class ProviderDetector:
    """Detects and manages available AI providers."""
    
    def __init__(self, config: Optional[Config] = None):
        self.config = config or get_config()
        self._cache: Optional[Dict[str, ProviderInfo]] = None
    
    def detect_all(self, use_cache: bool = True) -> Dict[str, ProviderInfo]:
        """Detect all available providers."""
        if use_cache and self._cache is not None:
            return self._cache
        
        providers = {}
        for name in list_providers():
            providers[name] = self.detect_provider(name)
        
        self._cache = providers
        return providers
    
    def detect_provider(self, name: str) -> ProviderInfo:
        """Detect a specific provider."""
        provider_class = get_provider(name)
        installed = provider_class.is_installed()
        
        if not installed:
            return ProviderInfo(
                name=name, display_name=provider_class.display_name,
                installed=False, status=ProviderStatus.NOT_INSTALLED,
                available=False, version=None,
            )
        
        provider_config = self.config.get_provider_config(name)
        provider = provider_class(config=provider_config.__dict__ if provider_config else {})
        status = provider.check_status()
        available = status == ProviderStatus.AVAILABLE
        
        return ProviderInfo(
            name=name, display_name=provider_class.display_name,
            installed=True, status=status, available=available,
            version=provider_class.get_version(),
            error_message=getattr(provider, '_last_error', None),
        )
    
    def get_available_providers(self) -> List[str]:
        """Get list of available providers."""
        all_providers = self.detect_all()
        return [name for name, info in all_providers.items() if info.available]
    
    def get_recommended_provider(self) -> Optional[str]:
        """Get recommended provider based on fallback order."""
        available = self.get_available_providers()
        if not available:
            return None
        
        fallback_order = self.config.get_fallback_order()
        for name in fallback_order:
            if name in available:
                return name
        return available[0]
    
    def is_provider_available(self, name: str) -> bool:
        """Check if specific provider is available."""
        info = self.detect_provider(name)
        return info.available
    
    def clear_cache(self) -> None:
        """Clear detection cache."""
        self._cache = None
