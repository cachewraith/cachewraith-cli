"""Command routing for CacheWraith CLI mode."""

import time
from typing import List, Optional, Dict, Any
from dataclasses import dataclass

from cachewraith.core.config import Config, get_config
from cachewraith.providers import get_provider, BaseProvider, ExecutionResult, ProviderStatus
from cachewraith.core.detector import ProviderDetector, ProviderInfo


@dataclass
class RoutingResult:
    """Result of routing a command."""
    success: bool
    provider: str
    result: Optional[ExecutionResult]
    fallback_used: bool = False
    fallback_provider: Optional[str] = None
    message: str = ""


class CommandRouter:
    """Routes commands to the appropriate AI provider."""
    
    def __init__(self, config: Optional[Config] = None):
        self.config = config or get_config()
        self.detector = ProviderDetector(self.config)
    
    def get_provider(self, name: Optional[str] = None) -> Optional[BaseProvider]:
        """Get provider instance by name or default."""
        if name is None or name == "auto":
            name = self._resolve_auto_provider()
        
        if name is None:
            return None
        
        info = self.detector.detect_provider(name)
        if not info.available:
            return None
        
        provider_class = get_provider(name)
        provider_config = self.config.get_provider_config(name)
        return provider_class(config=provider_config.__dict__ if provider_config else {})
    
    def _resolve_auto_provider(self) -> Optional[str]:
        """Resolve 'auto' to specific provider."""
        default = self.config.default_provider
        if default and default != "auto":
            if self.detector.is_provider_available(default):
                return default
        return self.detector.get_recommended_provider()
    
    def execute(self, prompt: str, provider: Optional[str] = None,
                files: Optional[List[str]] = None, interactive: bool = False,
                auto_fallback: Optional[bool] = None, **kwargs) -> RoutingResult:
        """Execute a prompt with specified or auto-selected provider."""
        if auto_fallback is None:
            auto_fallback = self.config.auto_fallback
        
        target_provider = provider or self.config.default_provider or "auto"
        
        if target_provider == "auto":
            target_provider = self._resolve_auto_provider()
            if target_provider is None:
                return RoutingResult(
                    success=False, provider="auto", result=None,
                    message="No AI providers available. Please install one: gemini, claude, or aider."
                )
        
        result = self._try_execute(target_provider, prompt, files, interactive, **kwargs)
        
        if (not result.success and result.result and 
            result.result.rate_limit_info and result.result.rate_limit_info.is_limited and 
            auto_fallback):
            fallback_result = self._try_fallback(target_provider, prompt, files, interactive, **kwargs)
            if fallback_result:
                return fallback_result
        
        return result
    
    def _try_execute(self, provider_name: str, prompt: str,
                     files: Optional[List[str]], interactive: bool,
                     **kwargs) -> RoutingResult:
        """Try to execute with a specific provider."""
        provider_class = get_provider(provider_name)
        provider_config = self.config.get_provider_config(provider_name)
        
        if provider_config is None or not provider_config.enabled:
            return RoutingResult(
                success=False, provider=provider_name, result=None,
                message=f"Provider '{provider_name}' is disabled."
            )
        
        provider = provider_class(config=provider_config.__dict__)
        
        status = provider.check_status()
        if status != ProviderStatus.AVAILABLE:
            return RoutingResult(
                success=False, provider=provider_name, result=None,
                message=f"Provider '{provider_name}' is not available: {status.value}"
            )
        
        exec_result = provider.execute(prompt, files, interactive, **kwargs)
        
        success = exec_result.success and not (
            exec_result.rate_limit_info and exec_result.rate_limit_info.is_limited
        )
        
        return RoutingResult(
            success=success, provider=provider_name, result=exec_result,
            message="" if success else (exec_result.stderr or "Execution failed"),
        )
    
    def _try_fallback(self, exclude_provider: str, prompt: str,
                      files: Optional[List[str]], interactive: bool,
                      **kwargs) -> Optional[RoutingResult]:
        """Try other providers when primary fails."""
        fallback_order = self.config.get_fallback_order()
        
        for provider_name in fallback_order:
            if provider_name == exclude_provider:
                continue
            if not self.detector.is_provider_available(provider_name):
                continue
            
            result = self._try_execute(provider_name, prompt, files, interactive, **kwargs)
            if result.success:
                return RoutingResult(
                    success=True, provider=result.provider, result=result.result,
                    fallback_used=True, fallback_provider=exclude_provider,
                    message=f"Used fallback '{provider_name}' (rate limited: '{exclude_provider}')."
                )
        return None
    
    def get_status_summary(self) -> Dict[str, Any]:
        """Get summary of all provider statuses."""
        all_providers = self.detector.detect_all()
        
        available = []
        installed_not_configured = []
        not_installed = []
        
        for name, info in all_providers.items():
            if info.available:
                available.append(name)
            elif info.installed and info.status == ProviderStatus.NOT_CONFIGURED:
                installed_not_configured.append(name)
            elif not info.installed:
                not_installed.append(name)
        
        return {
            "available": available,
            "installed_not_configured": installed_not_configured,
            "not_installed": not_installed,
            "default_provider": self.config.default_provider,
            "recommended_provider": self.detector.get_recommended_provider(),
        }
